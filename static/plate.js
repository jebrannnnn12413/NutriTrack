"use strict";
function openPlate(fridge = false) {
  dialog(
    fridge ? "Fridge to recipe" : "Scan a plate",
    scanTabs("plate") +
      `<small>${fridge ? "Photograph visible ingredients. Check each match before searching recipes." : "For one Indian dish, try the 15-class model. It cannot identify unfamiliar dishes reliably."} Choose a provider before adding a photo. Local uses overlapping crops. Gemini can propose tighter boxes and sends the image to Google.</small>
 ${select("engine", "Recognition", [["local", "Local · CLIP"], ...(fridge ? [] : [["indian", "Indian dishes · single food"]]), ...(state.ai ? [["gemini", "Gemini · online"]] : []), ["manual", "Draw boxes manually"]], "local")}
 ${photoBox(fridge ? "Choose a fridge photo" : "Choose a meal photo", fridge ? "Use good light and keep ingredients visible." : "Photograph the plate from above.", "scan")}
 <div id="plateStage" hidden><div class="plateView"><div id="plateFrame"><img alt="Plate" id="platePhoto"></div><div id="regions"></div></div>
 <small>Choose each food you recognise. Unselected regions are skipped. Drag on the image to add a region. Similarity is not a probability.</small>
 ${btn("reviewPlate", fridge ? "Find recipes" : "Review selected foods", "check", "primary full")}</div>`,
    true,
  );
  const frame = $("#plateFrame"),
    img = $("#platePhoto"),
    list = $("#regions"),
    provider = $('[name="engine"]');
  const regions = [];
  let engine, origin;
  function draw() {
    frame.querySelectorAll(".mark").forEach((el) => el.remove());
    for (const [i, r] of regions.entries()) {
      const [x, y, w, h] = r.box;
      frame.insertAdjacentHTML(
        "beforeend",
        `<div class="mark" style="left:${x}%;top:${y}%;width:${w}%;height:${h}%"><b>${i + 1}</b></div>`,
      );
    }
    list.innerHTML =
      regions
        .map((r, i) => {
          const items = [
            ...new Set([
              ...(r.matches || []),
              ...state.foods.map((f) => f.food_name),
            ]),
          ];
          return `<article class="region"><div class="row"><b>${i + 1} · ${esc(r.labels[0] || "Manual region")}</b>${btn("removeBox", "Remove region", "x", "icon", i)}</div>
    <small>${esc(r.quality || "Choose the food inside the box")} ${r.similarity ?? ""}</small>
    ${r.labels.length > 1 ? "<small>Also possible · " + esc(r.labels.slice(1).join(", ")) + "</small>" : ""}
    ${select("region", "Match", [["", "Skip this region"], ...items.map((n) => [n, n])], r.selected || "")}</article>`;
        })
        .join("") || "<p>Draw a rectangle to add a food.</p>";
    list
      .querySelectorAll("select")
      .forEach(
        (el, i) => (el.onchange = () => (regions[i].selected = el.value)),
      );
    list.querySelectorAll("button").forEach(
      (b) =>
        (b.onclick = () => {
          regions.splice(+b.dataset.val, 1);
          draw();
        }),
    );
    paint();
  }
  const point = (e) => {
    const r = frame.getBoundingClientRect();
    return [(e.clientX - r.left) / r.width, (e.clientY - r.top) / r.height].map(
      (x) => Math.max(0, Math.min(100, 100 * x)),
    );
  };
  frame.onpointerdown = (e) => {
    origin = point(e);
    frame.setPointerCapture(e.pointerId);
  };
  frame.onpointerup = (e) => {
    if (!origin) return;
    const [x, y] = origin,
      [a, b] = point(e);
    origin = null;
    if (Math.abs(a - x) < 4 || Math.abs(b - y) < 4 || regions.length >= 12)
      return;
    regions.push({
      box: [Math.min(x, a), Math.min(y, b), Math.abs(a - x), Math.abs(b - y)],
      labels: [],
    });
    draw();
  };
  frame.onpointercancel = () => (origin = null);
  bindReader(async (file, current, status) => {
    const form = new FormData();
    form.append("file", file);
    form.append("provider", provider.value);
    if (fridge) form.append("intent", "fridge");
    engine = "Manual";
    regions.length = 0;
    img.src = scanUrl;
    $("#packPreview").hidden = true;
    $("#plateStage").hidden = false;
    draw();
    if (provider.value === "manual") return;
    provider.disabled = true;
    frame.style.pointerEvents = "none";
    try {
      status.textContent =
        "Checking the photo… First local use may download models.";
      const ticket = await api("plate", form);
      while (current()) {
        await new Promise((resolve) => setTimeout(resolve, 950));
        if (!current()) return;
        const data = await api("plate/" + ticket.job);
        if (data.pending) continue;
        if (!current()) return;
        engine = data.engine;
        for (const r of data.regions) regions.push({ ...r, selected: "" });
        draw();
        status.textContent = regions.length
          ? "Review each suggested region below."
          : "No confident matches. Draw a box to choose a food manually.";
        notify(
          engine +
            " · " +
            data.seconds +
            " s · " +
            regions.length +
            " suggested regions",
        );
        return;
      }
    } finally {
      provider.disabled = false;
      frame.style.pointerEvents = "";
    }
  });
  $('[data-action="reviewPlate"]').onclick = () => {
    const items = regions
      .filter((r) => r.selected)
      .map((r) => {
        const f = state.foods.find((x) => x.food_name === r.selected);
        return {
          name: r.selected,
          grams: "",
          hint:
            "Typical portion " +
            (f.serving_g || 100) +
            " g · enter actual weight",
          prediction: r.labels[0],
          engine,
        };
      });
    if (!items.length)
      return errorMsg(Error("Choose at least one matching food."));
    if (fridge) {
      mealIdeas(items.map((i) => i.name));
      return;
    }
    reviewMeal({
      items,
      date: day,
      time: new Date().toTimeString().slice(0, 5),
    });
  };
}
document.addEventListener("click", (e) => {
  if (e.target.closest('[data-action="plate"]')) openPlate();
});
