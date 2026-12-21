"use strict";

const sampleMeals = [
  { id: "salmon", name: "Salmon bowl", protein: 38, carbs: 45, fat: 24 },
  { id: "berries", name: "Berry oats", protein: 16, carbs: 54, fat: 12 },
  { id: "chicken", name: "Chicken bowl", protein: 42, carbs: 48, fat: 18 },
];

const tourSteps = [
  {
    symbol: "scan-line",
    label: "Food scanner",
    hint: "Start with a photo",
    heading: "Snap a photo.",
    accent: "Check the portion.",
    copy: "Pick a photo or type what you ate. Review the matches and adjust the weights before anything goes into your diary.",
  },
  {
    symbol: "calendar-days",
    label: "Meal planner",
    hint: "Plan around your budget",
    heading: "Pick your meals.",
    accent: "Set your budget.",
    copy: "Choose a rupee limit and a priority for the next day, three days or week. Review the suggested meals, swap dishes and build a shopping list.",
  },
  {
    symbol: "sparkles",
    label: "AI companion",
    hint: "Ask about your diary",
    heading: "Ask Nutri.",
    accent: "Get the numbers.",
    copy: "Ask about a meal or compare foods. NutriTrack calculates totals from your diary. Local search works without a key, and you can choose Gemini for explanations.",
  },
  {
    symbol: "chart-no-axes-combined",
    label: "Progress insights",
    hint: "Spot weekly patterns",
    heading: "See your week.",
    accent: "Find your rhythm.",
    copy: "Compare recorded days, revisit individual meals and see how often you met your targets. Days without entries stay out of your averages.",
  },
];

const welcomeQuestions = [
  [
    "Can I try NutriTrack without an account?",
    "Yes. Choose Explore demo to open a working diary with fictional meals, plans and charts. Signing out deletes that demo account. Create a personal account to keep your own records.",
  ],
  [
    "Where is my diary stored?",
    "NutriTrack saves your diary in a local database on the computer running Studio. It doesn’t automatically sync between computers. You can export records or configure encrypted backups.",
  ],
  [
    "Do I need a Gemini API key?",
    "No. You can log food, plan meals, explore insights and ask the local assistant without one. Choosing Gemini sends your request and relevant context to Google. Sending a photo to Gemini is a separate choice.",
  ],
  [
    "How accurate are photo estimates?",
    "A photo suggests food names. It can miss ingredients and can’t measure portions or cooking oil. Check the food and enter its weight before you save. Local recognition needs the full installation and a first-time model download.",
  ],
  [
    "Can I use my diary offline?",
    "Yes. In a personal account, open Settings → Devices & offline and enable an encrypted copy with a separate passphrase. You can add meals while offline and sync them when you reconnect to the same installation.",
  ],
];

function mealEstimate(meal, scale = 1) {
  const { protein, carbs, fat } = meal;
  return Math.round((4 * (protein + carbs) + 9 * fat) * scale);
}

function welcomeBrand() {
  return `<a class="nt-brand" href="#welcome" aria-label="NutriTrack home"><span>${icon("leaf")}</span>NutriTrack</a>`;
}

