"use strict";
function quickBar() {
  return `<form id="quick" class="quick"><span>${icon("sparkles")}</span><input aria-label="Describe a meal or ask Nutri" placeholder="Log a meal or ask Nutri…  Try “2 rotis, dal and chai”" maxlength="800" required>
 ${btn("speak", "Speak a meal", "mic", "icon")}${btn("plate", "Scan a plate", "camera", "icon")}${btn("memory", "Assistant memory", "brain", "icon")}<button class="primary icon" aria-label="Send to Nutri">${icon("arrow-up")}</button></form>`;
}
function command(raw, fromBar = false) {
  const q = raw.trim();
  const run = (fn) => {
    if (!$("#chat").hidden) showChat();
    fn();
    return true;
  };
  if (
    /^(change|update|edit|correct|replace) .*?(lunch|dinner|snack|breakfast|nashta|raat)/i.test(
      q,
    )
  )
    return run(() => reviseMeal(q));
  if (/^(plan (my |the )?(week|meals|day)|build a menu|budget plan)/i.test(q))
    return run(planner8);
  if (/^(scan|read|compare) (a |the )?menu/i.test(q)) return run(dining8);
  if (/^\/?(my )?(memory|preferences|remember|forget)\b/i.test(q))
    return run(() => memoryForm(q));
  if (
    /^explain (my |these |the )?(insights|dashboard|charts?|trends|analytics)/i.test(
      q,
    )
  )
    return run(explainLab);
  if (/shopping list|grocery list/i.test(q))
    return run(() => {
      planStart = planStart || state.date;
      shopping();
    });
  if (/^(create|build|save|make) (a )?recipe\b/i.test(q))
    return run(() => editRecipe());
  if (/^(plan|schedule) /i.test(q))
    return run(() => {
      const meal =
        slots.find((s) => q.toLowerCase().includes(s.toLowerCase())) ||
        "Dinner";
      const recipe = state.studio.recipes.find((r) =>
        q.toLowerCase().includes(r.name.toLowerCase()),
      );
      useDish(
        recipe?.id,
        true,
        /tomorrow/i.test(q) ? addDays(state.date, 1) : day,
        meal,
      );
    });
  if (/^(generate|build|find|suggest) (a |some )?meal/i.test(q))
    return run(mealIdeas);
  if (
    /^(show|open|explain) (my )?(insights|dashboard|charts|trends|analytics)/i.test(
      q,
    )
  )
    return run(() => {
      view = "lab";
      render();
    });
  if (/^compare .+ (with|vs|versus|and) /i.test(q) && fromBar)
    return run(() => compareForm(q));
  const question =
    /\?|^(what|how|why|can|could|is|when|which|should|do (i|we|you|they) |tell|suggest|compare|show|did |calories|protein|explain|who|where|क्या|कितना|kitn)/i.test(
      q,
    );
  if (
    !question &&
    (/^(log |add |repeat |copy |same |i (had|ate|drank)|maine |aaj |do |ek |teen |दो |एक |मैंने|आज|कल)/i.test(
      q,
    ) ||
      (fromBar && /\d|egg|roti|chai|dal|chawal|दाल|रोटी|खाया|खाई/i.test(q)))
  )
    return run(() => parseMeal(q));
  return false;
}
document.addEventListener("submit", (e) => {
  if (e.target.id !== "quick") return;
  e.preventDefault();
  const q = e.target.querySelector("input").value.trim();
  if (!q) return;
  if (!command(q, true)) {
    if ($("#chat").hidden) showChat();
    ask(q);
  }
});
function voice() {
  const Recognition =
    window.SpeechRecognition || window.webkitSpeechRecognition;
  dialog(
    "Voice entry",
    `<p>Speak naturally, then check the transcript before continuing.</p>
 ${select(
   "language",
   "Recognition language",
   [
     ["en-IN", "English / Hinglish"],
     ["hi-IN", "हिन्दी"],
   ],
   "en-IN",
 )}
 <small>Speech recognition may send audio to your browser’s provider. Only start if you agree.</small>
 ${Recognition ? btn("listen", "Start listening", "mic", "outline full") : "<p>Speech is unavailable here. Use keyboard dictation or type below.</p>"}
 <form id="spoken">${field("words", "Transcript", "", "text", 'required maxlength="800"')}${submit("Review meal")}</form>`,
  );
  const form = $("#spoken");
  if (Recognition) {
    let active;
    const b = $('[data-action="listen"]');
    b.onclick = () => {
      if (active) {
        active.stop();
        return;
      }
      const r = new Recognition();
      active = r;
      r.lang = $("[name=language]").value;
      r.onresult = (e) => {
        form.elements.words.value = e.results[0][0].transcript;
      };
      r.onerror = () => {
        if (form.isConnected)
          errorMsg(
            Error(
              "Speech unavailable. Check microphone permission or type below.",
            ),
          );
      };
      r.onend = () => {
        active = null;
        b.textContent = "Start listening";
      };
      r.start();
      b.textContent = "Stop listening";
    };
    modal.addEventListener("close", () => active?.abort(), { once: true });
  }
  onSubmit("#spoken", (data) => parseMeal(data.words));
}
async function parseMeal(text) {
  const id = generation;
  try {
    const result = await api("parse", {
      text,
      date: day,
      time: new Date().toTimeString().slice(0, 5),
    });
    if (id === generation) reviewMeal(result, text);
  } catch (err) {
    if (id === generation) errorMsg(err);
  }
}
function reviewMeal(data, text = "") {
  const token = Array.from(crypto.getRandomValues(new Uint32Array(4))).join(
    "-",
  );
  dialog(
    "Review meal",
    `${text ? `<p class="hint">${esc(text)}</p>` : ""}<small>Check every match. Missing foods can be added below. Household portions are estimates.</small>
 <form id="bundle"><div class="two">${field("date", "Date", data.date, "date", 'required max="' + state.date + '"')}${field("time", "Time", data.time, "time")}</div>
 <div id="bundleItems"></div>${btn("another", "Add item", "plus", "link")}
 <details><summary>Correct with words</summary><input id="correction" placeholder="Actually, only 2 eggs">${btn("replace", "Apply correction", "check", "outline full")}</details>
 <div id="bundleTotal"></div>
 ${data.items.some((x) => x.prediction) ? '<label class="tick"><input type="checkbox" name="feedback"> Remember reviewed photo labels locally, without images</label>' : ""}
 ${submit("Confirm and log")}</form>`,
    true,
  );
  const f = $("#bundle"),
    box = $("#bundleItems");
  function values() {
    return [...box.children].map((row) => {
      const item = row.original,
        name = row.querySelector("select").value;
      return {
        name,
        grams: row.querySelector("input[type=number]").value,
        unit: item.unit,
        count: item.count,
        remember:
          name === item.name &&
          !!row.querySelector("input[type=checkbox]")?.checked,
        prediction: item.prediction,
        engine: item.engine,
        feedback: !!f.elements.feedback?.checked,
      };
    });
  }
  function preview() {
    const items = values()
      .map((item) => ({
        ...state.foods.find((food) => food.food_name === item.name),
        grams: Number(item.grams),
      }))
      .filter((item) => item.food_name);
    $("#bundleTotal").innerHTML = tally(items);
  }
  function add(item = {}) {
    const row = document.createElement("section");
    row.original = item;
    row.className = "reviewRow";
    const exists = state.foods.some((food) => food.food_name === item.name);
    row.innerHTML = `<div class="quickRow">${select("food", "Food", [["", "Choose a food"], ...state.foods.map((food) => [food.food_name, food.food_name])], item.name)}${field("amount", "Grams", item.grams || "", "number", 'required min="0.1" max="5000" step=".1"')}${btn("drop", "Remove item", "x", "icon")}</div>
 <small>${esc(!exists && item.name ? "Missing · " + item.name : item.hint || "")} ${item.count ? esc(" · " + item.count + " " + item.unit) : ""}</small>
 ${item.unit && !["g", "kg"].includes(item.unit) ? '<label class="tick"><input type="checkbox"> Remember this portion per ' + esc(item.unit) + "</label>" : ""}`;
    row.querySelector("button").onclick = () => {
      row.remove();
      preview();
    };
    row.querySelector("select").onchange = () => {
      row.querySelector("input").value = "";
      row.querySelector("small").textContent = "Check the new weight";
      row.querySelector(".tick")?.remove();
      preview();
    };
    box.append(row);
    paint();
    preview();
  }
  data.items.forEach(add);
  box.oninput = preview;
  $('[data-action="another"]').onclick = () => add();
  $('[data-action="replace"]').onclick = async () => {
    try {
      const d = await api("parse", {
        text: $("#correction").value,
        date: f.elements.date.value,
        time: f.elements.time.value,
      });
      for (const item of d.items) {
        const row = [...box.children].find(
          (r) => r.querySelector("select").value === item.name,
        );
        if (row) row.remove();
        add(item);
      }
      $("#correction").value = "";
      $("#error").textContent = "";
    } catch (e) {
      errorMsg(e);
    }
  };
  $("#correction").onkeydown = (e) => {
    if (e.key === "Enter") {
      e.preventDefault();
      $('[data-action="replace"]').click();
    }
  };
  onSubmit("#bundle", async (fields) => {
    if ($("#correction").value.trim())
      throw Error("Apply or clear the correction first.");
    const payload = {
      date: fields.date,
      time: fields.time,
      ref: state.personal.ref,
      token,
      items: values(),
    };
    const res = await api("commit", payload);
    day = fields.date;
    view = "diary";
    await sync();
    closeDialog();
    notify(res.message);
    scrollTo(0, 0);
  });
}
function memoryForm(q = "") {
  const settings = { ...state.personal.settings };
  const m = q.match(
    /^remember (?:that )?(?:i )?(like|prefer|avoid|dislike|am allergic to|usually eat|budget) (.+)/i,
  );
  if (m) {
    const key = /allergic/i.test(m[1])
      ? "allergies"
      : /avoid|dislike/i.test(m[1])
        ? "avoid"
        : /budget/i.test(m[1])
          ? "budget"
          : /usually/i.test(m[1])
            ? "routine"
            : "likes";
    settings[key] = key === "budget" ? m[2].replace(/[^\d.]/g, "") : m[2];
  }
  dialog(
    "Assistant memory",
    `<small>Saved per account. Edit or clear whenever you like. Separate foods with commas. Gemini chat may receive relevant preferences when selected.</small><form id="memory">
 <div class="two">${field("likes", "Favourite foods", settings.likes, "text", 'maxlength="240"')}${field("avoid", "Avoid", settings.avoid, "text", 'maxlength="240"')}</div>
 ${field("allergies", "Allergen keywords", settings.allergies, "text", 'maxlength="240"')}
 <small>Only matching names are excluded from suggestions. This cannot check hidden ingredients, recipes or cross-contact.</small>
 ${field("routine", "Usual meal times", settings.routine, "text", 'maxlength="240" placeholder="Lunch at 1, dinner at 8"')}
 <div class="two">${field("budget", "Meal budget (₹)", settings.budget, "number", 'min="1" max="10000" step=".01"')}${field("target", "Goal weight (kg)", settings.target, "number", 'min="1" max="700" step=".1"')}</div>
 <details><summary>Saved portions · ${Object.keys(state.personal.portions).length}</summary>${Object.entries(
   state.personal.portions,
 )
   .map(([k, v]) => `<p>${esc(k.replace("|", " · "))} · ${v} g</p>`)
   .join(
     "",
   )}<label class="tick"><input type="checkbox" name="resetPortions"> Forget portions</label></details>
 ${submit("Save preferences")}</form>${btn("forget", "Clear all memory and photo feedback", "trash-2", "danger full")}`,
  );
  onSubmit("#memory", (d) => save("memory", { ...settings, ...d }));
  $('[data-action="forget"]').onclick = async () => {
    if (
      confirm(
        "Clear preferences, custom prices, mineral values, portions and photo feedback?",
      )
    ) {
      try {
        await save("memory", { clear: true });
      } catch (e) {
        errorMsg(e);
      }
    }
  };
}
document.addEventListener("click", (e) => {
  const action = e.target.closest("[data-action]")?.dataset.action;
  if (action === "speak") voice();
  if (action === "memory") memoryForm();
});
