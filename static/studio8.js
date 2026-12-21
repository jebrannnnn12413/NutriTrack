"use strict";
function calendar8(start = day) {
  const group = logsByDay(),
    first = start.slice(0, 7) + "-01",
    next = addDays(first, 32).slice(0, 7) + "-01",
    last = addDays(next, -1),
    count = Number(last.slice(-2));
  const offset = (new Date(first + "T12:00:00").getDay() + 6) % 7;
  dialog(
    "Diary calendar",
    `<div class="row">${btn("earlier8", "Previous month", "chevron-left", "icon")}<h3>${dateText(first, { month: "long", year: "numeric" })}</h3>${next <= state.date ? btn("later8", "Next month", "chevron-right", "icon") : "<span></span>"}</div><div id="cal8">
 ${["M", "T", "W", "T", "F", "S", "S"].map((l) => "<b>" + l + "</b>").join("")}${"<span></span>".repeat(offset)}
 ${Array.from({ length: count }, (_, i) => {
   const d = addDays(first, i),
     items = group.get(d);
   return `<button data-jump="${d}" class="${d === day ? "chosen8" : items ? "has8" : ""}" ${d > state.date ? "disabled" : ""}>${i + 1}<small>${items ? num(total(items)) : "·"}</small></button>`;
 }).join("")}</div><small>Daily kcal · a dot means no meals recorded.</small>`,
    true,
  );
  $("#cal8").onclick = (e) => {
    if (e.target.closest("[data-jump]")) closeDialog();
  };
  $('[data-action="earlier8"]').onclick = () => calendar8(addDays(first, -1));
  const later = $('[data-action="later8"]');
  if (later) later.onclick = () => calendar8(next);
}
async function patterns8() {
  dialog("Eating patterns", '<div id="study8" class="shimmer8"></div>', true);
  const panel = $("#study8"),
    r = await api("patterns?end=" + state.date);
  if (!panel.isConnected) return;
  panel.className = "";
  panel.innerHTML = `<p>${r.days} recorded days in the last 90. ${r.demo ? "Includes fictional meals." : ""}</p>
 ${
   r.days < 14
     ? "<p>Log at least 14 days to compare recurring patterns.</p>"
     : `
 <p>Days are grouped by calories, protein, evening share and number of meal slots. Incomplete logs can change the groups.</p>
 ${r.groups.map((g, i) => `<div class="cluster8"><div class="row"><b>Pattern ${i + 1} · ${g.days} days</b><small>${g.slots} meal slots on average</small></div><p>${num(g.kcal)} kcal · ${g.protein} g protein · ${g.evening}% after 6 pm</p><div class="bar8"><i style="width:${g.evening}%"></i></div><details><summary>See dates</summary><div class="dateList8">${g.dates.map((d) => `<button data-jump="${d}">${dateText(d)}</button>`).join("")}</div></details></div>`).join("") || "Not enough variation to separate days."}
 <h3>Entries worth checking</h3><small>Unusual totals compared with your median of ${num(r.median)} kcal. Check for missed or duplicate entries.</small>
 <div class="dateList8">${r.unusual.map((x) => `<button data-jump="${x.day}">${dateText(x.day)} · ${num(x.kcal)} kcal</button>`).join("") || "No outliers found."}</div>
 ${r.errors ? `<h3>How predictable were your days?</h3><p>On ${r.errors.days} past dates, using the previous seven logged days missed by ${r.errors.recent} kcal on average. Using previous matching weekdays missed by ${r.errors.weekday} kcal.</p>` : ""}
 <small>Local K-means grouping · median absolute deviation for outliers · historical comparisons only.</small>`
 }`;
  panel.onclick = (e) => {
    if (e.target.closest("[data-jump]")) closeDialog();
  };
}
function dining8() {
  dialog(
    "Compare a menu",
    `<p>Scan an English menu or paste dishes, one per line. Check every match and adjust the portions.</p>
 <details><summary>Read a photo</summary>${photoBox("Menu image", "Use straight, clear text.", "scan")}</details>
 <form id="dining8"><label>Menu<textarea maxlength="5000" name="text" rows="5" required placeholder="Paneer curry ₹140&#10;Dal ₹90&#10;Roti ₹12"></textarea></label>${submit("Match dishes")}</form><div id="diners"></div>`,
    true,
  );
  const form = $("#dining8"),
    out = $("#diners");
  bindReader(async (file, current, status) => {
    const text = await recognize(file, status);
    if (current()) form.elements.text.value = text;
  });
  form.oninput = () => out.replaceChildren();
  onSubmit("#dining8", async (data) => {
    const r = await api("menu", data);
    if (!out.isConnected) return;
    const options = state.foods.map((f) => [f.food_name, f.food_name]);
    out.innerHTML = `<p>Estimated from your food library. A price may be a menu number. Verify restaurant ingredients and allergens yourself.</p>
 ${r.missing.length ? `<small>Unmatched · ${esc(r.missing.join(", "))}</small>` : ""}
 ${r.lines.map((x, i) => `<section class="plateChoice"><b>${esc(x.line)}</b><small class="dietWarning" hidden>Outside saved preferences</small>${select("match" + i, "Library food", options, x.food)}<div class="two">${field("grams", "Weight (g)", x.grams, "number", 'step=".1" min="0.1" max="5000" required')}${field("price", "Menu price (₹)", x.price ?? "", "number", 'min="0" step=".01"')}</div><div class="row"><small class="estimate8"></small>${btn("logChoice", "Review", "plus", "outline")}</div></section>`).join("")}`;
    out.querySelectorAll("section").forEach((card) => {
      const values = () => ({
        name: card.querySelector("select").value,
        grams: Number(card.querySelector("[name=grams]").value),
      });
      function update() {
        const x = values(),
          f = state.foods.find((t) => t.food_name === x.name),
          cost = Number(card.querySelector("[name=price]").value),
          protein = (f.protein * x.grams) / 100;
        card.querySelector(".dietWarning").hidden = r.allowed.includes(x.name);
        card.querySelector(".estimate8").textContent =
          num((f.calories * x.grams) / 100) +
          " kcal · " +
          grams(protein) +
          " g protein" +
          (cost > 0 ? " · " + (protein / cost).toFixed(2) + " g/₹" : "");
      }
      update();
      card.oninput = update;
      card.querySelector("button").onclick = () =>
        reviewMeal(
          {
            date: day,
            time: new Date().toTimeString().slice(0, 5),
            items: [values()],
          },
          "Restaurant estimate · verify ingredients",
        );
    });
    paint();
    out.scrollIntoView({ block: "nearest" });
  });
}
function setup8() {
  dialog(
    "Make it yours",
    `<form id="look8">${select(
      "accent",
      "Colour palette",
      [
        ["lime", "Lime & pine"],
        ["iris", "Iris & midnight"],
        ["lagoon", "Mint & teal"],
      ],
      pref8().accent || "lime",
    )}
 <h3>Overview widgets</h3>${Object.entries({
   coach: "Daily companion",
   water: "Hydration",
   trend: "Calorie trend",
 })
   .map(
     ([key, text]) =>
       `<label class="tick"><input type="checkbox" name="${key}" ${pref8()[key] === false ? "" : "checked"}>${text}</label>`,
   )
   .join("")}${submit("Save layout")}</form>`,
  );
  onSubmit("#look8", (d) => {
    localStorage.setItem(
      "look8" + state.personal.ref,
      JSON.stringify({
        accent: d.accent,
        coach: !!d.coach,
        water: !!d.water,
        trend: !!d.trend,
      }),
    );
    closeDialog();
    render();
  });
}
function pref8() {
  try {
    return JSON.parse(localStorage.getItem("look8" + state.personal.ref)) || {};
  } catch {
    return {};
  }
}
function layout8() {
  const p = pref8();
  document.documentElement.dataset.palette = p.accent || "lime";
  for (const [key, sel] of Object.entries({
    coach: ".coachStrip",
    trend: ".intake",
    water: ".waterPanel",
  })) {
    const el = $("#page " + sel);
    if (el) el.hidden = p[key] === false;
  }
}
async function system8() {
  dialog("System checks", '<div id="status8" class="shimmer8"></div>');
  const out = $("#status8"),
    now = performance.now();
  const r = await api("health");
  if (!out.isConnected) return;
  out.className = "";
  const line = (label, value) =>
    `<div class="checkRow"><b>${label}</b><span>${esc(value)}</span></div>`;
  out.innerHTML = `<small>NutriTrack 8.0 · ${Math.round(performance.now() - now)} ms to check</small>
 ${line("Database", r.database ? "OK · schema " + r.schema : "Check failed")}
 ${line("Local library", num(state.catalog_size) + " foods · " + r.notes + " notes")}
 ${line("Offline shell", navigator.serviceWorker?.controller ? "Ready" : "Unavailable or loading")}
 ${line("Gemini", r.key ? "Key detected" : "No key")}
 ${line("Model", r.model)}
 <p>Test the full answer path with a sample iron question. This sends a sample prompt and public notes to Google. No diary entries or personal preferences are included.</p>
 ${btn("probe8", "Test Gemini chat", "sparkles", "primary full")}<div id="probeOut" role="status"></div>
 <details><summary>Optional components</summary>${Object.entries(r.models)
   .map(([k, v]) => line(k, v ? "Installed" : "Missing"))
   .join("")}<small>Model weights are checked when first used.</small>
 ${r.indian ? line("Indian dish test", r.indian.correct + " of " + r.indian.test + " ranked first") : ""}</details>
 ${btn("updates8", "Check GitHub for updates", "refresh-cw", "outline full")}<small id="updateMsg">Compares this installation with the main branch on GitHub.</small><label class="tick"><input id="auto8" type="checkbox"> Check GitHub once daily on sign-in</label>`;
  paint();
  const automatic = $("#auto8"),
    setting = "check-git." + state.personal.ref;
  automatic.checked = localStorage.getItem(setting) === "yes";
  automatic.disabled = state.demo;
  automatic.onchange = () =>
    localStorage.setItem(setting, automatic.checked ? "yes" : "no");
  const probe = $('[data-action="probe8"]');
  probe.disabled = !r.key;
  probe.onclick = async () => {
    const box = $("#probeOut");
    box.textContent = "Waiting for Gemini…";
    probe.disabled = true;
    try {
      const x = await api("probe", {});
      if (!box.isConnected) return;
      box.innerHTML =
        `<p><b>${x.provider === "gemini" ? "Gemini · " + esc(x.model) : "Local fallback"}</b></p><p>${esc(x.reason || x.content)}</p>` +
        (x.provider === "gemini"
          ? btn("enableChat", "Use Gemini in chat", "sparkles", "outline full")
          : "");
      paint();
    } catch (e) {
      box.textContent = e.message;
    } finally {
      probe.disabled = false;
    }
  };
  $('[data-action="updates8"]').onclick = () => checkVersion8($("#updateMsg"));
}
async function checkVersion8(out) {
  if (out) out.textContent = "Checking…";
  try {
    const r = await api("updates", {});
    if (out) out.textContent = r.message;
    if (r.update) {
      const button = $('[data-action="diagnose"]');
      button?.classList.add("newVersion");
      notify(r.message);
    }
  } catch (e) {
    if (out) out.textContent = e.message;
  }
}
function intro8() {
  const key = "welcome8" + state.personal.ref;
  if (state.demo || localStorage.getItem(key) || state.entries.length) return;
  localStorage.setItem(key, "1");
  dialog(
    "Welcome to NutriTrack",
    `<section class="intro8"><span>${icon("leaf")}</span><h3>Start with one meal.</h3><p>Try typing “2 roti and a katori dal”. Check the portions before you save.</p></section>
 ${btn("start8", "Log my first meal", "plus", "primary full")}${btn("settings", "Set my goals", "target", "outline full")}${btn("close", "Explore on my own", "arrow-right", "link full")}`,
  );
}
function recover8() {
  dialog(
    "Reset your password",
    `<form id="restore8">${field("username", "Username")}${field("code", "One-time recovery code", "", "password")}${field("password", "New password", "", "password")}${field("confirm", "Confirm password", "", "password")}${submit("Reset password")}</form>`,
  );
  onSubmit("#restore8", async (d) => {
    const result = await api("access", { mode: "recover", ...d });
    closeDialog();
    login();
    notify(result.message);
  });
}
const actions8 = {
  recover8,
  adapt: planner8,
  calendar8: () => calendar8(),
  dining: dining8,
  patterns: patterns8,
  diagnose: system8,
  layout8: setup8,
  palette8,
  fridge: () => openPlate(true),
  start8: () => {
    closeDialog();
    $("#quick input")?.focus();
  },
  wellness8: () => activity8(),
};
document.addEventListener("click", (e) => {
  const el = e.target.closest("[data-action]");
  if (!el || !Object.hasOwn(actions8, el.dataset.action)) return;
  Promise.resolve()
    .then(() => actions8[el.dataset.action]())
    .catch(errorMsg);
});