function showWelcome() {
  const page = $("#account");
  const links = `<a href="#features">Features</a><a href="#tour">How it works</a><a href="#faq">FAQ</a>`;
  page.innerHTML = `<div class="welcome" id="welcome">
    <div class="nt-sky">
      <div class="nt-width nt-nav">
        ${welcomeBrand()}
        <div role="navigation" aria-label="Main" class="nt-links" id="ntLinks">${links}</div>
        <div class="nt-actions">
          <button type="button" data-entry="login">Sign in</button>
          <button class="nt-ink" data-entry="register">Get started ${icon("arrow-up-right")}</button>
          <button id="ntMenu" aria-label="Menu" aria-controls="ntLinks" aria-expanded="false">${icon("menu")}</button>
        </div>
      </div>
      <div class="nt-width nt-hero">
        <section class="nt-pitch">
          <div class="nt-tag">${icon("sparkles")} AI-powered nutrition</div>
          <h1>Eat smarter.<br><em>Feel <span>better.<svg viewBox="0 0 300 24" aria-hidden="true" preserveAspectRatio="none"><path d="M4 20Q132 -10 296 12Q186 5 12 24Z"/></svg></span></em></h1>
          <p>Track meals with a photo, plan around your budget, and turn your daily food diary into insights you can use.</p>
          <div class="nt-ctas">
            <button class="nt-ink" data-entry="register">Create an account ${icon("arrow-right")}</button>
            <button id="ntDemo" class="nt-ghost">${icon("play")} <span>Explore demo</span></button>
          </div>
          <div class="nt-local">${icon("shield-check")} Your diary stays on your computer.</div>
        </section>
        <section class="nt-sample" aria-label="Sample meals" aria-roledescription="carousel">
          <div class="nt-orbit" aria-hidden="true"></div>
          <div class="nt-display" aria-live="polite" aria-atomic="true"></div>
          <div class="nt-controls">
            <button aria-label="Previous sample meal" data-step="-1">${icon("arrow-left")}</button>
            <div aria-hidden="true">${sampleMeals.map(() => "<i></i>").join("")}</div>
            <button aria-label="Next sample meal" data-step="1">${icon("arrow-right")}</button>
          </div>
        </section>
      </div>
    </div>
    <section id="features" aria-label="Features">
      <div class="nt-width nt-features">
      ${tourSteps.map((t, i) => `<button data-tour="${i}" aria-controls="ntPreview"><span>${icon(t.symbol)}</span><span>${t.label}<small>${t.hint}</small></span></button>`).join("")}
      </div>
    </section>
    <section id="tour" class="nt-width nt-tour" aria-label="How it works">
      <div>
        <div class="nt-eyebrow">How it works</div>
        <div id="ntTourText"></div>
        <div class="nt-switch">
          ${tourSteps.map((t, i) => `<button aria-label="Show ${t.label}" data-tour="${i}" aria-controls="ntPreview">${icon(t.symbol)}</button>`).join("")}
        </div>
      </div>
      <div id="ntPreview"></div>
    </section>
    <section id="faq">
      <div class="nt-width nt-faq">
        <div><div class="nt-eyebrow">FAQ</div><h2>Good to <em>know.</em></h2></div>
        <div>${welcomeQuestions.map(([q, a]) => `<details><summary>${q} ${icon("plus")}</summary><p>${a}</p></details>`).join("")}</div>
      </div>
    </section>
    <footer class="nt-width nt-footer"><div>${welcomeBrand()}<small>Nutrition estimates are for general information.</small></div>
      <div class="nt-actions"><button data-entry="login">Sign in</button><button data-entry="register" class="nt-ink">Get started ${icon("arrow-up-right")}</button></div>
    </footer>
    <dialog id="entry" aria-labelledby="entryTitle"></dialog>
  </div>`;
  let index = 0;
  const menu = $("#ntMenu"),
    welcome = $("#welcome");
  function showMenu(open) {
    menu.setAttribute("aria-expanded", String(open));
    $("#ntLinks").classList.toggle("open", open);
    if (open) $("#ntLinks a").focus({ preventScroll: true });
  }
  welcome.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && menu.getAttribute("aria-expanded") === "true") {
      showMenu(false);
      menu.focus();
    }
  });
  welcome.addEventListener("click", (e) => {
    const target = e.target.closest("button,a");
    if (target === menu) {
      showMenu(menu.getAttribute("aria-expanded") !== "true");
      return;
    }
    showMenu(false);
    if (!target || target.disabled) return;
    const { step, tour, entry } = target.dataset;
    if (step) {
      index = (index + Number(step) + sampleMeals.length) % sampleMeals.length;
      showSample(index);
      if ($("#ntPortions")) showTour(0, index);
    } else if (tour !== undefined) {
      showTour(Number(tour), index);
      if (target.closest("#features")) scrollWelcome($("#tour"));
    } else if (entry) {
      openEntry(entry);
    } else if (target.id === "ntDemo") {
      signIn("demo");
    } else if (target.hash) {
      e.preventDefault();
      scrollWelcome($(target.hash));
    }
  });
  const sample = $(".nt-sample");
  let start;
  sample.addEventListener("pointerdown", (e) => {
    if (e.isPrimary && !e.target.closest("button")) start = e.clientX;
  });
  sample.addEventListener("pointercancel", () => {
    start = undefined;
  });
  sample.addEventListener("pointerup", (e) => {
    const distance = e.clientX - start;
    start = undefined;
    if (Math.abs(distance) > 48) {
      sample
        .querySelector(distance < 0 ? '[data-step="1"]' : '[data-step="-1"]')
        .click();
    }
  });
  showSample(index);
  showTour(0, index);
  scrollTo(0, 0);
}

function scrollWelcome(section) {
  section.scrollIntoView({
    behavior: matchMedia("(prefers-reduced-motion: reduce)").matches
      ? "instant"
      : "smooth",
  });
}

