"use strict";
const $ = (s) => document.querySelector(s),
  esc = (v) =>
    String(v ?? "").replace(
      /[&<>"']/g,
      (c) =>
        ({
          "&": "&amp;",
          "<": "&lt;",
          ">": "&gt;",
          '"': "&quot;",
          "'": "&#39;",
        })[c],
    );
const icon = (n) => `<i data-lucide="${n}"></i>`,
  paint = () => lucide.createIcons({ attrs: { "stroke-width": 1.9 } });
const logo = `<div class="logo"><span>${icon("leaf")}</span>NutriTrack</div>`;
const nav = {
  home: ["layout-grid", "Overview"],
  coach: ["sparkles", "Companion"],
  diary: ["book-open", "Food diary"],
  planner: ["calendar-range", "Meal planner"],
  recipes: ["chef-hat", "Recipes"],
  foods: ["apple", "Food library"],
  lab: ["chart-no-axes-combined", "Insights lab"],
  ideas: ["sparkles", "Suggestions"],
  analytics: ["chart-column", "Analytics"],
  progress: ["activity", "Progress"],
};
let state,
  day,
  view = "home",
  trend = "calories",
  period = 7,
  charts = [],
  messages = [],
  generation = 0,
  cloud = false,
  semantic = false,
  toastTimer;
const num = (n) => Math.round(n).toLocaleString("en-US"),
  grams = (n) => Math.round(n * 10) / 10;
const addDays = (s, n) => {
  let d = new Date(s + "T12:00Z");
  d.setUTCDate(d.getUTCDate() + n);
  return d.toISOString().slice(0, 10);
};
const dateText = (
  s,
  options = { weekday: "short", month: "short", day: "numeric" },
) => new Date(s + "T12:00:00").toLocaleDateString("en-US", options);
const total = (rows, key = "calories") =>
  rows.reduce((sum, e) => sum + Number(e[key] || 0), 0);
const names = {
  calories: "Calories",
  protein: "Protein",
  carbs: "Carbs",
  fat: "Fat",
  fibre: "Fibre",
};
const macros = ["protein", "carbs", "fat"],
  colors = {
    calories: "#23826c",
    protein: "#9878dc",
    carbs: "#eaa533",
    fat: "#299d88",
    fibre: "#5377c3",
  };
const btn = (action, label, ic = "", style = "", val = "") =>
  `<button type="button" data-action="${action}" data-val="${esc(val)}" class="${style}" aria-label="${esc(label)}" title="${esc(label)}">${ic ? icon(ic) : ""}${style.split(" ").includes("icon") ? "" : esc(label)}</button>`;
const opts = (pairs, selected) =>
  pairs
    .map(
      ([key, val]) =>
        `<option value="${esc(key)}" ${key == selected ? "selected" : ""}>${esc(val)}</option>`,
    )
    .join("");
function notify(text) {
  clearTimeout(toastTimer);
  let n = $("#notice");
  n.hidden = false;
  n.textContent = text;
  toastTimer = setTimeout(() => (n.hidden = true), 4900);
}
async function api(path, body) {
  let form = body instanceof FormData;
  const res = await fetch(
    "/api/" + path,
    body === undefined
      ? {}
      : {
          method: "POST",
          headers: {
            "X-NutriTrack": "studio",
            ...(form ? {} : { "Content-Type": "application/json" }),
          },
          body: form ? body : JSON.stringify(body),
        },
  );
  if (res.status === 401) {
    login();
    throw Error("Please sign in.");
  }
  const data = await res.json();
  if (!res.ok) throw Error(data.error || "Request failed.");
  return data;
}
function login(register = false) {
  if (state?.profile) {
    try {
      sessionStorage.removeItem(modeKey());
    } catch {}
  }
  document.documentElement.dataset.palette = "lime";
  generation++;
  waiting = false;
  $("#bubble").hidden = false;
  messages = [];
  resetDevice();
  resetStudio();
  cloud = false;
  semantic = false;
  state = null;
  day = null;
  view = "home";
  $("#modal").close();
  $("#workspace").hidden = true;
  $("#chat").hidden = true;
  $("#account").hidden = false;
  $("#question").reset();
  $("#messages").replaceChildren();
  $("#account").innerHTML =
    `<section class="cover"><div class="poster">${logo}<div class="pitch">Eat well.<br>Know more.</div></div><div class="signin"><div>${logo}<h1>${register ? "Create your account" : "Welcome back"}</h1><p>${register ? "Start a personal food diary." : "Sign in to your nutrition dashboard."}</p>
 <form id="access">${register ? '<label>First name<input name="display_name" maxlength="30" autocomplete="given-name"></label>' : ""}
 <label>Username<input name="username" required autocomplete="username" placeholder="Your username"></label>
 <label>Password<input name="password" type="password" required autocomplete="${register ? "new" : "current"}-password" placeholder="${register ? "8+ characters with letters and numbers" : "Your password"}"></label>
 ${register ? '<label>Confirm password<input name="confirm" type="password" required autocomplete="new-password"></label>' : ""}
 <button class="primary">${register ? "Create account" : "Sign in"} ${icon("arrow-right")}</button></form>
 ${register ? "" : btn("recover8", "Use a recovery code", "key-round", "link full")}
 ${btn("demo", "Explore demo", "play", "outline full")}<small>Demo meals are fictional. Use your account to save your own log.</small>
 ${btn("switch", register ? "Already registered? Sign in" : "New here? Create an account", "", "link full", register ? "" : "yes")}</div></div></section>`;
  $("#access").onsubmit = (e) => {
    e.preventDefault();
    access(
      register ? "register" : "login",
      Object.fromEntries(new FormData(e.target)),
    );
  };
  paint();
}
async function access(mode, fields = {}) {
  $("#account")
    .querySelectorAll("button")
    .forEach((b) => (b.disabled = true));
  const active = $('#account [data-action="demo"]');
  if (mode === "demo") active.textContent = "Preparing your demo…";
  try {
    await api("access", { mode, ...fields });
    await sync();
    if (mode === "register") intro8();
  } catch (e) {
    notify(e.message);
  } finally {
    if (active) active.textContent = "Explore demo";
    $("#account")
      .querySelectorAll("button")
      .forEach((b) => (b.disabled = false));
  }
}
async function sync() {
  state = await api("state");
  if (state.signed_out) {
    login();
    return;
  }
  if (!day) {
    restoreMode();
    checkOnOpen();
  }
  if (!state.ai) cloud = false;
  day = day || state.date;
  $("#workspace").hidden = false;
  $("#account").hidden = true;
  $("#account").replaceChildren();
  deviceSync();
  render();
}
function headline(title, sub, actions = "") {
  return `<section class="headline"><div><h1>${title}</h1><p>${sub}</p></div><div class="actions">${actions}</div></section>`;
}
function datePicker() {
  return `<div class="datebar">${btn("prev", "Previous day", "chevron-left", "icon")}<label>${icon("calendar-days")}${day === state.date ? "Today, " : ""}${dateText(day, { month: "short", day: "numeric" })}<input id="day" type="date" aria-label="Diary date" value="${day}" max="${state.date}"></label><button data-action="next" aria-label="Next day" class="icon" ${day >= state.date ? "disabled" : ""}>${icon("chevron-right")}</button></div>`;
}
const scanButton = () => btn("scan", "Scan food", "scan-line", "outline");
const addButton = () => btn("add", "Log food", "plus", "primary");
function render() {
  charts.forEach((chart) => chart.destroy());
  charts = [];
  const p = state.profile,
    rows = state.entries.filter((e) => e.date === day),
    kcal = total(rows),
    main = $("#page");
  sidebar();
  if (view === "home") {
    overview(rows, p);
  } else if (view === "coach") companion();
  else if (view === "diary")
    main.innerHTML =
      headline(
        "Food diary",
        num(kcal) +
          " kcal logged · " +
          grams(total(rows, "fibre")) +
          " g known fibre",
        datePicker() +
          btn("calendar8", "Calendar", "calendar-days", "outline") +
          scanButton() +
          addButton(),
      ) + `<div class="card">${mealList(rows, true)}</div>`;
  else if (view === "planner") plannerPage();
  else if (view === "recipes") recipesPage();
  else if (view === "progress") progressPage();
  else if (view === "foods") library();
  else if (view === "lab") labPage();
  else if (view === "analytics") analyticsPage();
  else if (view === "ideas") ideas("");
  layout8();
  paint();
}
const slots = ["Breakfast", "Lunch", "Snack", "Dinner"];
function slot(t) {
  const h = parseInt(t, 10) || 0;
  return h < 11 ? 0 : h < 15 ? 1 : h < 18 ? 2 : 3;
}
function thumb(title) {
  let tests = [
    /oats|porridge/,
    /chicken|broccoli/,
    /curd|yogurt/,
    /dal|roti/,
    /paneer/,
    /egg/,
    /apple|banana|mango|orange|fruit/,
    /salad|spinach/,
    /biryani|rice/,
  ];
  let i = tests.findIndex((r) => r.test(title.toLowerCase()));
  return i < 0
    ? `<span class="thumb">${icon("utensils")}</span>`
    : `<span aria-hidden="true" class="thumb" style="background-image:url(/static/meals.webp);background-position:${(i % 3) * 50}% ${Math.floor(i / 3) * 50}%"></span>`;
}
function mealList(rows, details) {
  return slots
    .map((label, i) => {
      const group = rows.filter((e) => slot(e.time) === i),
        list = group.map((e) => e.food_name.split(" (")[0]).join(", ");
      let action = btn(
        "add",
        "Add to " + label,
        "plus",
        "icon circle",
        ["08:30", "13:00", "16:00", "19:30"][i],
      );
      if (!group.length && !details && plannedAt(label))
        return plannedRow(label, action);
      if (!group.length)
        return `<div class="meal"><span class="thumb">${icon(["sunrise", "sun", "coffee", "moon"][i])}</span><div><b>${label}</b><small>No entries</small></div>${action}</div>`;
      return (
        `<div class="meal">${thumb(list)}<div><b>${label}</b><small>${details ? group.length + (group.length === 1 ? " item" : " items") : esc(list)}</small></div><strong>${num(total(group))} <small>kcal</small></strong>${details ? btn("fromDiary", "Save " + label + " as recipe", "bookmark-plus", "icon circle", i) : ""}${action}</div>` +
        (details
          ? group
              .map(
                (e) =>
                  `<div class="entry"><div>${esc(e.food_name)}<small>${esc(e.time)} · ${e.quantity} g · ${e.protein} g protein ${e.source === "demo" ? " · Sample" : ""}</small></div>${num(e.calories)} kcal${btn("edit", "Edit entry", "pencil", "icon", e.entry_id)}${btn("delete", "Remove entry", "trash-2", "icon", e.entry_id)}</div>`,
              )
              .join("")
          : "")
      );
    })
    .join("");
}
function series(key) {
  return Array.from({ length: period }, (_, i) => {
    const date = addDays(day, i + 1 - period),
      rows = state.entries.filter((e) => e.date === date && e[key] != null);
    return { date, value: rows.length ? grams(total(rows, key)) : null };
  });
}
function graphHeader(key) {
  const vals = series(key).filter((r) => r.value != null),
    avg = vals.length ? num(total(vals, "value") / vals.length) : "—";
  return `<div class="avg"><strong>${avg}</strong> ${key === "calories" ? "kcal" : "g"} / logged day</div><div class="chart"><canvas id="graph"></canvas></div><small class="legend"><span></span>${names[key]} ${key === "fibre" ? "" : `<em></em>Goal · ${num(state.profile[(key === "calories" ? "calorie" : key) + "_target"])}`}</small>`;
}
function plot(id, labels, sets, max) {
  const chart = new Chart($("#" + id), {
    type: "bar",
    data: { labels, datasets: sets },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      animation: false,
      interaction: { intersect: false, mode: "index" },
      plugins: {
        legend: {
          display: id !== "graph",
          position: "bottom",
          labels: { usePointStyle: true, boxHeight: 6 },
        },
        tooltip: { padding: 11, cornerRadius: 10 },
      },
      scales: {
        x: {
          grid: { display: false },
          border: { display: false },
          ticks: { maxRotation: 0, maxTicksLimit: 9, color: "#797a80" },
        },
        y: {
          beginAtZero: true,
          suggestedMax: max,
          border: { display: false },
          grid: { color: "#f0efec" },
          ticks: { maxTicksLimit: 5, color: "#89898c" },
        },
      },
    },
  });
  charts.push(chart);
}
function draw(key) {
  const rows = series(key),
    color = colors[key],
    goal = state.profile[(key === "calories" ? "calorie" : key) + "_target"];
  const labels = rows.map((r) =>
    dateText(
      r.date,
      period === 7 ? { weekday: "short" } : { day: "numeric", month: "short" },
    ),
  );
  const sets = [
    {
      label: names[key],
      data: rows.map((r) => r.value),
      backgroundColor: rows.map((r, i) =>
        i === period - 1 ? color : color + "62",
      ),
      borderRadius: 7,
      maxBarThickness: 33,
      hoverBackgroundColor: color,
    },
  ];
  if (goal)
    sets.push({
      type: "line",
      label: "Goal",
      data: rows.map(() => goal),
      borderColor: "#77736e",
      borderWidth: 1.4,
      borderDash: [5, 5],
      pointRadius: 0,
    });
  plot("graph", labels, sets, goal ? goal * 1.1 : undefined);
}
function analyticsPage() {
  const days = series(trend).filter((r) => r.value !== null);
  $("#page").innerHTML =
    headline(
      "Analytics",
      "Trends through " + dateText(day),
      datePicker() + btn("forecast", "ML forecast", "trending-up", "primary"),
    ) +
    `<div class="card"><div class="row"><select id="trend" aria-label="Nutrient">${opts(Object.entries(names), trend)}</select><select id="period">${opts(
      [7, 14, 30, 60, 90].map((n) => [n, n + " days"]),
      period,
    )}</select></div>${graphHeader(trend)}</div><div class="grid lower"><div class="card"><h2>Top foods by calories</h2>${leaders()}</div><div class="card"><h2>Logging patterns</h2><div id="patterns"></div></div></div>`;
  draw(trend);
  api("insights?day=" + day + "&period=" + period)
    .then((d) => {
      if ($("#patterns"))
        $("#patterns").innerHTML = d.rows
          .map(([n, v]) => `<p class="row">${esc(n)} <b>${esc(v)}</b></p>`)
          .join("");
    })
    .catch((e) => notify(e.message));
}
function leaders() {
  const foods = new Map();
  for (let e of state.entries.filter(
    (e) => e.date <= day && e.date > addDays(day, -period),
  ))
    foods.set(e.food_name, (foods.get(e.food_name) || 0) + e.calories);
  return (
    [...foods.entries()]
      .sort((a, b) => b[1] - a[1])
      .slice(0, 6)
      .map(([n, c]) => `<p class="row">${esc(n)} <b>${num(c)} kcal</b></p>`)
      .join("") || "<p>No meals in this period.</p>"
  );
}
function library() {
  $("#page").innerHTML =
    headline(
      "Food library",
      num(state.foods.length) +
        " saved foods · " +
        num(state.catalog_size) +
        " USDA records available offline · Per 100 g",
      btn("barcode", "Scan package", "scan-barcode", "outline") +
        btn("usda", "Search USDA", "search", "outline") +
        btn("newFood", "Add food", "plus", "primary"),
    ) +
    `<div class="card"><div class="actions"><input id="search" placeholder="Search foods or barcodes" aria-label="Search foods"><select id="category">${opts(
      [
        ["", "All categories"],
        ...Array.from(new Set(state.foods.map((f) => f.category)))
          .sort()
          .map((k) => [k, k]),
      ],
    )}</select></div><div id="results"></div></div>`;
  listFoods();
}
function listFoods() {
  const q = $("#search").value.toLowerCase(),
    category = $("#category").value;
  $("#results").innerHTML =
    state.foods
      .filter(
        (f) =>
          (f.food_name.toLowerCase().includes(q) ||
            (f.source === "barcode" && f.external_id.includes(q))) &&
          (!category || category === f.category),
      )
      .map(
        (f) =>
          `<div class="meal">${thumb(f.food_name)}<div><b>${esc(f.food_name)}</b><small>${f.protein}g protein · ${f.carbs}g carbs · ${f.fat}g fat</small></div><strong>${f.calories} <small>kcal</small></strong>${btn("editFood", "Edit food", "pencil", "icon", f.food_id)}${btn("choose", "Log this food", "plus", "icon circle", f.food_name)}</div>`,
      )
      .join("") || "<p>No matching foods. Try USDA or add your own.</p>";
  paint();
}
async function ideas(focus) {
  $("#page").innerHTML =
    headline(
      "Suggestions",
      "Based on today’s remaining targets and your dietary preference.",
      `<select id="focus">${opts([["", "Automatic focus"], ...macros.map((k) => [k, names[k]])], focus)}</select>` +
        btn("mealIdeas", "Meal ideas", "sparkles", "primary") +
        btn("settings", "Preferences", "settings-2", "outline"),
    ) + '<div id="ideas">Finding options…</div>';
  try {
    let d = await api("ideas?focus=" + focus);
    if (!$("#ideas")) return;
    $("#ideas").innerHTML =
      `<article class="card"><h2>${names[d.focus]} options</h2>${d.singles.map((item) => `<div class="meal">${thumb(item.food_name)}<div><b>${esc(item.food_name)}</b><small>${esc(item.reason)}</small></div>${btn("choose", "Review portion", "plus", "icon circle", item.food_name)}</div>`).join("") || "<p>No serving matches this focus and your preferences today. You can still log any meal.</p>"}</article>` +
      (d.combos.length
        ? `<article class="card lower"><h2>Meal combinations</h2>${d.combos.map((c) => `<div class="entry"><div>${esc(c.reason)}<small>${c.items.map((i) => esc(i.food_name) + " · " + i.serving_g + " g").join(" + ")}</small></div></div>`).join("")}</article>`
        : "");
    paint();
  } catch (e) {
    notify(e.message);
  }
}