async function activity8() {
  dialog(
    "Movement & sleep",
    '<div id="activity8" class="shimmer8"></div>',
    true,
  );
  const panel = $("#activity8");
  function draw(data) {
    if (!panel.isConnected) return;
    const rows = data.rows;
    panel.className = "";
    panel.innerHTML = `<small>These records are kept separate from your calorie goals. Blank fields keep previous values.</small>
 <form id="movement"><div class="two">${field("date", "Date", state.date, "date", 'required max="' + state.date + '"')}${field("steps", "Steps", "", "number", 'min="0" max="200000"')}${field("minutes", "Active minutes", "", "number", 'min="0" max="1440" step="any"')}${field("sleep", "Sleep (hours)", "", "number", 'min="0" max="24" step=".1"')}</div>${submit("Save activity")}</form>
 <details><summary>Import a tracker CSV</summary><small>Export your daily totals as a simple CSV with the header date,steps,minutes,sleep. Use YYYY-MM-DD and decimal hours. Up to 366 rows.</small>
 <input type="file" accept=".csv,text/csv" id="wearable"><div id="importActivity"></div></details>
 <h3>Last 90 records</h3>${rows.length ? `<div class="scroll"><table><thead><tr><th>Date</th><th>Steps</th><th>Active min</th><th>Sleep h</th></tr></thead><tbody>${rows.map((x) => `<tr><td>${esc(x.day)}</td><td>${x.steps ?? "—"}</td><td>${x.minutes ?? "—"}</td><td>${x.sleep ?? "—"}</td></tr>`).join("")}</tbody></table></div>` : "<p>No activity logged yet.</p>"}`;
    const f = $("#movement");
    f.elements.date.onchange = () => {
      const row = rows.find((r) => r.day === f.elements.date.value);
      for (const k of ["sleep", "steps", "minutes"])
        f.elements[k].value = row?.[k] ?? "";
    };
    f.elements.date.onchange();
    onSubmit("#movement", async (d) => {
      draw(await api("activity", { rows: [d] }));
      notify("Activity saved");
    });
    $("#wearable").onchange = async (e) => {
      const file = e.target.files[0],
        target = $("#importActivity");
      target.replaceChildren();
      if (!file || file.size > 50000)
        return errorMsg(Error("Choose a CSV under 50 KB."));
      const [header, ...body] = (await file.text()).trim().split(/\r?\n/);
      if (
        header.toLowerCase().trim() !== "date,steps,minutes,sleep" ||
        body.some((s) => s.split(",").length !== 4)
      )
        return errorMsg(Error("Expected date,steps,minutes,sleep"));
      const parsed = body.map((line) => {
        const [date, steps, minutes, sleep] = line
          .split(",")
          .map((s) => s.trim());
        return { date, steps, minutes, sleep };
      });
      target.innerHTML = btn(
        "confirmActivity",
        "Import and update " + parsed.length + " records",
        "upload",
        "outline full",
      );
      paint();
      target.querySelector("button").onclick = async () => {
        try {
          draw(await api("activity", { rows: parsed }));
          notify("Activity imported");
        } catch (e) {
          errorMsg(e);
        }
      };
    };
  }
  draw(await api("activity"));
}

function checkOnOpen() {
  if (!state?.personal || state.demo) return;
  const ref = state.personal.ref;
  const checked = "check-time." + ref;
  if (
    localStorage.getItem("check-git." + ref) === "yes" &&
    Date.now() - Number(localStorage.getItem(checked) || 0) > 86400000
  ) {
    localStorage.setItem(checked, String(Date.now()));
    checkVersion8();
  }
}

let lastVisible = Date.now();
document.addEventListener("visibilitychange", () => {
  if (document.hidden) {
    lastVisible = Date.now();
    return;
  }
  if (
    !navigator.onLine ||
    !state?.personal ||
    $("#workspace").hidden ||
    modal.open ||
    !$("#chat").hidden ||
    Date.now() - lastVisible < 60000
  )
    return;
  if ($("#quick input")?.value || view !== "home") return;
  const wasToday = day === state.date;
  sync()
    .then(() => {
      if (wasToday && state && state.date !== day) {
        day = state.date;
        render();
      }
    })
    .catch(() => notify("Reconnect to refresh the diary."));
});