function showSample(index) {
  const meal = sampleMeals[index];
  const kcal = mealEstimate(meal);
  $(".nt-display").innerHTML =
    `<div class="nt-plate"><div class="nt-food nt-${meal.id}"></div></div>
    <div class="nt-scan">${icon("scan-line")} <span>Meal detected</span>${icon("circle-check")}</div>
    <svg class="nt-leader" viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true"><path d="M 0 100 L 100 0"/></svg>
    <div class="nt-pin" aria-hidden="true"></div>
    <div class="nt-facts">
      <div class="nt-cardhead"><strong>${meal.name}</strong><span>Sample</span></div>
      <div class="nt-energy">${icon("flame")} ${kcal} <span>kcal</span></div>
      <div class="nt-meter" aria-hidden="true"><i style="flex:${meal.protein * 4}"></i><i style="flex:${meal.carbs * 4}"></i><i style="flex:${meal.fat * 9}"></i></div>
      <div class="nt-values">${["Protein", "Carbs", "Fat"].map((k) => `<div>${k}<b>${meal[k.toLowerCase()]}g</b></div>`).join("")}</div>
    </div>`;
  document
    .querySelectorAll(".nt-controls>div i")
    .forEach((dot, i) => dot.classList.toggle("current", index === i));
  paint();
}

function showTour(index, sample) {
  const item = tourSteps[index],
    meal = sampleMeals[sample];
  $("#ntTourText").innerHTML =
    `<h2>${item.heading}<br><em>${item.accent}</em></h2><p>${item.copy}</p>`;
  document
    .querySelectorAll("[data-tour]")
    .forEach((b) =>
      b.setAttribute("aria-pressed", String(Number(b.dataset.tour) === index)),
    );
  const preview = $("#ntPreview");
  const days = [1660, 1900, 1780, 1520, 2100, 1840, 1800];
  const week = ["Mo", "Tu", "We", "Th", "Fr", "Sa", "Su"];
  const panels = [
    `<div class="nt-matched"><div class="nt-food nt-${meal.id}"></div><div><b>${meal.name}</b><output id="ntKcal">${mealEstimate(meal)} kcal</output></div></div>
      <div class="nt-portion-name">Try a different portion</div>
      <div id="ntPortions">${[0.5, 1, 1.5, 2].map((scale) => `<button data-size="${scale}" aria-pressed="${scale === 1}">${scale}×</button>`).join("")}</div>`,
    `<div class="nt-plan">${[
      ["Breakfast", "Berry oats", 65, "berries"],
      ["Lunch", "Chicken bowl", 140, "chicken"],
      ["Dinner", "Paneer tikka", 115, "paneer"],
    ]
      .map(
        ([time, food, cost, id]) =>
          `<div><div class="nt-food nt-${id}"></div><div><small>${time}</small>${food}</div><b>₹${cost}</b></div>`,
      )
      .join("")}</div><strong class="nt-budget">₹320 of ₹350 planned</strong>`,
    `<div class="nt-chat"><span>How much protein is in my lunch?</span><div>${icon("sparkles")}<p>Your ${meal.name.toLowerCase()} has an estimated <b>${meal.protein} g of protein</b> per serving.</p></div><small>Based on one sample serving</small></div>`,
    `<div class="nt-chartTotal">${num(days.reduce((sum, day) => sum + day, 0) / days.length)} <small>kcal per logged day</small></div>
     <div class="nt-chart">${days.map((v, i) => `<div><small>${num(v)}</small><i style="height:${v / 29}%"></i>${week[i]}</div>`).join("")}</div>`,
  ];
  preview.innerHTML = `<div class="nt-preview-card"><div class="nt-caption">${icon(item.symbol)} ${item.label}<span>Example</span></div>${panels[index]}</div>`;
  if (index === 0) {
    $("#ntPortions").onclick = (e) => {
      const option = e.target.closest("[data-size]");
      if (!option) return;
      $("#ntPortions")
        .querySelectorAll("button")
        .forEach((b) => b.setAttribute("aria-pressed", String(b === option)));
      $("#ntKcal").textContent =
        mealEstimate(meal, Number(option.dataset.size)) + " kcal";
    };
  }
  paint();
}

