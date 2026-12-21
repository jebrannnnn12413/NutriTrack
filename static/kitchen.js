"use strict";

function providerTag(response) {
  const label =
    response.provider === "gemini"
      ? "Gemini · " + response.model
      : "Local calculation";
  return `<span class="sourceTag">${icon(response.provider === "gemini" ? "sparkles" : "calculator")}${esc(label)}</span>${response.fallback ? "<p class='hint'>" + esc(response.fallback) + "</p>" : ""}`;
}

function mealIdeas(stocked = null) {
  const remaining = Math.round(
    state.profile.calorie_target -
      total(state.entries.filter((e) => e.date === day)),
  );
  const target = Math.max(
    100,
    Math.min(
      remaining > 0 ? remaining : 600,
      Math.round(state.profile.calorie_target * 0.3),
      1800,
    ),
  );
  const diet = diets.find(([key]) => key === state.profile.diet_type)?.[1];
  const pantry = state.pantry;
  const rows = pantry.map(
    (item, i) => `<div class="ingredientPrice">
  <label><input type="checkbox" value="${i}" ${item.price != null ? "checked" : ""}>${esc(item.name)}</label>
  <input type="number" aria-label="Price per 100 grams of ${esc(item.name)}" value="${item.price ?? ""}" min="0" max="100000" step=".01" placeholder="₹" ${item.price != null ? "required" : "disabled"}></div>`,
  );
  dialog(
    "Meal ideas",
    `<form id="compose">
  <div class="ideaHero"><span>${icon("chef-hat")}</span><div><b>${esc(diet)} · ${dateText(day)}</b>
  <small>${remaining > 0 ? num(remaining) + " kcal remaining" : "Daily energy goal reached"} · One serving</small></div></div>
  <div class="controls">${field("target", "Target (kcal)", target, "number", 'min="100" max="2000" required')}
  ${field("budget", "Budget (₹)", state.personal.settings.budget || 80, "number", 'min="1" max="10000" required step=".01"')}
  ${select(
    "focus",
    "Prioritise",
    [
      ["balanced", "Close to target"],
      ["protein", "Higher protein"],
      ["cost", "Lower cost"],
    ],
    "balanced",
  )}</div>
  <details id="stock"><summary>Available ingredients <span id="counter"></span></summary>
  <div class="row"><b>Use in this meal</b>${btn("toggleStock", "Clear all", "list-filter", "link")}</div>
  <small>Cost per 100 g as prepared. Select only ingredients you have. Check dietary tags and allergens yourself.</small>
  <div class="pantryList">${rows.join("")}</div></details>
  <small>Prices are editable examples in rupees. Your choices apply to this search. Results stay within 20% of the calorie target.</small>
  <label class="cloudCheck"><input name="gemini" type="checkbox" ${state.ai ? "" : "disabled"}> Use Gemini for recipe ideas</label>
  <small>${state.ai ? "Sends shortlisted ingredients, portions, nutrition, prices and goals to Google." : "Set GEMINI_API_KEY in .env to enable AI. Local matching is available now."}</small>
  ${submit("Find meals")}</form><div id="matches" aria-live="polite"></div>`,
    true,
  );
  const stock = $("#stock"),
    boxes = [...stock.querySelectorAll("input[type=checkbox]")],
    toggle = $('[data-action="toggleStock"]');
  const refresh = () => {
    let count = 0;
    for (const box of boxes) {
      const price = box.closest(".ingredientPrice").lastElementChild;
      price.required = box.checked;
      price.disabled = !box.checked;
      if (box.checked) count++;
    }
    $("#counter").textContent = count + " selected";
    toggle.textContent = count ? "Clear all" : "Select priced";
    toggle.ariaLabel = toggle.title = toggle.textContent;
  };
  if (Array.isArray(stocked)) {
    for (const b of boxes) b.checked = stocked.includes(pantry[+b.value].name);
    stock.open = true;
    const skipped = stocked.filter((n) => !pantry.some((x) => x.name === n));
    stock.insertAdjacentHTML(
      "beforebegin",
      "<p class='hint'>Check the selected foods and prices. " +
        (skipped.length
          ? "Unavailable for this diet or preparation · " +
            esc(skipped.join(", "))
          : "Add any missing ingredients.") +
        "</p>",
    );
  }
  refresh();
  stock.onchange = refresh;
  toggle.onclick = () => {
    const clear = boxes.some((b) => b.checked);
    for (const b of boxes)
      b.checked =
        !clear && !!b.closest(".ingredientPrice").lastElementChild.value;
    refresh();
    $("#matches").replaceChildren();
  };
  $("#compose").oninput = () => $("#matches").replaceChildren();
  onSubmit("#compose", async (data) => {
    const prices = Object.fromEntries(
      boxes
        .filter((b) => b.checked)
        .map((b) => [
          pantry[+b.value].name,
          b.closest(".ingredientPrice").lastElementChild.value,
        ]),
    );
    const token = requestId;
    stock.open = false;
    const panel = $("#matches");
    const fields = $("#compose").querySelectorAll(
      "input:not(:disabled),select,button:not(:disabled)",
    );
    fields.forEach((el) => (el.disabled = true));
    try {
      const result = await api("meals", {
        ...data,
        prices,
        gemini: data.gemini === "on",
      });
      if (token !== requestId) return;
      panel.innerHTML =
        providerTag(result) +
        result.meals
          .map(
            (meal, i) => `<article class="choice">
    <div class="row"><h3>${esc(meal.name)}</h3><b>₹${meal.cost.toFixed(2)}</b></div>
    <p>${meal.ingredients.map((x) => esc(x.name) + " · " + x.grams + " g").join(" &nbsp; + &nbsp; ")}</p>
    ${meal.method ? "<p>" + esc(meal.method) + "</p>" : ""}
    <div class="row"><b>${meal.calories} kcal · ${meal.protein} g protein</b>
    ${btn("makeRecipe", "Review recipe", "bookmark-plus", "outline", i)}</div></article>`,
          )
          .join("");
      panel
        .querySelectorAll("button")
        .forEach(
          (b) =>
            (b.onclick = () => editRecipe(result.meals[Number(b.dataset.val)])),
        );
      paint();
      panel.scrollIntoView({ block: "start" });
    } finally {
      fields.forEach((el) => (el.disabled = false));
      refresh();
    }
  });
}

