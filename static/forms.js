"use strict";
const modal = $("#modal");
let scanUrl,
  requestId = 0,
  forecastChart,
  waiting = false;
function dialog(title, body, wide = false) {
  stopCamera();
  if (scanUrl) {
    URL.revokeObjectURL(scanUrl);
    scanUrl = null;
  }
  requestId++;
  modal.classList.toggle("wide", wide);
  modal.innerHTML = `<div class="row dialogtitle"><h2>${esc(title)}</h2>${btn("close", "Close", "x", "icon circle")}</div><div id="body">${body}</div><div id="error" role="alert"></div>`;
  if (!modal.open) modal.showModal();
  modal.scrollTop = 0;
  paint();
}
function closeDialog() {
  modal.close();
}
modal.onclose = () => {
  stopCamera();
  requestId++;
  if (scanUrl) URL.revokeObjectURL(scanUrl);
  forecastChart?.destroy();
};
const field = (name, label, value = "", type = "text", extra = "required") =>
  `<label>${label}<input type="${type}" name="${name}" value="${esc(value)}" ${extra}></label>`;
const select = (k, label, pairs, chosen) =>
  `<label>${label}<select name="${k}" required>${opts(pairs, chosen)}</select></label>`;
const diets = [
  ["non_vegetarian", "All foods"],
  ["vegetarian", "Vegetarian"],
  ["eggetarian", "Vegetarian + eggs"],
  ["vegan", "Vegan"],
];
const submit = (label) => `<button class="primary full">${label}</button>`;
function errorMsg(e) {
  if (modal.open) $("#error").textContent = e.message;
  else notify(e.message);
}
async function save(path, data) {
  const res = await api(path, data);
  await sync();
  closeDialog();
  notify(res.message || "Saved");
}
function onSubmit(id, handler) {
  $(id).onsubmit = async (event) => {
    event.preventDefault();
    const form = event.target,
      fields = Object.fromEntries(new FormData(form));
    if (form.dataset.busy) return;
    form.dataset.busy = 1;
    const button = event.submitter,
      old = button?.textContent;
    if (button) {
      button.disabled = true;
      button.textContent = "Working…";
    }
    if ($("#error")) $("#error").textContent = "";
    try {
      await handler(fields);
    } catch (e) {
      errorMsg(e);
    } finally {
      delete form.dataset.busy;
      if (button) {
        button.disabled = false;
        button.textContent = old;
      }
    }
  };
}
function entryForm(food = "", time = "", row = null, photo = false) {
  const selected = state.foods.find((f) => f.food_name === food);
  dialog(
    row ? "Edit food entry" : photo ? "Confirm your meal" : "Log food",
    `<form id="mealForm">${row ? "" : scanButton()}
 <label>Search your library<input id="filter" placeholder="Type a food name…" autocomplete="off"></label>
 ${select("food", "Food", [["", "Choose a food"], ...state.foods.map((f) => [f.food_name, f.food_name])], food)}
 ${field("grams", "Portion in grams", row?.quantity ?? (photo ? "" : selected?.serving_g || 100), "number", 'min="0.1" max="5000" step="0.1" required placeholder="Enter the measured weight"')}
 <div class="two">${field("date", "Date", row?.date || day, "date", 'required max="' + state.date + '"')}${field("time", "Time", row?.time || time || new Date().toTimeString().slice(0, 5), "time")}</div>
 <div id="estimate"></div>${submit(row ? "Save changes" : "Add to diary")}
 ${btn("usda", "Find a missing food with USDA", "search", "link")}</form>`,
  );
  const input = $("#mealForm").elements;
  function preview() {
    const f = state.foods.find((item) => item.food_name === input.food.value),
      amount = Number(input.grams.value);
    $("#estimate").innerHTML =
      f && amount > 0
        ? `<div class="hint"><b>${grams((f.calories * amount) / 100)} kcal</b><small>${macros.map((k) => grams((f[k] * amount) / 100) + " g " + names[k].toLowerCase()).join(" · ")}</small></div>`
        : "<small>Choose a food and enter grams to calculate an estimate.</small>";
  }
  $("#filter").oninput = (e) => {
    const filtered = state.foods.filter((f) =>
      f.food_name.toLowerCase().includes(e.target.value.toLowerCase()),
    );
    input.food.innerHTML = opts(
      [
        ["", filtered.length ? "Choose a food" : "No matches"],
        ...filtered.map((f) => [f.food_name, f.food_name]),
      ],
      !photo && filtered.length === 1 ? filtered[0].food_name : "",
    );
    preview();
  };
  input.grams.oninput = preview;
  input.food.onchange = preview;
  preview();
  onSubmit("#mealForm", async (data) => {
    await save("log", { ...data, id: row?.entry_id });
    day = data.date;
    render();
  });
}
function foodForm(f = {}, options = {}) {
  dialog(
    f.food_id ? "Edit food" : options.review ? "Review product" : "New food",
    `<form id="foodForm">${options.review ? '<div class="hint">Check every amount against the original label. Values below are per 100 g.</div>' : "<small>Use label values per 100 g.</small>"}
 ${options.code || f.source === "barcode" ? "<small>Barcode · " + esc(options.code || f.external_id) + "</small>" : ""}
 ${options.label ? "<details><summary>Compare with label text</summary><pre>" + esc(options.label) + "</pre></details>" : ""}${field("food_name", "Food name", f.food_name, "text", 'required maxlength="60"')}
 <div class="two">${field("category", "Category", f.category || "Other")}${select("diet_type", "Diet type", options.review ? [["", "Select diet"], ...diets] : diets, f.diet_type)}
 ${Object.entries({
   ...names,
   sugar: "Sugar",
   sodium: "Sodium",
   serving_g: "Usual portion",
 })
   .map(([k, label]) =>
     field(
       k,
       label +
         " (" +
         (k === "sodium" ? "mg" : k === "calories" ? "kcal" : "g") +
         ")",
       f[k] ?? "",
       "number",
       'min="0" step="any" ' +
         (["calories", ...macros].includes(k) ? "required" : ""),
     ),
   )
   .join("")}</div>
 ${submit("Save food")}${f.food_id ? btn("removeFood", "Remove food", "trash-2", "danger", f.food_name) : ""}</form>`,
  );
  onSubmit("#foodForm", async (data) => {
    await save("food", {
      ...data,
      original: f.food_id ? f.food_name : "",
      barcode: options.code,
    });
    if (options.review) {
      view = "foods";
      render();
      $("#search").value = data.food_name.trim();
      listFoods();
      scrollTo(0, 0);
    }
  });
}
function usda(query = "") {
  dialog(
    "Search USDA",
    `<form id="find"><label>FoodData Central<input name="query" required minlength="2" maxlength="100" placeholder="e.g. quinoa, cooked" value="${esc(query)}"></label>
 ${
   state.usda
     ? select(
         "mode",
         "Source",
         [
           ["offline", "Offline · SR Legacy"],
           ["online", "Online · FoodData Central"],
         ],
         "offline",
       )
     : "<small>" +
       num(state.catalog_size) +
       " offline records · USDA SR Legacy</small>"
 }
 ${submit("Search")}</form><div id="matches"></div>${btn("newFood", "Add a food manually", "plus", "link")}`,
  );
  onSubmit("#find", async (data) => {
    const token = requestId;
    $("#matches").replaceChildren();
    const { items } = await api("usda", data);
    if (token !== requestId) return;
    if (!items.length) {
      $("#matches").textContent = "No usable results. Try another name.";
      return;
    }
    $("#matches").innerHTML = `<form id="import">${select(
      "index",
      "Review a result",
      items.map((r, i) => [i, r.description + " · " + r.brand]),
    )}<div id="facts"></div>${field("name", "Local name")}<div class="two">${field("category", "Category", "USDA")}${select("diet", "Diet type", [["", "Choose"], ...diets])}</div>${submit("Import to library")}</form>`;
    const fields = $("#import").elements;
    function review() {
      let r = items[fields.index.value];
      fields.namedItem("name").value = r.food_name;
      $("#facts").innerHTML =
        `<div class="hint"><b>${r.calories} kcal per 100 g</b><small>${[...macros, "fibre", "sugar", "sodium"].map((k) => k + " " + (r[k] == null ? "—" : r[k] + (k === "sodium" ? " mg" : " g"))).join(" · ")}</small><small>USDA · FDC ${esc(r.external_id)}</small></div>`;
    }
    fields.index.onchange = review;
    review();
    onSubmit("#import", async (values) => {
      await save("usda", { ...values, item: items[values.index] });
      entryForm(values.name);
    });
  });
}
function settings() {
  const p = state.profile;
  dialog(
    "Profile & settings",
    `<div class="settingsTools">${btn("diagnose", "System checks", "activity", "outline")}${btn("layout8", "Layout", "palette", "outline")}${btn("memory", "Memory", "brain", "outline")}${btn("device", "Devices & offline", "smartphone", "outline")}${btn("theme", "Theme", "moon", "outline")}</div><form id="profile">
 <div class="two">${field("display_name", "Name", p.display_name, "text", 'maxlength="30"')}${select("diet_type", "Dietary preference", diets, p.diet_type)}</div>
 <h3>Daily targets</h3><div class="two">${["calorie", ...macros].map((k) => field(k + "_goal", k === "calorie" ? "Energy (kcal)" : names[k] + " (g)", p[k + "_target"], "number")).join("")}</div>
 <details><summary>Estimate targets from my profile</summary><p>Optional adult estimates for general education.</p><div class="two">
 ${field("age", "Age", p.age, "number", 'min="18" max="100"')}${select(
   "sex",
   "Sex",
   [
     ["other", "Other / unspecified"],
     ["male", "Male"],
     ["female", "Female"],
   ],
   p.sex,
 )}
 ${field("height_cm", "Height (cm)", p.height_cm, "number", 'step="any"')}${field("weight_kg", "Weight (kg)", p.weight_kg, "number", 'step="any"')}</div>
 ${select(
   "activity_level",
   "Activity",
   Object.entries(state.activities).map(([k, v]) => [k, v[0]]),
   p.activity_level,
 )}
 ${select(
   "goal",
   "Goal",
   Object.entries(state.goals).map(([k, v]) => [k, v[0]]),
   p.goal,
 )}
 ${btn("preview", "Preview new targets", "calculator", "outline")}</details>
 ${submit("Save profile")}</form>
 <details><summary>Data & sample meals</summary>
 ${["log", "foods"].map((k) => `<p><a href="/api/export/${k}">Download ${k} CSV</a></p><label>Import ${k} CSV<input type="file" data-import="${k}" accept=".csv"></label>`).join("")}
 ${btn("samples", "Add demo meals", "calendar-plus", "outline", "demo")}${btn("samples", "Remove demo meals", "trash-2", "outline", "remove")}${btn("samples", "Restore starter foods", "refresh-cw", "outline", "restore")}</details>
 <details><summary>Assistant connection</summary><p>${state.notes} notes · ${state.ai ? "Key found · Test the connection below" : "No Gemini key. Local answers available."}</p>${btn("check", "Test Gemini", "wifi", "outline")}<p id="check"></p></details>
 ${state.demo ? "<p>Demo changes are temporary. Sign out to remove this sample account.</p>" : `<details><summary>Account recovery</summary><p>Keep a private one-time code in your password manager. Creating a code or changing your password invalidates the old code.</p><form id="code8">${field("current", "Current password", "", "password")}${submit("Create recovery code")}</form><div id="secret8"></div></details><details><summary>Change password</summary><form id="password">${field("current", "Current password", "", "password")}${field("password", "New password", "", "password")}${field("confirm", "Confirm password", "", "password")}${submit("Update password")}</form></details>`}
 ${btn("logout", "Sign out", "log-out", "danger full")}`,
  );
  onSubmit("#profile", (data) => save("settings", data));
  if ($("#code8"))
    onSubmit("#code8", async (data) => {
      const target = $("#secret8");
      const code = await api("settings", {
        action: "create_code",
        current: data.current,
      });
      if (!target.isConnected || !modal.open) return;
      $("#code8").reset();
      target.textContent = code.code;
      modal.addEventListener("close", () => target.replaceChildren(), {
        once: true,
      });
    });
  if ($("#password")) onSubmit("#password", (data) => save("settings", data));
}
function scan() {
  dialog(
    "Scan a meal",
    scanTabs("scan") +
      `<form id="scan"><label class="drop">${icon("scan-line")}<b>Choose a clear food photo</b><small>JPEG, PNG or WebP · up to 10 MB</small><input type="file" name="file" accept="image/jpeg,image/webp,image/png" required></label>
 <img id="previewImage" hidden alt="Your meal"><small>Two models analyse this photo on your server. First use downloads the models. Photos are not saved in your diary.</small>
 ${submit("Identify food")}</form><div id="choice"></div>${btn("add", "Choose a food manually", "search", "link")}`,
  );
  const input = $("#scan input");
  input.onchange = () => {
    requestId++;
    $("#choice").replaceChildren();
    if (scanUrl) URL.revokeObjectURL(scanUrl);
    const f = input.files[0];
    $("#previewImage").hidden = true;
    if (!f) return;
    if (f.size > 10485760) {
      input.value = "";
      return errorMsg(Error("Choose a file under 10 MB."));
    }
    scanUrl = URL.createObjectURL(f);
    $("#previewImage").src = scanUrl;
    $("#previewImage").hidden = false;
  };
  onSubmit("#scan", async () => {
    const token = requestId,
      body = new FormData($("#scan"));
    $("#choice").textContent = "Checking this photo…";
    input.disabled = true;
    try {
      const d = await api("photo", body);
      if (token !== requestId) return;
      $("#choice").innerHTML =
        `<p class="hint">${esc(d.message)}</p>${d.choices.map((n) => btn("match", n, "arrow-right", "outline full reverse", n)).join("")}`;
      paint();
      $("#choice").scrollIntoView({ block: "nearest" });
    } finally {
      input.disabled = false;
      if (token === requestId && !$("#choice p")) $("#choice").textContent = "";
    }
  });
}
function match(label) {
  const terms = label
    .toLowerCase()
    .replace("oatmeal", "oats")
    .replace("chapati", "roti")
    .replace("yogurt", "curd")
    .replace("eggs", "egg")
    .split(" ");
  const matches = state.foods.filter((f) =>
    terms.some((t) => t.length >= 3 && f.food_name.toLowerCase().includes(t)),
  );
  dialog(
    "Confirm the food",
    `<p>Possible match · <b>${esc(label)}</b></p><small>Choose the exact preparation. The image cannot tell us the weight.</small>${matches.map((f) => btn("photoChoice", f.food_name, "check", "outline full", f.food_name)).join("")}${btn("add", "Choose another food", "search", "outline full")}${btn("usda", "Search USDA", "globe", "link", label)}`,
  );
}
async function forecast(include = false) {
  dialog(
    "Intake forecast",
    "<p>Checking your history and comparing models…</p>",
    true,
  );
  const token = requestId,
    d = await api("forecast?demo=" + (include ? "yes" : "no"));
  if (token !== requestId) return;
  const sample = d.info.demo_days
    ? btn(
        "forecast",
        include ? "Exclude demo meals" : "Include demo meals",
        "database",
        "outline",
        include ? "" : "yes",
      )
    : "";
  $("#body").innerHTML =
    sample +
    (d.status !== "ok"
      ? `<p>${esc(d.message)}</p>`
      : `${include ? '<p class="hint">Illustrative results using demo meals.</p>' : ""}<h3>${esc(d.best_model)} · ${num(d.best_mae)} kcal average error</h3><small>${d.train_rows} training days · ${d.test_rows} later evaluation days · ${d.beats_baseline ? "Beat both baselines" : "Did not outperform the best baseline"}</small>
 <div class="chart"><canvas id="forecast"></canvas></div><p>Seven days after ${d.dates.at(-1)}. These are estimates of logged intake, not targets.</p>
 <div class="scroll"><table><tr><th>Model</th><th>MAE</th><th>RMSE</th><th>R²</th></tr>${d.comparison.map((r) => `<tr><td>${esc(r.model)}</td><td>${num(r.mae)}</td><td>${num(r.rmse)}</td><td>${r.r2 == null ? "—" : r.r2.toFixed(2)}</td></tr>`).join("")}</table></div>
 <details><summary>Why this forecast?</summary><p>The model uses recent logged days, trends, gaps and weekdays. Scores test one step at a time. Seven-day predictions feed back into each other, so errors can grow.</p>${d.feature_table
   .sort((a, b) => b.forest_importance - a.forest_importance)
   .slice(0, 4)
   .map(
     (f) =>
       `<p class="row">${esc(f.feature)} <b>${num(f.forest_importance * 100)}% RF importance</b></p>`,
   )
   .join("")}</details>`);
  if (d.status === "ok") {
    const hist = d.dates.slice(-21),
      dates = hist.concat(d.forecast_dates);
    function line(label, color, data) {
      return {
        type: "line",
        label,
        borderColor: color,
        data,
        borderWidth: 2,
        pointRadius: 2,
      };
    }
    plot(
      "forecast",
      dates.map((x) => dateText(x, { day: "numeric", month: "short" })),
      [
        line("Logged", "#2a947a", d.values.slice(-21)),
        line(
          "Test",
          "#9479d7",
          hist.map(
            (x) =>
              d.test_predictions[d.best_model][d.test_dates.indexOf(x)] ?? null,
          ),
        ),
        line(
          "Forecast",
          "#f66938",
          hist.map(() => null).concat(d.forecast_values),
        ),
      ],
    );
    forecastChart = charts.pop();
  }
  paint();
}
function modeKey() {
  return "nutritrack-chat-" + state.personal.ref;
}
function restoreMode() {
  try {
    cloud = !!state.ai && localStorage.getItem(modeKey()) === "gemini";
  } catch {
    cloud = false;
  }
}
function selectMode(useGemini) {
  cloud = !!state.ai && useGemini;
  try {
    localStorage.setItem(modeKey(), cloud ? "gemini" : "local");
  } catch {}
  chatMode();
}
function showChat() {
  const panel = $("#chat");
  panel.hidden = !panel.hidden;
  $("#bubble").hidden = !panel.hidden;
  if (panel.hidden) return;
  chatMode();
  conversation();
  $("#question textarea").focus();
}
function chatMode() {
  $("#sourceMode").textContent = cloud ? "Gemini selected" : "Local mode";
  $("#chatTools").innerHTML = `<div class="chatModes">
    <div class="providerTabs" role="group" aria-label="Answer with">
      <button type="button" data-action="provider" data-val="local" aria-pressed="${!cloud}">Local</button>
      <button type="button" data-action="provider" data-val="gemini" aria-pressed="${cloud}" ${state.ai ? "" : "disabled"}>${icon("sparkles")} Gemini</button>
    </div>
    <label><input type="checkbox" id="deep" ${semantic ? "checked" : ""}>Deep search</label>
  </div><small id="consent"></small>`;
  $("#consent").textContent = state.ai
    ? cloud
      ? "Google receives your question, recent Gemini chat and relevant food data."
      : "Choose Gemini to send relevant food data and questions to Google. Your choice is remembered in this browser."
    : "Local answers only. Add GEMINI_API_KEY to .env to enable Gemini.";
  if (semantic)
    $("#consent").textContent += " Deep search uses MiniLM for retrieval.";
  paint();
}
function chatMessage(m) {
  if (m.role === "user") return `<div class="user">${esc(m.content)}</div>`;
  const gemini = m.provider === "gemini";
  const badge = m.fallback
    ? "Local fallback"
    : gemini
      ? "Gemini"
      : m.provider === "local"
        ? "Local"
        : "Message failed";
  const sources = m.sources || [];
  const summary = m.cited
    ? "Cited sources"
    : m.provider === "gemini" && !m.facts
      ? "Related reading"
      : "Sources";
  const links = sources
    .map((s) => {
      const title = esc((s.label ? "[" + s.label + "] " : "") + s.title);
      const caption = s.url?.startsWith("https://")
        ? `<a href="${esc(s.url)}" target="_blank" rel="noopener noreferrer">${title}</a>`
        : title;
      return `<p>${caption}<small>${esc(s.organization)}</small></p>`;
    })
    .join("");
  const status = `<div class="providerLabel ${gemini ? "generated" : m.fallback ? "warning" : ""}">${icon(gemini ? "sparkles" : m.fallback ? "alert-circle" : "database")} ${badge}${gemini ? " · " + esc(m.model) : ""}</div>`;
  const warning = m.fallback
    ? `<div class="fallbackReason">${esc(m.fallback)}</div>`
    : "";
  const facts = m.facts
    ? `<div class="facts"><b>${esc(m.note || "Calculated values")}</b>\n${esc(m.facts)}</div>`
    : "";
  const references = links
    ? `<details><summary>${summary} (${sources.length})</summary>${links}</details>`
    : "";
  const foot = !gemini && m.note ? `<small>${esc(m.note)}</small>` : "";
  const deepStatus = m.retrieval?.includes("Deep search unavailable")
    ? "<small>Deep search unavailable. Gemini received keyword matches.</small>"
    : "";
  const prose = esc(m.content).replace(
    /\*\*([^*\n]+)\*\*/g,
    "<strong>$1</strong>",
  );
  return `<div class="assistant">${status}${warning}${prose}${facts}${references}${foot}${deepStatus}</div>`;
}
let pendingCloud = false;
function conversation() {
  const box = $("#messages");
  box.innerHTML = messages.length
    ? messages.map(chatMessage).join("")
    : `<h2>What’s on your mind?</h2><p>Ask about your diary, compare foods or plan a meal. Try “Log 2 rotis and dal”, “Repeat yesterday’s lunch”, “Plan dinner” or “Shopping list”.</p>${["How much protein have I had today?", "Compare paneer and dal", "What did I eat yesterday?", "Which foods are rich in iron?"].map((q) => btn("ask", q, "arrow-up-right", "outline reverse", q)).join("")}`;
  if (waiting)
    box.innerHTML += `<small>${pendingCloud ? "Asking Gemini…" : "Checking your diary and notes…"}</small>`;
  paint();
  box.scrollTop = box.scrollHeight;
}
async function ask(q) {
  if (!q.trim() || waiting) return;
  if (command(q)) {
    $("#question").reset();
    return;
  }
  const id = generation,
    useCloud = cloud;
  waiting = true;
  pendingCloud = useCloud;
  // Keep local turns out of requests to Google, even after switching modes.
  const history = messages
    .filter((m) => !useCloud || m.shared)
    .slice(-6)
    .map(({ role, content, facts }) => ({
      role,
      content: content + (facts ? "\n" + facts : ""),
    }));
  const userTurn = { role: "user", content: q, shared: false };
  messages.push(userTurn);
  $("#question").reset();
  conversation();
  try {
    const m = await api("ask", {
      question: q,
      history,
      cloud: useCloud,
      semantic,
    });
    if (id === generation) {
      userTurn.shared = m.provider === "gemini";
      messages.push({ role: "assistant", ...m, shared: userTurn.shared });
    }
  } catch (e) {
    if (id === generation)
      messages.push({ role: "assistant", content: e.message });
  } finally {
    if (id === generation) {
      waiting = false;
      conversation();
    }
  }
}
$("#question").onsubmit = (e) => {
  e.preventDefault();
  ask($("#question textarea").value);
};
$("#question textarea").onkeydown = (e) => {
  if (e.key === "Enter" && !e.shiftKey) {
    e.preventDefault();
    $("#question").requestSubmit();
  }
};
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape" && !modal.open && !$("#chat").hidden) showChat();
});
document.addEventListener("click", async (e) => {
  const b = e.target.closest("[data-action]");
  if (!b) return;
  const v = b.dataset.val;
  try {
    switch (b.dataset.action) {
      case "switch":
        login(!!v);
        break;
      case "demo":
        await access("demo");
        break;
      case "logout":
        await api("logout", {});
        login();
        break;
      case "go":
        view = v;
        document.body.classList.remove("menu-open");
        render();
        scrollTo(0, 0);
        break;
      case "prev":
      case "next":
        day = addDays(day, b.dataset.action === "prev" ? -1 : 1);
        render();
        break;
      case "close":
        closeDialog();
        break;
      case "settings":
        settings();
        break;
      case "newFood":
        foodForm();
        break;
      case "editFood":
        foodForm(state.foods.find((f) => f.food_id == v));
        break;
      case "removeFood":
        if (confirm("Remove this food? Existing diary entries will remain."))
          await save("food", { delete: true, original: v });
        break;
      case "add":
        entryForm("", v);
        break;
      case "choose":
        entryForm(v);
        break;
      case "edit": {
        let r = state.entries.find((x) => x.entry_id == v);
        entryForm(r.food_name, "", r);
        break;
      }
      case "delete":
        if (confirm("Delete this diary entry?"))
          await save("log", { id: Number(v), delete: true });
        break;
      case "macro": {
        let rows = state.entries.filter((x) => x.date === day);
        dialog(
          "Nutrient details",
          Object.entries(names)
            .map(
              ([k, n]) =>
                `<p class="row">${n}<b>${rows.some((r) => r[k] != null) ? grams(total(rows, k)) + (k === "calories" ? " kcal" : " g") : "—"}</b></p>`,
            )
            .join("") +
            "<small>Fibre includes foods with known values only.</small>",
        );
        break;
      }
      case "usda":
        usda(v);
        break;
      case "scan":
        scan();
        break;
      case "match":
        match(v);
        break;
      case "photoChoice":
        entryForm(v, "", null, true);
        break;
      case "forecast":
        await forecast(v === "yes");
        break;
      case "samples":
        if (confirm("Apply this change to your food database or diary?"))
          await save("settings", { action: v });
        break;
      case "provider":
        selectMode(v === "gemini");
        $("#question textarea").focus();
        break;
      case "enableChat":
        closeDialog();
        selectMode(true);
        if ($("#chat").hidden) showChat();
        break;
      case "check": {
        const box = $("#check");
        box.textContent = "Checking…";
        b.disabled = true;
        try {
          const r = await api("check", {});
          state.ai = true;
          box.innerHTML =
            esc(r.message) +
            "<small>Gemini sends questions, recent Gemini chat and relevant food data to Google.</small>" +
            btn("enableChat", "Use Gemini in chat", "sparkles", "outline");
          paint();
        } catch (error) {
          box.textContent = error.message;
        } finally {
          b.disabled = false;
        }
        break;
      }
      case "preview": {
        const f = $("#profile"),
          r = await api("settings", {
            ...Object.fromEntries(new FormData(f)),
            preview: true,
          });
        if (
          confirm(
            `Estimated daily targets: ${r.calorie_target} kcal, ${r.protein_target} g protein, ${r.carbs_target} g carbs, ${r.fat_target} g fat. Apply to the form?`,
          )
        )
          ["calorie", ...macros].forEach(
            (k) => (f.elements[k + "_goal"].value = r[k + "_target"]),
          );
        break;
      }
      case "chat":
        showChat();
        break;
      case "ask":
        ask(v);
        break;
      case "clear":
        generation++;
        messages = [];
        waiting = false;
        conversation();
        break;
    }
  } catch (error) {
    errorMsg(error);
  }
});
document.addEventListener("change", async (e) => {
  const t = e.target;
  if (t.id === "day" && t.value && t.value <= state.date) {
    day = t.value;
    render();
  }
  if (t.id === "period") {
    period = Number(t.value);
    render();
  }
  if (t.id === "trend") {
    trend = t.value;
    render();
  }
  if (t.id === "focus") ideas(t.value);
  if (t.id === "category") listFoods();
  if (t.id === "deep") {
    semantic = $("#deep").checked;

    chatMode();
  }
  if (
    t.dataset.import &&
    t.files[0] &&
    confirm("Import this CSV? Existing entries will be kept.")
  ) {
    const form = new FormData();
    form.set("file", t.files[0]);
    try {
      await save("import/" + t.dataset.import, form);
    } catch (error) {
      errorMsg(error);
    }
  }
});
document.addEventListener("input", (e) => {
  if (e.target.id === "search") listFoods();
});
window.addEventListener("DOMContentLoaded", () =>
  sync().catch((e) => {
    if (e.message !== "Please sign in.") offlineStart(e);
  }),
);