function openEntry(mode, message = "") {
  const entry = $("#entry"),
    register = mode === "register",
    recover = mode === "recover";
  const username = entry.querySelector('[name="username"]')?.value || "";
  const title = register
    ? "Create your account"
    : recover
      ? "Reset your password"
      : "Welcome back";
  const help = register
    ? "Start a private diary on this computer."
    : recover
      ? "Use the one-time code you saved in Settings."
      : "Sign in to your NutriTrack diary.";
  const word = register || recover ? "new-password" : "current-password";
  const password = (
    name,
    label,
  ) => `<div class="nt-field"><label for="nt-${name}">${label}</label><div>
    <input id="nt-${name}" name="${name}" type="password" autocomplete="${word}" required ${register || recover ? 'minlength="8"' : ""}>
    <button type="button" aria-label="Show ${label.toLowerCase()}" data-reveal="${name}">${icon("eye")}</button>
    </div></div>`;
  entry.innerHTML = `<div class="nt-entryTop">${welcomeBrand()}<button type="button" aria-label="Close" id="ntDismiss">${icon("x")}</button></div>
    <h2 id="entryTitle">${title}</h2><p>${help}</p>
    ${message ? `<p role="status" class="nt-success">${esc(message)}</p>` : ""}
    <form id="access" method="post">
      ${register ? '<label>First name <span>(optional)</span><input name="display_name" maxlength="30" autocomplete="given-name"></label>' : ""}
      <label>Username<input name="username" value="${esc(username)}" required maxlength="30" autocomplete="username" autocapitalize="none" spellcheck="false" ${register ? 'minlength="3" pattern="[a-zA-Z0-9_]+" title="Use 3–30 letters, numbers or underscores."' : ""}></label>
      ${recover ? '<label>One-time recovery code<input name="code" type="password" required autocomplete="one-time-code"></label>' : ""}
      ${password("password", recover ? "New password" : "Password")}
      ${register || recover ? `<small>Use at least 8 characters with a letter and a number.</small>${password("confirm", "Confirm password")}` : '<button type="button" data-entry="recover" class="nt-text">Use a recovery code</button>'}
      <div role="alert" id="ntError"></div>
      <button class="nt-ink" type="submit">${register ? "Create account" : recover ? "Reset password" : "Sign in"} ${icon("arrow-right")}</button>
    </form>
    <div class="nt-other">${recover ? "" : register ? "Already registered?" : "New here?"} <button data-entry="${register || recover ? "login" : "register"}" class="nt-text">${register ? "Sign in" : recover ? "Back to sign in" : "Create an account"}</button></div>`;
  $("#ntDismiss").onclick = () => entry.close();
  entry.querySelector(".nt-brand").onclick = () => entry.close();
  entry.onclose = () => entry.replaceChildren();
  entry.oncancel = (e) => {
    if (entry.getAttribute("aria-busy") === "true") e.preventDefault();
  };
  const form = $("#access");
  form.onsubmit = (e) => {
    e.preventDefault();
    signIn(mode, Object.fromEntries(new FormData(form)));
  };
  form.querySelectorAll("[data-reveal]").forEach((b) => {
    b.onclick = () => {
      const input = form.elements[b.dataset.reveal];
      const show = input.type === "password";
      input.type = show ? "text" : "password";
      b.setAttribute(
        "aria-label",
        (show ? "Hide " : "Show ") + input.labels[0].textContent.toLowerCase(),
      );
      b.innerHTML = icon(show ? "eye-off" : "eye");
      paint();
    };
  });
  paint();
  if (!entry.open) entry.showModal();
  entry.scrollTop = 0;
  form.querySelector("input").focus({ preventScroll: true });
}

async function signIn(mode, fields = {}) {
  const demo = mode === "demo",
    entry = $("#entry"),
    page = $("#welcome"),
    error = $("#ntError");
  if (page.dataset.busy) return;
  if (error) error.textContent = "";
  if (fields.confirm !== undefined && fields.confirm !== fields.password) {
    error.textContent = "The passwords don’t match.";
    $("#nt-confirm").focus();
    return;
  }
  page.dataset.busy = "yes";
  const scope = demo ? page : entry;
  const action = demo ? $("#ntDemo span") : $('#access [type="submit"]');
  const original = action.innerHTML;
  const controls = scope.querySelectorAll("button,input");
  scope.setAttribute("aria-busy", "true");
  controls.forEach((el) => (el.disabled = true));
  action.textContent = demo
    ? "Preparing demo…"
    : mode === "register"
      ? "Creating account…"
      : mode === "recover"
        ? "Resetting…"
        : "Signing in…";
  try {
    const reply = await api("access", { mode, ...fields });
    if (mode === "recover") {
      openEntry("login", reply.message);
      return;
    }
    await sync();
    if (mode === "register" && state?.personal) intro8();
  } catch (e) {
    const reason =
      e instanceof TypeError
        ? "Couldn’t reach Studio. Check that the server is running."
        : e.message;
    if (demo || !entry.open) notify(reason);
    else {
      error.textContent = reason;
      error.scrollIntoView({ block: "nearest" });
    }
  } finally {
    delete page.dataset.busy;
    scope.removeAttribute("aria-busy");
    if (action.isConnected) action.innerHTML = original;
    controls.forEach((el) => (el.disabled = false));
  }
}