async function weeklyReview(useGemini) {
  const panel = $("#weekReview");
  if (!panel) return;
  const end = day;
  panel.setAttribute("aria-busy", "true");
  panel.innerHTML = `<div class="hint">${useGemini ? "Asking Gemini…" : "Reviewing the last seven days…"}</div>`;
  try {
    const result = await api("week", { end, gemini: useGemini });
    if (!panel.isConnected || day !== end) return;
    panel.innerHTML = `<article class="card recap">
   <div class="row"><h2>${icon("sparkles")} Weekly insights</h2>${providerTag(result)}</div>
   ${result.sample ? "<small>Includes sample records</small>" : ""}
   <p><strong>${esc(result.summary)}</strong> ${esc(result.next)}</p>
   <div class="recapActions">${result.facts.length ? `<details><summary>View calculations</summary>${result.facts.map((f) => "<p>" + esc(f) + "</p>").join("")}</details>` : ""}
   ${state.ai && result.can_generate && result.provider !== "gemini" ? btn("aiWeek", "Ask Gemini", "sparkles", "outline") : ""}
   </div><small>${result.provider === "gemini" ? "Generated from the weekly calculations. Check these before acting." : !result.facts.length ? "" : state.ai ? "Ask Gemini shares these weekly observations with Google. At least three logged days are needed." : "Set GEMINI_API_KEY to enable an optional Gemini recap."}</small></article>`;
    const aiButton = panel.querySelector('[data-action="aiWeek"]');
    if (aiButton) aiButton.onclick = () => weeklyReview(true);
    paint();
  } catch (error) {
    panel.textContent = error.message;
  } finally {
    panel.removeAttribute("aria-busy");
  }
}
document.addEventListener("click", (e) => {
  if (e.target.closest('[data-action="mealIdeas"]')) mealIdeas();
});
