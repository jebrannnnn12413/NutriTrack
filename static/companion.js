"use strict";
function changeView(key) {
  document.body.classList.remove("menu-open");
  if (modal.open) closeDialog();
  if (!$("#chat").hidden) showChat();
  view = key;
  render();
  scrollTo(0, 0);
}
const groups8 = [
  ["adapt", "Plan my meals", "calendar-plus", "Make a menu within a budget"],
  ["fridge", "Fridge to recipe", "refrigerator", "Check what you have"],
  ["dining", "Read a menu", "utensils", "Compare dishes and prices"],
  [
    "patterns",
    "Eating patterns",
    "chart-scatter",
    "Explore your recorded days",
  ],
  ["calendar8", "Diary calendar", "calendar-days", "Revisit any day"],
  ["wellness8", "Movement & sleep", "footprints", "Import or record activity"],
  ["diagnose", "System checks", "activity", "Test chat and check updates"],
  ["layout8", "Personalise", "palette", "Choose colours and widgets"],
];
function homeCoach(rows, p) {
  const rem = Math.round(p.calorie_target - total(rows)),
    left = Math.round(p.protein_target - total(rows, "protein"));
  const times = state.studio.plans.filter((x) => x.day === day);
  const text =
    day !== state.date
      ? "Open the diary to review or edit this day."
      : !rows.length
        ? "Start with your first meal or build a menu for today."
        : times.length
          ? times.length +
            " planned meal" +
            (times.length > 1 ? "s" : "") +
            " waiting to be logged. Review before adding more."
          : rem > 0
            ? "You have " +
              num(rem) +
              " kcal left" +
              (left > 0
                ? " and " + left + " g to your protein goal."
                : ". Your protein goal is covered.")
            : "Your recorded intake has reached today’s energy goal.";
  return `<div class="coachStrip"><span class="coachMark">${icon("sparkles")}</span><div><b>Daily companion</b><p>${text}</p></div>
 ${btn("go", "Open companion", "arrow-up-right", "outline reverse", "coach")}</div>`;
}
function companion() {
  const p = state.profile,
    entries = state.entries.filter((x) => x.date === state.date);
  const today = state.studio.plans.filter((x) => x.day === state.date);
  const amount = Math.round(p.calorie_target - total(entries)),
    pro = Math.round(p.protein_target - total(entries, "protein"));
  const routine = state.personal.settings.routine;
  const name = esc(p.display_name?.split(" ")[0] || "there");
  const recent = lastDays(state.date)
    .map((d) => state.entries.filter((x) => x.date === d))
    .filter((x) => x.length);
  const proteinDays = recent.filter(
    (x) => total(x, "protein") >= p.protein_target,
  ).length;
  const copy = entries.length
    ? amount > 0
      ? `${num(amount)} kcal remaining${pro > 0 ? "<br>" + pro + " g protein to go" : ""}`
      : "Daily calorie goal reached"
    : "What’s on your plate?";
  $("#page").innerHTML =
    headline(
      "Daily companion",
      dateText(state.date, { weekday: "long", month: "long", day: "numeric" }) +
        " · " +
        (state.demo ? "Sample diary" : "Your diary"),
      btn("palette8", "Search", "search", "outline") +
        btn("memory", "Preferences", "sliders-horizontal", "outline"),
    ) +
    `<div class="coachHero"><div><div class="tiny8">${icon("sparkles")} TODAY WITH NUTRI</div><h2>${copy}</h2>
 <p>${today.length ? esc(today[0].meal + " · " + today[0].name) + " is on your plan." : entries.length ? "Hi " + name + ", your next menu can use the gaps in today’s diary." : "Describe your meal, take a photo or plan the week."}</p>
 ${routine ? "<p>" + esc(routine) + "</p>" : ""}
 <div class="buttons8">${btn("adapt", "Plan my meals", "calendar-plus", "primary")}${btn("chat", "Ask Nutri", "message-circle", "outline")}</div></div></div>` +
    quickBar() +
    `<div class="tools8">${groups8.map(([key, title, ic, detail]) => `<button data-action="${key}" class="tool8"><i>${icon(ic)}</i><span><b>${title}</b><small>${detail}</small></span>${icon("chevron-right")}</button>`).join("")}</div>
 <section class="card pulse8"><div class="row"><h2>Last seven days</h2>${btn("go", "View week", "arrow-up-right", "link", "progress")}</div>
 <p>${recent.length ? `You logged food on ${recent.length} of 7 days and reached your protein goal on ${proteinDays}. Your recorded days averaged ${num(recent.reduce((n, r) => n + total(r), 0) / recent.length)} kcal.` : "Record your first meal for a weekly summary."}</p>
 <div class="week8">${lastDays(state.date)
   .map((d) => {
     const items = state.entries.filter((x) => x.date === d);
     return `<button data-jump="${d}"><small>${dateText(d, { weekday: "short" })}</small><div><i style="height:${Math.min(100, (90 * total(items)) / p.calorie_target)}%"></i></div><b>${items.length ? num(total(items)) : "—"}</b></button>`;
   })
   .join("")}</div>
 <small>Logged kcal · tap a day for individual meals</small></section>`;
}
function palette8() {
  const commands = [
    ...groups8,
    ...Object.entries(nav).map(([k, [ic, label]]) => [
      "go",
      label,
      ic,
      "Open workspace",
      k,
    ]),
    ["add", "Log food", "plus", "Diary"],
    ["plate", "Scan a plate", "camera", "Vision"],
    ["compare", "Compare foods", "scale", "Compare cost and nutrition"],
    ["memory", "Assistant memory", "brain", "Preferences"],
    ["device", "Offline settings", "smartphone", "Devices"],
  ];
  dialog(
    "Quick actions",
    `<input id="finder" placeholder="Search pages and tools…" autocomplete="off" aria-label="Search actions"><div id="hits8"></div>`,
  );
  const renderHits = () => {
    const hits = commands.filter((c) =>
      c
        .join(" ")
        .toLowerCase()
        .includes($("#finder").value.trim().toLowerCase()),
    );
    $("#hits8").innerHTML =
      hits
        .map(([k, label, ic, desc, v]) => btn(k, label, ic, "findRow", v || ""))
        .join("") || "<p>No matching tools.</p>";
    paint();
  };
  const find = $("#finder");
  find.focus();
  find.oninput = renderHits;
  find.onkeydown = (e) => {
    if (e.key === "Enter") {
      e.preventDefault();
      $("#hits8 button")?.click();
    }
  };
  $("#hits8").addEventListener(
    "click",
    (e) => {
      if (e.target.closest("button")?.dataset.action === "go") closeDialog();
    },
    true,
  );
  renderHits();
}
function planner8() {
  dialog(
    "Build a menu",
    `<p>Fill empty meal slots around your diary and existing plans. You can swap dishes before saving.</p>
 <form id="adaptive"><div class="two">${field("start", "Start date", state.date, "date", 'required min="' + state.date + '"')}${select(
   "days",
   "Duration",
   [
     [1, "One day"],
     [3, "Three days"],
     [7, "One week"],
   ],
   1,
 )}</div>
 <div class="two">${field("budget", "Daily budget (₹)", Math.min(100000, (state.personal.settings.budget || 75) * 4), "number", 'min="1" max="100000" required')}${select(
   "focus",
   "Priority",
   [
     ["balanced", "Calorie target"],
     ["protein", "Protein"],
     ["cost", "Lower cost"],
   ],
   "balanced",
 )}</div>
 <label class="tick"><input type="checkbox" checked name="remaining"> Today, skip earlier meal slots</label>
 <small>Uses example or saved prices, your diet and exclusions. ${state.personal.settings.budget ? "Your ₹" + state.personal.settings.budget + " per-meal limit also applies." : ""} Check ingredients for allergens. A plan may leave gaps.</small>
 ${submit("Preview menu")}</form><div id="menuResults"></div>`,
    true,
  );
  const form = $("#adaptive"),
    panel = $("#menuResults");
  form.oninput = () => panel.replaceChildren();
  onSubmit("#adaptive", async (d) => {
    const key = JSON.stringify([...new FormData(form)]);
    panel.innerHTML = '<div class="shimmer8"></div>';
    let result;
    try {
      result = await api("adapt", {
        ...d,
        time: new Date().toTimeString().slice(0, 5),
      });
    } finally {
      panel.replaceChildren();
    }
    if (!panel.isConnected || key !== JSON.stringify([...new FormData(form)]))
      return;
    const all = result.days.flatMap((day) =>
      day.choices.map((meal) => ({
        day: day.day,
        slot: meal.meal,
        list: [meal, ...meal.alternatives],
        idx: 0,
        selected: true,
      })),
    );
    function draw() {
      const picked = all.filter((m) => m.selected),
        sum = picked.reduce((n, m) => n + m.list[m.idx].cost, 0);
      let over = false;
      panel.innerHTML =
        `<h3>${picked.length} meals · ₹${sum.toFixed(2)} new cost</h3>` +
        result.days
          .map((r) => {
            const selected = picked
              .filter((x) => x.day === r.day)
              .map((x) => x.list[x.idx]);
            const price = r.spent + sumField(selected, "cost");
            if (price > result.budget + 0.001 && selected.length) over = true;
            return `<section class="optionDay"><div class="row"><b>${dateText(r.day, { weekday: "short", month: "short", day: "numeric" })}</b><small>${num(r.existing + sumField(selected, "calories"))} / ${num(result.goal)} kcal · ₹${price.toFixed(2)} / ${result.budget}</small></div>
 ${r.missing ? `<small>${r.missing} unpriced entries excluded from spend.</small>` : ""}
 ${r.occupied.length ? `<small>Already filled · ${r.occupied.join(", ")}</small>` : ""}
 ${all
   .map((m, i) => {
     if (m.day !== r.day) return "";
     const pick = m.list[m.idx];
     return `<article class="pick8"><input type="checkbox" aria-label="Include ${m.slot} on ${r.day}" data-choose="${i}" ${m.selected ? "checked" : ""}>
 <div><small>${m.slot} · ${m.idx === 0 ? esc(pick.reason) : "Alternative"}</small><b>${esc(pick.name)}</b>
 <small>${pick.ingredients.map((x) => x.grams + " g " + esc(x.name)).join(" + ")}</small>
 <small>${Math.round(pick.calories)} kcal · ${pick.protein} g protein · ₹${pick.cost}</small></div>
 ${m.list.length > 1 ? `<button class="outline" data-cycle="${i}">Swap</button>` : ""}</article>`;
   })
   .join("")}
 ${r.open.length > r.choices.length ? "<small>Some slots have no match within the remaining calories or cost. Try another budget or a wider selection.</small>" : r.open.length ? "" : "<small>No open slots in this time range.</small>"}</section>`;
          })
          .join("") +
        (over
          ? '<p class="hint">Swap or deselect meals to stay inside the budget.</p>'
          : picked.length
            ? btn(
                "book8",
                "Add selected meals to planner",
                "check",
                "primary full",
              )
            : "");
      paint();
      panel.querySelectorAll("[data-cycle]").forEach(
        (el) =>
          (el.onclick = () => {
            const m = all[el.dataset.cycle];
            m.idx = (m.idx + 1) % m.list.length;
            draw();
          }),
      );
      panel.querySelectorAll("[data-choose]").forEach(
        (el) =>
          (el.onchange = () => {
            all[el.dataset.choose].selected = el.checked;
            draw();
          }),
      );
      const book = panel.querySelector('[data-action="book8"]');
      if (book)
        book.onclick = async () => {
          book.disabled = true;
          try {
            await save("schedule", {
              plans: picked.map((m) => ({
                day: m.day,
                meal: m.slot,
                ingredients: m.list[m.idx].ingredients,
              })),
              budget: result.budget,
            });
            planStart = result.days[0].day;
            changeView("planner");
          } catch (e) {
            book.disabled = false;
            errorMsg(e);
          }
        };
    }
    draw();
    panel.scrollIntoView({ block: "nearest" });
  });
}
async function reviseMeal(text) {
  const epoch = generation;
  try {
    const r = await api("revise", { text });
    if (epoch !== generation) return;
    const choice = r.change;
    dialog(
      "Edit " + r.meal.toLowerCase(),
      `<p>${esc(text)}</p><form id="revision">
 ${select(
   "id",
   "Only change this item",
   r.items.map((x) => [
     x.entry_id,
     x.food_name + " · " + x.quantity + " g · " + x.time,
   ]),
   r.items[0].entry_id,
 )}
 <small>Other items in this meal will stay as logged.</small>
 ${select(
   "food",
   "Replace with",
   state.foods.map((x) => [x.food_name, x.food_name]),
   choice.name,
 )}
 ${field("grams", "New amount (g)", choice.grams, "number", 'min="0.1" max="5000" step=".1" required')}
 <p class="hint" id="after8"></p>${submit("Confirm change")}</form>`,
    );
    const f = $("#revision");
    function show() {
      const x = r.items.find((i) => i.entry_id === Number(f.elements.id.value)),
        food = state.foods.find((i) => i.food_name === f.elements.food.value);
      $("#after8").textContent =
        x.date +
        " · " +
        num(x.calories) +
        " → " +
        num((food.calories * f.elements.grams.value) / 100) +
        " kcal";
    }
    f.oninput = show;
    show();
    onSubmit("#revision", (d) => {
      const x = r.items.find((i) => i.entry_id === Number(d.id));
      return save("log", { ...d, date: x.date, time: x.time, previous: x });
    });
  } catch (e) {
    errorMsg(e);
  }
}
document.addEventListener("keydown", (e) => {
  if (
    (e.ctrlKey || e.metaKey) &&
    e.key.toLowerCase() === "k" &&
    state?.personal &&
    !$("#workspace").hidden
  ) {
    e.preventDefault();
    if (!modal.open) palette8();
  }
});
