"use strict";
function recipeImage(r) {
  const title = r.name.toLowerCase();
  const tests = [
    /oat/,
    /chicken/,
    /curd|yogurt/,
    /dal/,
    /paneer/,
    /egg/,
    /apple|banana|fruit/,
    /salad/,
    /rice|rajma/,
  ];
  const i = tests.findIndex((t) => t.test(title));
  return i < 0
    ? thumb(r.ingredients.map((a) => a.name).join(" "))
    : `<span class="thumb" aria-hidden="true" style="background-image:url(/static/meals.webp);background-position:${(i % 3) * 50}% ${Math.floor(i / 3) * 50}%"></span>`;
}
const dishNutrients = (items, k = "calories", n = 1) =>
  grams(items.reduce((sum, x) => sum + grams((x[k] * x.grams * n) / 100), 0));
function tally(items, n = 1) {
  return `<div class="portionStats">${["calories", ...macros].map((k) => `<div><b>${dishNutrients(items, k, n)}</b><small>${k === "calories" ? "kcal" : names[k] + " (g)"}</small></div>`).join("")}</div>`;
}
const findDish = (id) => state.studio.recipes.find((r) => r.id == id);
function recipesPage() {
  const recipes = state.studio.recipes;
  $("#page").innerHTML =
    headline(
      "Recipes",
      "Save your usual meals and calculate each serving.",
      btn("mealIdeas", "Meal ideas", "sparkles", "outline") +
        btn("go", "Meal planner", "calendar-days", "outline", "planner") +
        btn("newDish", "New recipe", "plus", "primary"),
    ) +
    `<div class="recipeGrid">${
      recipes
        .map(
          (
            r,
          ) => `<article class="card recipeCard"><div class="coverFood">${recipeImage(r)}${btn("editDish", "Edit recipe", "pencil", "icon circle", r.id)}</div>
 <h2>${esc(r.name)}</h2><p>${r.ingredients.map((x) => esc(x.name.split(" (")[0])).join(", ")}</p>${tally(r.ingredients)}
 <div class="recipeActions">${btn("schedule", "Plan", "calendar-plus", "outline", r.id)}${btn("eat", "Log serving", "plus", "primary", r.id)}</div></article>`,
        )
        .join("") ||
      `<article class="card blank">${icon("chef-hat")}<h2>Build your first recipe</h2><p>Pick ingredients from your food library. We’ll add up calories and macros as you go.</p>${btn("newDish", "Create recipe", "plus", "primary")}</article>`
    }</div>`;
}
function editRecipe(r) {
  dialog(
    r?.id ? "Edit recipe" : "New recipe",
    `<form id="builder">${field("name", "Recipe name", r?.name || "", "text", 'required maxlength="60" placeholder="e.g. Paneer roll"')}<small>Enter grams for one serving. Saving recalculates values from your current food library.</small><div id="ingredients"></div>
 ${btn("ingredient", "Add ingredient", "plus", "outline")}<div id="portion"></div>
 <label>Preparation notes (optional)<textarea name="method" rows="3" maxlength="600">${esc(r?.method || "")}</textarea></label>${submit("Save recipe")}${r?.id ? btn("deleteRecipe", "Delete recipe", "trash-2", "danger", r.id) : ""}</form>`,
    true,
  );
  (r?.ingredients || [{}]).forEach(addIngredient);
  $("#ingredients").oninput = portionPreview;
  portionPreview();
  onSubmit("#builder", async (o) => {
    await save("recipe", {
      action: "save",
      name: o.name,
      method: o.method,
      id: r?.id,
      items: readIngredients().map((x) => ({
        food: x.food_name,
        grams: x.grams,
      })),
    });
    view = "recipes";
    render();
    scrollTo(0, 0);
  });
}
function addIngredient(item = {}) {
  const row = document.createElement("div");
  row.className = "ingredient";
  row.innerHTML =
    select(
      "food",
      "Food",
      [
        ["", "Choose a food"],
        ...state.foods.map((f) => [f.food_name, f.food_name]),
      ],
      item.name || "",
    ) +
    field(
      "grams",
      "Grams",
      item.grams || 100,
      "number",
      'step=".1" min=".1" max="5000" required',
    ) +
    btn("dropItem", "Remove ingredient", "x", "icon");
  $("#ingredients").append(row);
  paint();
}
function readIngredients() {
  return [...document.querySelectorAll(".ingredient")].map((r) => {
    let food = state.foods.find(
      (f) => f.food_name === r.querySelector("select").value,
    );
    return { ...food, grams: Number(r.querySelector("input").value) };
  });
}
function portionPreview() {
  $("#portion").innerHTML = tally(readIngredients().filter((x) => x.food_name));
}
function useDish(id, planning = true, date = day, meal = "Lunch") {
  if (!state.studio.recipes.length) {
    editRecipe();
    return;
  }
  dialog(
    planning ? "Plan a meal" : "Log a recipe",
    `<form id="useDish">
 ${select(
   "id",
   "Recipe",
   state.studio.recipes.map((r) => [r.id, r.name]),
   id,
 )}
 <div class="two">${field("date", "Date", date, "date", planning ? "required" : 'required max="' + state.date + '"')}${select(
   "meal",
   "Meal",
   slots.map((x) => [x, x]),
   meal,
 )}</div>
 ${field("servings", "Servings", 1, "number", 'required min=".1" max="20" step=".1"')}
 <div id="review"></div>${submit(planning ? "Add to plan" : "Log recipe")}</form>`,
  );
  const f = $("#useDish");
  function preview() {
    const items = findDish(f.elements.namedItem("id").value).ingredients,
      n = +f.elements.servings.value;
    $("#review").innerHTML =
      tally(items, n) +
      items
        .map((x) => `<small>${esc(x.name)} · ${grams(x.grams * n)} g</small>`)
        .join("");
  }
  f.oninput = preview;
  preview();
  onSubmit("#useDish", async (data) => {
    const res = await api("recipe", {
      ...data,
      action: planning ? "plan" : "log",
    });
    if (planning) {
      if (
        !planStart ||
        data.date < planStart ||
        data.date > addDays(planStart, 6)
      )
        planStart = data.date;
      view = "planner";
    } else {
      day = data.date;
      view = "diary";
    }
    await sync();
    closeDialog();
    notify(res.message);
  });
}
function weekDates() {
  return Array.from({ length: 7 }, (_, i) => addDays(planStart, i));
}
function plannerPage() {
  planStart = planStart || state.date;
  const days = weekDates();
  $("#page").innerHTML =
    headline(
      "Meal planner",
      "Planned meals count toward your diary only when logged.",
      btn("mealIdeas", "Meal ideas", "sparkles", "outline") +
        btn("basket", "Shopping list", "shopping-basket", "outline") +
        btn("schedule", "Plan a meal", "plus", "primary"),
    ) +
    `<div class="planBar"><div class="actions">${btn("stepWeek", "Previous week", "chevron-left", "icon circle", -7)}<b>${dateText(days[0], { month: "short", day: "numeric" })} – ${dateText(days[6], { day: "numeric", month: "short", year: "numeric" })}</b>${btn("stepWeek", "Next week", "chevron-right", "icon circle", 7)}</div>${btn("thisWeek", "Today", "calendar-days", "link")}</div>
 <section class="planGrid">${days
   .map((d) => {
     let meals = state.studio.plans
       .filter((r) => r.day === d)
       .sort((a, b) => slots.indexOf(a.meal) - slots.indexOf(b.meal));
     return (
       `<article class="card planDate ${d === state.date ? "thisDate" : ""}"><div class="row"><h2>${d === state.date ? "Today" : dateText(d, { weekday: "long" })}</h2>${btn("planDay", "Plan for " + dateText(d), "plus", "icon circle", d)}</div><small>${dateText(d, { day: "numeric", month: "short" })} · ${num(meals.reduce((n, r) => n + dishNutrients(r.ingredients), 0))} kcal planned</small>` +
       (meals
         .map(
           (m) =>
             `<div class="slot">${recipeImage(m)}<div><small>${m.meal} · ${num(dishNutrients(m.ingredients))} kcal</small><b>${esc(m.name)}</b><div>${d <= state.date ? btn("complete", "Log meal", "check", "link", m.id) : ""}${btn("discard", "Remove plan", "trash-2", "icon", m.id)}</div></div></div>`,
         )
         .join("") ||
         `<button class="emptyDate" data-action="planDay" data-val="${d}">${icon("calendar-plus")} Add a recipe</button>`) +
       `</article>`
     );
   })
   .join(
     "",
   )}<article class="card planExtra"><h2>Want more options?</h2><p>Save another combination to your recipe collection.</p>${btn("newDish", "New recipe", "chef-hat", "primary")}${btn("go", "My recipes", "arrow-right", "link reverse", "recipes")}</article></section>`;
}
function shopping() {
  const dates = weekDates(),
    totals = new Map();
  for (const plan of state.studio.plans.filter((r) => dates.includes(r.day))) {
    for (const item of plan.ingredients)
      totals.set(item.name, grams((totals.get(item.name) || 0) + item.grams));
  }
  const rows = [...totals.entries()].sort(([a], [b]) => a.localeCompare(b));
  dialog(
    "Shopping list",
    `<p>${dateText(dates[0])} – ${dateText(dates.at(-1))} · ${rows.length} ingredients</p>
 <small>Totals use the preparation in each recipe. Cooked and raw weights differ.</small>
 ${rows.map(([name, g]) => `<label class="shop"><input type="checkbox"><span>${esc(name)}</span><b>${g} g</b></label>`).join("") || "<p>Add a meal to this week to generate your list.</p>"}
 ${rows.length ? btn("downloadList", "Save list", "download", "primary full") : ""}`,
  );
  if (rows.length)
    $('[data-action="downloadList"]').onclick = () => {
      let text =
        "NutriTrack   " +
        dates[0] +
        " - " +
        dates[6] +
        "\n\n" +
        rows
          .map(
            ([n, g], i) =>
              `${document.querySelectorAll(".shop input")[i].checked ? "[x]" : "[ ]"} ${n} - ${g} g`,
          )
          .join("\n");
      const link = document.createElement("a");
      link.href = URL.createObjectURL(new Blob([text], { type: "text/plain" }));
      link.download = "shopping-" + planStart + ".txt";
      link.click();
      setTimeout(() => URL.revokeObjectURL(link.href), 1000);
    };
}
document.addEventListener("click", async (event) => {
  const b = event.target.closest("[data-action]");
  if (!b || b.disabled) return;
  const a = b.dataset.action,
    v = b.dataset.val;
  try {
    switch (a) {
      case "menu":
        document.body.classList.toggle("menu-open");
        break;
      case "settings":
        document.body.classList.remove("menu-open");
        break;
      case "sip":
        b.disabled = true;
        try {
          await api("tracker", { date: day, delta: +v });
          await sync();
        } finally {
          b.disabled = false;
        }
        break;
      case "waterEdit":
        record(v || day, true);
        break;
      case "weight":
        record(v || day, false);
        break;
      case "print":
        window.print();
        break;
      case "fromDiary": {
        const ingredients = state.entries
          .filter((e) => e.date === day && slot(e.time) === Number(v))
          .map((e) => ({ name: e.food_name, grams: e.quantity }));
        editRecipe({
          name: "My " + slots[Number(v)].toLowerCase(),
          ingredients,
        });
        break;
      }
      case "newDish":
        editRecipe();
        break;
      case "editDish":
        editRecipe(findDish(v));
        break;
      case "ingredient":
        addIngredient();
        break;
      case "dropItem":
        b.closest(".ingredient").remove();
        portionPreview();
        break;
      case "deleteRecipe":
        if (confirm("Remove this recipe? Existing plans and logs will stay."))
          await save("recipe", { action: "remove", id: v });
        break;
      case "schedule":
      case "planDay":
        if (!state.studio.recipes.length) {
          notify("First, save a recipe to plan.");
          view = "recipes";
          render();
          return;
        }
        useDish(
          a === "schedule" ? v : null,
          true,
          a === "planDay" ? v : view === "planner" ? planStart : state.date,
        );
        break;
      case "eat":
        useDish(v, false, day, slots[slot(new Date().toTimeString())]);
        break;
      case "stepWeek":
        planStart = addDays(planStart, +v);
        render();
        break;
      case "thisWeek":
        planStart = state.date;
        render();
        break;
      case "basket":
        shopping();
        break;
      case "complete":
      case "discard":
        if (a === "discard" && !confirm("Remove this meal from the plan?"))
          break;
        b.disabled = true;
        try {
          await save("recipe", { action: a, id: v });
        } finally {
          b.disabled = false;
        }
        break;
    }
  } catch (e) {
    errorMsg(e);
  }
});
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape") document.body.classList.remove("menu-open");
});
