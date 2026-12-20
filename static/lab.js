"use strict";

const sumField = (a, k) => a.reduce((v, x) => v + x[k], 0);
const stat = (label, value, sub) =>
  `<article class="card"><span>${label}</span><strong>${value}</strong><small>${sub}</small></article>`;
async function labPage() {
  const end = day;
  $("#page").innerHTML =
    headline(
      "Insights lab",
      dateText(day, { month: "long", year: "numeric" }) +
        " · Through " +
        dateText(day),
      datePicker() +
        btn("compare", "Compare foods", "scale", "outline") +
        btn("print", "Monthly report", "printer", "primary"),
    ) + '<section id="findings"></section>';
  const panel = $("#findings");
  panel.textContent = "Reading diary…";
  try {
    const r = await api("lab?end=" + end);
    if (!panel.isConnected) return;
    const groups = logsByDay(),
      p = state.profile,
      dates = lastDays(day, 91);
    const rows = state.entries.filter(
      (x) => x.date.startsWith(day.slice(0, 7)) && x.date <= day,
    );
    const keys = ["calories", "protein", "carbs", "fat", "fibre"];
    const targets = [
      p.calorie_target,
      p.protein_target,
      p.carbs_target,
      p.fat_target,
    ];
    const perc = targets.map((v, i) =>
      r.days ? Math.round((total(rows, keys[i]) / r.days / v) * 100) : 0,
    );
    const hit = [...new Set(rows.map((r) => r.date))].filter(
      (d) => total(groups.get(d), "protein") >= p.protein_target,
    ).length;
    const heat = dates
      .map((d) => {
        let ratio = groups.has(d)
          ? total(groups.get(d)) / p.calorie_target
          : null;
        return `<button type="button" data-jump="${d}" class="level${ratio === null ? 0 : ratio < 0.5 ? 1 : ratio < 0.9 ? 2 : ratio <= 1.1 ? 3 : 4}" title="${dateText(d)} · ${ratio === null ? "No entries" : num(total(groups.get(d))) + " kcal"}" aria-label="${dateText(d)}"></button>`;
      })
      .join("");
    const bars = slots
      .map((label, i) => {
        const kcal = total(rows.filter((x) => slot(x.time) === i));
        const share = Math.round((100 * kcal) / (total(rows) || 1));
        return `<div class="meterRow"><b>${label}</b><span><i style="width:${share}%"></i></span><b>${share}%</b></div>`;
      })
      .join("");
    const proteinDays = lastDays(day, 14)
      .map((d) => {
        const g = groups.has(d) ? total(groups.get(d), "protein") : null;
        const label =
          dateText(d) +
          " · " +
          (g === null ? "No entries" : Math.round(g) + " g protein");
        const height =
          g === null ? 0 : Math.min(100, (g / p.protein_target) * 80);
        return `<div title="${label}" aria-label="${label}" role="img"><i style="height:${height}%" class="${height >= 80 ? "met" : ""}"></i></div>`;
      })
      .join("");
    const e = r.energy;
    const flag = r.samples ? "Includes fictional sample entries. " : "";
    const k = (v) => (v == null ? "—" : num(v) + " kcal");
    const f = state.personal.feedback;
    const reviewed = sumField(f, "count"),
      same = sumField(
        f.filter(
          (x) =>
            x.selected.toLowerCase().split(" (")[0] ===
            x.prediction.toLowerCase(),
        ),
        "count",
      );
    panel.innerHTML = `<div class="scoreRow">
 ${stat("Recorded days", r.days, "Month to date")}
 ${stat("Protein goal", hit + " / " + r.days, "Days at or above target")}
 ${stat("Food cost", "₹" + num(r.cost), r.priced + " of " + r.entries + " entries priced")}
 ${stat("Weight vs intake", r.correlation ?? "—", r.pairs + " paired days · 7 needed")}</div>
 <small class="labNote">${flag}Costs use current example prices or your overrides. Correlation describes same-day association only.</small>
 <div class="labGrid">
 <article class="card"><h2>${icon("calendar-days")} Logging history</h2><small>13 weeks · select a day to open the diary</small><div class="heat">${heat}</div>
 <div class="legend">No entry <i class="level0"></i><i class="level1"></i><i class="level2"></i><i class="level3"></i> Near goal <i class="level4"></i> Over 110%</div>
 <div class="proteinDays">${proteinDays}</div><small>Protein · last 14 days · line at ${p.protein_target} g/day</small></article>
 <article class="card"><h2>${icon("clock")} Meal timing</h2><small>Share of logged energy</small>${bars}
 <div class="splitKcal">Weekdays <b>${k(r.weekday)}</b> Weekends <b>${k(r.weekend)}</b></div><small>Daily averages on recorded days</small>
 ${btn("explainLab", "Explain my charts", "sparkles", "link")}</article>
 <article class="card"><h2>${icon("radar")} Daily target coverage</h2><div class="radar"><canvas id="balance"></canvas></div><small>Average per recorded day · ${r.days ? "100% is your saved goal" : "No diary entries"}</small></article>
 <article class="card adaptive"><h2>${icon("activity")} Energy & weight</h2>
 <small>Rolling 28 days · ${e.count} days logged · ${e.weights} weigh-ins</small>
 <h3>${e.maintenance ? num(e.maintenance) + " kcal/day" : e.latest ? e.latest + " kg" : "Building your baseline"}</h3>
 <p>${esc(e.status)}</p>${e.projected != null ? `<small>One week ahead · ${e.projected} ± ${e.band} kg if this trend continues. Approximate range from past fluctuations.</small>` : ""}
 ${e.rate != null ? `<p>Trend <b>${e.rate} kg/week</b> · approximate uncertainty ±${e.spread} kg/week</p><p>Fitted change over 27 days <b>${e.change} kg</b> · logged average ${k(e.average)}</p><small>Expected direction · ${esc(e.goal)}. Observed · ${Math.abs(e.rate) <= e.spread ? "unclear" : e.rate > 0 ? "rising" : "falling"}.${e.variation != null ? " Daily variation " + e.variation + " kcal." : ""}</small>` : ""}
 ${e.latest && e.target ? `<p>Latest ${e.latest} kg · ${grams(Math.abs(e.latest - e.target))} kg from your saved goal.</p>` : ""}
 ${btn("memory", "Set a goal", "arrow-up-right", "link")}</article>
 <article class="card"><h2>${icon("leaf")} Mineral records</h2><small>Monthly totals from user-entered labels</small>
 ${Object.entries(r.micros)
   .map(
     ([key, v]) =>
       `<div class="entry"><b>${key === "iron" ? "Iron" : "Calcium"}</b><span>${v.count ? v.mg + " mg" : "Unknown"}</span><small>${v.count} / ${r.entries} entries</small></div>`,
   )
   .join("")}
 ${btn("detailFood", "Prices & mineral values", "pencil", "link")}</article>
 <article class="card"><h2>${icon("scan")} Scanner feedback</h2><p>${reviewed} regions reviewed · ${same} exact label matches</p><small>Name agreement is not an accuracy benchmark. Repeated corrections affect future suggestions.</small>
 ${f
   .slice(0, 3)
   .map(
     (x) =>
       `<small>${esc(x.prediction)} → ${esc(x.selected)} · ${x.count}×</small>`,
   )
   .join("")}
 ${btn("exportFeedback", "Export feedback", "download", "link")}</article></div>`;
    paint();
    charts.push(
      new Chart($("#balance"), {
        type: "radar",
        data: {
          labels: ["Calories", "Protein", "Carbs", "Fat"],
          datasets: [
            {
              label: "Average %",
              data: perc,
              borderColor: "#18886a",
              backgroundColor: "#32bf922b",
              pointRadius: 3,
            },
            {
              label: "Goal %",
              data: [100, 100, 100, 100],
              borderColor: "#9683db",
              pointRadius: 0,
              borderDash: [4, 4],
            },
          ],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          animation: false,
          scales: {
            r: {
              beginAtZero: true,
              ticks: { display: false },
              grid: { color: "#879c9650" },
              pointLabels: {
                color:
                  document.documentElement.dataset.theme === "dark"
                    ? "#def6ed"
                    : "#375849",
                font: { size: 12 },
              },
            },
          },
          plugins: { legend: { display: false } },
        },
      }),
    );
  } catch (e) {
    panel.textContent = e.message;
  }
}
function foodDetails(name) {
  const prefs = state.personal.settings;
  const chosen =
    state.foods.find((f) => f.food_name === name)?.food_name ||
    state.foods[0]?.food_name;
  dialog(
    "Food details",
    `<form id="labelDetails">${select(
      "name",
      "Food",
      state.foods.map((x) => [x.food_name, x.food_name]),
      chosen,
    )}
 <p>Enter values per 100 g as prepared. Clear a field to remove your override.</p>
 ${field("prices", "Price (₹)", "", "number", 'min="0" step="any"')}
 <div class="two">${field("iron", "Iron (mg)", "", "number", 'min="0" step="any"')}${field("calcium", "Calcium (mg)", "", "number", 'min="0" step="any"')}</div>${submit("Save details")}</form>`,
  );
  const input = $("#labelDetails").elements;
  const keys = ["prices", "iron", "calcium"];
  function fill() {
    for (const key of keys) {
      const n = input.namedItem("name").value;
      input[key].value = prefs[key]?.[n] ?? "";
      input[key].placeholder =
        key === "prices" && state.prices[n] != null
          ? "Example ₹" + state.prices[n]
          : "Unknown";
    }
  }
  input.namedItem("name").onchange = fill;
  fill();
  onSubmit("#labelDetails", (data) =>
    save("memory", {
      ...prefs,
      ...Object.fromEntries(
        keys.map((k) => [k, { ...prefs[k], [data.name]: data[k] }]),
      ),
    }),
  );
}
function compareForm(prompt = "") {
  if (state.foods.length < 2)
    return notify("Save two foods in your library to compare them.");
  const available = state.foods,
    options = available.map((f) => [f.food_name, f.food_name]);
  const found = available.filter((f) =>
    prompt.toLowerCase().includes(f.food_name.toLowerCase().split(" (")[0]),
  );
  const initial = [
    ...new Set([
      ...found,
      ...["Paneer", "Chicken breast (cooked)", "Rajma (boiled)"].map((name) =>
        available.find((f) => f.food_name === name),
      ),
      ...available,
    ]),
  ]
    .filter(Boolean)
    .slice(0, 3);
  dialog(
    "Compare foods",
    `<div id="compare"><div class="compareSelect">${initial.map((f, i) => select("choice" + i, "Food " + (i + 1), options, f.food_name)).join("")}</div>
 <div class="two">${select(
   "basis",
   "Compare by",
   [
     ["grams", "100 grams"],
     ["portion", "Usual portion"],
     ["energy", "200 kcal"],
   ],
   "grams",
 )}
 ${select(
   "rank",
   "Find substitutes",
   [
     ["value", "Protein per ₹"],
     ["density", "Protein per 100 kcal"],
     ["fibre", "More fibre per 100 g"],
     ["price", "Lower cost per 100 g"],
     ["calDensity", "Fewer calories per 100 g"],
     ["similar", "Similar nutrition"],
   ],
   "value",
 )}</div><div id="vs"></div></div>`,
    true,
  );
  function draw() {
    const foods = [...$("#compare").querySelectorAll('[name^="choice"]')].map(
      (el) => available.find((f) => f.food_name === el.value),
    );
    const basis = $('[name="basis"]').value,
      rank = $('[name="rank"]').value;
    function metrics(f) {
      const price = state.prices[f.food_name];
      const scale =
        basis === "grams"
          ? 1
          : basis === "energy"
            ? 200 / f.calories
            : (f.serving_g || 100) / 100;
      const values = Object.fromEntries(
        ["calories", "protein", "carbs", "fat", "fibre"].map((k) => [
          k,
          f[k] == null ? null : f[k] * scale,
        ]),
      );
      return {
        ...values,
        g: scale * 100,
        cost: price == null ? null : price * scale,
        value: price ? f.protein / price : null,
        density: f.calories ? (f.protein * 100) / f.calories : null,
      };
    }
    const results = foods.map(metrics);
    const headings = {
      g: "Grams",
      calories: "kcal",
      protein: "Protein · g",
      carbs: "Carbs · g",
      fat: "Fat · g",
      fibre: "Fibre · g",
      cost: "Cost · ₹",
      value: "Protein g / ₹",
      density: "Protein g / 100 kcal",
    };
    const candidates = state.pantry
      .filter((x) => !foods.some((f) => f.food_name === x.name))
      .map((x) => available.find((f) => f.food_name === x.name))
      .filter(Boolean);
    const score = (f) => {
      if (rank === "calDensity") return -f.calories;
      if (rank === "price")
        return state.prices[f.food_name] == null
          ? null
          : -state.prices[f.food_name];
      if (rank === "similar")
        return -["protein", "carbs", "fat"].reduce(
          (n, k) => n + Math.abs(f[k] - foods[0][k]),
          0,
        );
      return rank === "fibre" ? f.fibre : metrics(f)[rank];
    };
    const best = candidates
      .filter(
        (f) =>
          Number.isFinite(score(f)) &&
          (rank === "similar" ||
            !Number.isFinite(score(foods[0])) ||
            score(f) > score(foods[0])),
      )
      .sort((a, b) => score(b) - score(a))
      .slice(0, 3);
    $("#vs").innerHTML =
      `<div class="scroll"><table><thead><tr><th>Measure</th>${foods.map((f) => `<th>${esc(f.food_name)}</th>`).join("")}</tr></thead><tbody>${Object.entries(
        headings,
      )
        .map(
          ([k, label]) =>
            `<tr><td>${label}</td>${results.map((r) => `<td>${Number.isFinite(r[k]) ? Math.round(r[k] * 100) / 100 : "—"}</td>`).join("")}</tr>`,
        )
        .join("")}</tbody></table></div>
 <small>Check raw vs cooked weights. Prices are examples unless edited. Unknown values appear as dashes.</small><h3>Alternatives to ${esc(foods[0]?.food_name)}</h3>
 ${best.map((f) => btn("swap", f.food_name, "arrow-left-right", "outline", f.food_name)).join(" ") || "No matching alternatives."}<p>${btn("detailFood", "Edit first food’s price", "pencil", "link", foods[0]?.food_name)}</p>`;
    $("#vs")
      .querySelectorAll('[data-action="swap"]')
      .forEach(
        (b) =>
          (b.onclick = () => {
            $("[name=choice0]").value = b.dataset.val;
            draw();
          }),
      );
    paint();
  }
  $("#compare").onchange = draw;
  draw();
}
document.addEventListener("click", (e) => {
  const b = e.target.closest("button");
  if (!b) return;
  if (b.dataset.jump) {
    day = b.dataset.jump;
    view = "diary";
    render();
    scrollTo(0, 0);
  }
  if (b.dataset.action === "explainLab") explainLab();
  if (b.dataset.action === "compare") compareForm();
  if (b.dataset.action === "detailFood") foodDetails(b.dataset.val);
  if (b.dataset.action === "exportFeedback") {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(
      new Blob([JSON.stringify(state.personal.feedback, null, 2)], {
        type: "application/json",
      }),
    );
    a.download = "plate-feedback.json";
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  }
});

