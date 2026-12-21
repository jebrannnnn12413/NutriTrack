"use strict";
let planStart = null;
function resetStudio() {
  planStart = null;
  document.body.classList.remove("menu-open");
  $("#page").replaceChildren();
  $("#bar").replaceChildren();
}
const logsByDay = () => {
  const groups = new Map();
  for (const r of state.entries) {
    if (!groups.has(r.date)) groups.set(r.date, []);
    groups.get(r.date).push(r);
  }
  return groups;
};
const lastDays = (ending, n = 7) =>
  Array.from({ length: n }, (_, i) => addDays(ending, i + 1 - n));
function sidebar() {
  const p = state.profile,
    person = p.display_name || "My profile",
    grouped = logsByDay();
  let streak = 0;
  while (grouped.has(addDays(state.date, -streak))) streak++;
  const route = (key) =>
    btn("go", nav[key][1], nav[key][0], view === key ? "active" : "", key);
  $("#bar").innerHTML =
    `<div class="mobileTop">${logo}${btn("menu", "Open navigation", "menu", "icon")}</div>
 <div class="scrim" data-action="menu"></div>
 <div class="rail"><div class="brandRow">${logo}${btn("menu", "Close navigation", "x", "icon mobileX")}</div>
 <nav><small>Workspace</small>${["home", "coach", "diary", "planner", "recipes", "foods"].map(route).join("")}
 <small>Insights</small>${["lab", "analytics", "progress", "ideas"].map(route).join("")}</nav>
 <div class="railFoot"><button class="streak" data-action="go" data-val="progress">
 <span>${icon("flame")}${streak} day streak</span>
 <span class="weekDots">${lastDays(state.date)
   .map(
     (d) =>
       `<span>${dateText(d, { weekday: "narrow" })}<b class="${grouped.has(d) ? "yes" : ""}">${grouped.has(d) ? icon("check") : ""}</b></span>`,
   )
   .join("")}</span></button>
 <div class="railTools">${btn("palette8", "Quick actions", "search", "icon")}${btn("settings", "Settings", "settings-2", "railSettings")}${btn("theme", "Toggle theme", "moon", "icon")}</div>
 <button data-action="settings" class="person" aria-label="Profile and settings"><span>${esc(person[0].toUpperCase())}</span><b>${esc(person)}<small>${state.demo ? "Demo account" : "Personal account"}</small></b>${icon("chevrons-up-down")}</button>
 </div></div>`;
}
function macroCard(rows, p) {
  return `<article class="card macroPanel"><div class="row"><h2>Macronutrients</h2>${btn("macro", "Nutrient details", "arrow-up-right", "icon circle")}</div>
 <div class="rings">${macros
   .map((k, i) => {
     let eaten = grams(total(rows, k)),
       goal = p[k + "_target"],
       fraction = eaten / goal;
     return `<div><div class="gauge ${k}"><svg viewBox="0 0 100 100" aria-hidden="true"><circle cx="50" cy="50" r="43" pathLength="100"/><circle cx="50" cy="50" r="43" pathLength="100" stroke-dasharray="${Math.min(1, fraction) * 100} 100"/></svg><div>${icon(["beef", "wheat", "droplet"][i])}<b>${num(fraction * 100)}%</b></div></div>
 <strong>${names[k]}</strong><small><b>${eaten}</b> / ${goal} g</small></div>`;
   })
   .join("")}</div></article>`;
}
function hydration() {
  const w = state.studio.days[day]?.water || 0,
    goal = state.studio.water_goal;
  const level = 82 - Math.min(w / goal, 1) * 68;
  return `<article class="waterPanel"><div><h2>${icon("droplets")} Hydration</h2>
 <div class="amount"><strong>${num(w)}</strong> / ${num(goal)} ml</div>
 <div class="waterBtns">${btn("sip", "250 ml", "plus", "", 250)}${btn("sip", "500 ml", "plus", "", 500)}${btn("waterEdit", "Edit water and goal", "sliders-horizontal", "icon")}</div></div>
 <div class="glassArt"><svg viewBox="0 0 100 104" aria-hidden="true">
 <defs><linearGradient id="ocean" x1="0" y1="0" x2=".45" y2="1"><stop stop-color="#48c8fa"/><stop offset="1" stop-color="#3684e9"/></linearGradient>
 <clipPath id="glassCut"><path d="M12 9 Q12 6 16 6H84Q88 6 88 10L78 88Q77 96 69 96H31Q23 96 22 88Z"/></clipPath></defs>
 <g clip-path="url(#glassCut)"><rect width="100" height="100" fill="#ffffffab"/>
 ${w ? `<path d="M0 ${level}q25 -12 50 0t50 0v100H0Z" fill="#83ddfd"/><path d="M0 ${level}q24 13 50 1t50 0v100H0Z" fill="url(#ocean)"/>` : ""}
 <path d="M21 17L26 56" fill="none" stroke="white" stroke-opacity=".66" stroke-width="4" stroke-linecap="round"/></g>
 <path d="M12 9 Q12 6 16 6H84Q88 6 88 10L78 88Q77 96 69 96H31Q23 96 22 88Z" fill="none" stroke="#fff" stroke-width="3"/>
 <text x="50" y="67" font-size="17" text-anchor="middle" fill="#113d61" font-weight="800">${num((w / goal) * 100)}%</text></svg></div></article>`;
}
function overview(rows, p) {
  const kcal = total(rows),
    goal = p.calorie_target,
    ratio = kcal / goal;
  const hour = new Date().getHours(),
    today = day === state.date;
  const name = esc((p.display_name || "there").split(" ")[0]);
  const heading = today
    ? `Good ${hour < 12 ? "morning" : hour < 17 ? "afternoon" : "evening"}, ${name}<span class="period">.</span>`
    : dateText(day, { weekday: "long", day: "numeric", month: "long" });
  $("#page").innerHTML =
    headline(
      heading,
      today
        ? dateText(day, {
            weekday: "long",
            month: "long",
            day: "numeric",
            year: "numeric",
          })
        : "Your daily overview",
      datePicker() + scanButton() + addButton(),
    ) +
    quickBar() +
    homeCoach(rows, p) +
    `<section class="board"><article class="daily"><div class="dish"></div><div class="dailyText">
 <h2><span>${icon("flame")}</span> Daily calories</h2>
 <div class="energy">${num(kcal)} <span>/ ${num(goal)} kcal</span></div>
 <div class="energyTrack"><i style="width:${Math.min(ratio, 1) * 100}%"></i></div>
 <div class="caption"><span><b>${num(Math.abs(goal - kcal))} kcal</b> ${kcal <= goal ? "remaining" : "over goal"}</span><strong>${num(100 * ratio)}%</strong></div>
 ${btn("settings", "Edit goals", "sliders-horizontal", "goals")}</div></article>
 ${macroCard(rows, p)}
 <article class="card dayMeals"><div class="row"><h2>${today ? "Today’s meals" : "Meals"}</h2>${btn("go", "View diary", "arrow-up-right", "link reverse", "diary")}</div>
 ${mealList(rows, false)}
 <div class="quickLinks">${btn("go", "Meal planner", "calendar-range", "", "planner")}${btn("newDish", "Build recipe", "chef-hat")}</div></article>
 <div class="dashStack">${hydration()}
 <article class="card intake"><div class="row"><h2>Calorie trend</h2><select id="period" aria-label="Trend range">${opts(
   [7, 14, 30, 60, 90].map((n) => [n, n + " days"]),
   period,
 )}</select></div>
 <div class="chart"><canvas id="homeChart" aria-label="Calories per day"></canvas></div><div class="row key"><span>Daily intake</span><span>Goal · ${num(goal)}</span></div></article></div></section>`;
  const groups = logsByDay(),
    dates = lastDays(day, period);
  lineGraph(
    "homeChart",
    dates,
    dates.map((d) => (groups.has(d) ? grams(total(groups.get(d))) : null)),
    "kcal",
    "#18876b",
    goal,
  );
}
function lineGraph(id, dates, values, unit, color, goal = null) {
  let sets = [
    {
      label: unit,
      data: values,
      borderColor: color,
      borderWidth: 2.8,
      fill: true,
      backgroundColor(ctx) {
        const { chart } = ctx,
          area = chart.chartArea;
        if (!area) return color + "12";
        let gradient = chart.ctx.createLinearGradient(
          0,
          area.top,
          0,
          area.bottom,
        );
        gradient.addColorStop(0, color + "61");
        gradient.addColorStop(1, color + "03");
        return gradient;
      },
      pointRadius: dates.length > 16 ? 2 : 3.6,
      pointBackgroundColor: color,
      pointBorderColor: "#fff",
      pointBorderWidth: 1.7,
      tension: 0.32,
      cubicInterpolationMode: "monotone",
    },
  ];
  if (goal)
    sets.push({
      label: "Goal",
      data: dates.map(() => goal),
      borderColor: "#ac9983",
      borderDash: [5, 5],
      borderWidth: 1.4,
      pointRadius: 0,
      fill: false,
    });
  charts.push(
    new Chart($("#" + id), {
      type: "line",
      data: {
        labels: dates.map((d) =>
          dateText(
            d,
            dates.length === 7
              ? { weekday: "short" }
              : { day: "numeric", month: "short" },
          ),
        ),
        datasets: sets,
      },
      options: {
        maintainAspectRatio: false,
        animation: false,
        responsive: true,
        interaction: { mode: "index", intersect: false },
        plugins: {
          legend: { display: false },
          tooltip: { padding: 10, displayColors: false },
        },
        scales: {
          x: {
            grid: { display: false },
            border: { display: false },
            ticks: {
              color: "#737e78",
              maxRotation: 0,
              maxTicksLimit: 7,
              font: { size: 11 },
            },
          },
          y: {
            beginAtZero: unit !== "kg",
            grace: "6%",
            grid: { color: "#edf1ed" },
            border: { display: false },
            ticks: { maxTicksLimit: 4, color: "#76817a", font: { size: 11 } },
          },
        },
      },
    }),
  );
}
function plannedAt(label) {
  return state.studio.plans.find((r) => r.day === day && r.meal === label);
}
function plannedRow(label, action) {
  let r = plannedAt(label);
  return `<div class="meal planned">${recipeImage(r)}<div><b>${label}</b><small>${esc(r.name)} · Planned</small></div>${btn("complete", "Log meal", "check", "pill", r.id)}${action}</div>`;
}
function record(dayToEdit, water) {
  const r = state.studio.days[dayToEdit] || {};
  dialog(
    water ? "Hydration" : "Log weight",
    `<form id="record">
 ${field("date", "Date", dayToEdit, "date", 'required max="' + state.date + '"')}
 ${water ? field("water", "Water logged (ml)", r.water ?? "", "number", 'min="0" max="30000"') + field("goal", "Daily goal (ml)", state.studio.water_goal, "number", 'min="100" max="20000" required') : field("weight", "Weight (kg)", r.weight ?? "", "number", 'step=".01" min="1" max="700"')}
 <small>Leave the measurement blank to clear it for this date. ${water ? "The goal is editable." : "This keeps your profile settings unchanged."}</small>
 ${submit("Save record")}</form>`,
  );
  $("#record [name=date]").onchange = (e) => {
    const k = water ? "water" : "weight";
    $("#record").elements[k].value =
      state.studio.days[e.target.value]?.[k] ?? "";
  };
  onSubmit("#record", (values) => save("tracker", values));
}
function progressPage() {
  const groups = logsByDay(),
    dates = lastDays(day, 7),
    rows = dates.flatMap((d) => groups.get(d) || []),
    days = dates.filter((d) => groups.has(d)).length;
  const measures = state.studio.days,
    weights = lastDays(day, 30).filter((d) => measures[d]?.weight != null),
    wet = dates.filter((d) => measures[d]?.water != null);
  const diff =
    weights.length > 1
      ? grams(measures[weights.at(-1)].weight - measures[weights[0]].weight)
      : null;
  const prev = lastDays(addDays(day, -7)).filter((d) => groups.has(d));
  const avg = days ? total(rows) / days : null,
    last = prev.length
      ? total(prev.flatMap((d) => groups.get(d))) / prev.length
      : null;
  const gap = avg != null && last != null ? Math.round(avg - last) : null;
  $("#page").innerHTML =
    headline(
      "Progress",
      `${dateText(dates[0])} – ${dateText(day)} · ${esc(state.profile.display_name || "My diary")}${state.demo || rows.some((r) => r.source === "demo") ? " · Includes demo data" : ""}`,
      datePicker() +
        btn("weight", "Log weight", "scale", "outline") +
        btn("print", "Print report", "printer", "primary"),
    ) +
    `<div class="scoreRow">${[
      ["calendar-check", "Days logged", days + " / 7", "Meals recorded"],
      [
        "flame",
        "Daily calories",
        days ? num(avg) + " kcal" : "—",
        gap === null
          ? "No comparison yet"
          : (gap > 0 ? "+" : "") + gap + " kcal vs prior week",
      ],
      [
        "beef",
        "Daily protein",
        days ? grams(total(rows, "protein") / days) + " g" : "—",
        "Per logged day",
      ],
      [
        "droplets",
        "Daily water",
        wet.length
          ? num(wet.reduce((n, d) => n + measures[d].water, 0) / wet.length) +
            " ml"
          : "—",
        wet.length + " days recorded",
      ],
    ]
      .map(
        ([ic, label, value, h]) =>
          `<article class="card"><span>${icon(ic)} ${label}</span><strong>${value}</strong><small>${h}</small></article>`,
      )
      .join("")}</div>
 <div id="weekReview" class="lower"></div><div class="grid lower"><article class="card"><div class="row"><h2>Weight history</h2><small>Last 30 days</small></div>
 ${weights.length ? `<div class="avg"><strong>${measures[weights.at(-1)].weight} kg</strong> ${diff === null ? "First record" : (diff > 0 ? "+" : "") + diff + " kg since " + dateText(weights[0])}</div><div class="chart"><canvas id="bodyTrend"></canvas></div>` : `<p>Add your first weight record to start a trend.</p>`}</article>
 <article class="card"><h2>Week in review</h2>${dates.map((d) => `<div class="dayReview"><b>${dateText(d, { weekday: "short" })}</b><div><i style="width:${Math.min(100, (100 * total(groups.get(d) || [])) / state.profile.calorie_target)}%"></i></div><span>${groups.has(d) ? num(total(groups.get(d))) + " kcal" : "—"}</span></div>`).join("")}</article></div>
 <article class="card lower"><h2>Daily breakdown</h2><div class="scroll"><table><thead><tr>${["Day", "kcal", "Protein (g)", "Carbs (g)", "Fat (g)", "Water (ml)", "Weight (kg)", ""].map((x) => `<th>${x}</th>`).join("")}</tr></thead><tbody>${dates.map((d) => `<tr><td>${dateText(d)}</td>${["calories", ...macros].map((k) => `<td>${groups.has(d) ? grams(total(groups.get(d), k)) : "—"}</td>`).join("")}<td>${measures[d]?.water ?? "—"}</td><td>${measures[d]?.weight ?? "—"}</td><td>${btn("weight", "Edit weight", "pencil", "icon", d)}${btn("waterEdit", "Edit water", "droplet", "icon", d)}</td></tr>`).join("")}</tbody></table></div><small>Meals and water are averaged over their recorded days. A dash means no record. The bars use your current ${num(state.profile.calorie_target)} kcal goal.</small></article>`;
  weeklyReview(false);
  if (weights.length)
    lineGraph(
      "bodyTrend",
      weights,
      weights.map((d) => measures[d].weight),
      "kg",
      "#7655bd",
    );
}