async function explainLab() {
  const id = generation,
    end = day;
  try {
    const r = await api("lab?end=" + end);
    if (id !== generation || end !== day) return;
    const byDay = logsByDay();
    const dates = [...byDay.keys()].filter(
      (d) => d <= end && d.startsWith(end.slice(0, 7)),
    );
    const protein = state.profile.protein_target;
    const met = dates.filter(
      (d) => total(byDay.get(d), "protein") >= protein,
    ).length;
    const diff =
      r.weekday != null && r.weekend != null ? r.weekend - r.weekday : null;
    const timing =
      diff === null
        ? "Log at least one weekday and one weekend day to compare them."
        : diff === 0
          ? "Weekdays and weekends have the same average logged energy."
          : `Your weekend average is ${num(Math.abs(diff))} kcal ${diff > 0 ? "higher" : "lower"} than on weekdays. Missing days are excluded.`;
    const observed =
      r.correlation == null
        ? "A correlation needs seven days with both food and weight records, plus some variation in both measurements."
        : `Across ${r.pairs} paired days, the correlation was ${r.correlation}. ${Math.abs(r.correlation) < 0.2 ? "There is little linear association in this sample." : r.correlation > 0 ? "Higher intake and higher scale readings tended to occur together." : "Higher intake tended to coincide with lower scale readings."} Same-day readings cannot establish a cause.`;
    dialog(
      "Your month so far",
      `<small>Local diary calculation · through ${dateText(end)}${r.samples ? " · includes sample meals" : ""}</small>
 <h3>Reading the charts</h3><p>Each square represents a day. Dark green is within 10% of your calorie goal. Select a square to check its meals. The radar chart compares daily averages with your goals.</p>
 ${r.days ? `<h3>Protein</h3><p>You reached ${protein} g on ${met} of ${r.days} recorded days this month. The bars show the last 14 days, including days from the previous month when needed.</p><h3>Weekends</h3><p>${timing}</p>` : "<p>Log a meal for this month to see a personal breakdown.</p>"}
 <h3>Weight and intake</h3><p>${observed}</p><small>${esc(r.energy.status)}</small>
 <h3>Coverage</h3><p>Spending includes ${r.priced} of ${r.entries} entries. Add individual prices or mineral values from labels to improve coverage.</p>`,
    );
  } catch (e) {
    if (id === generation) errorMsg(e);
  }
}
