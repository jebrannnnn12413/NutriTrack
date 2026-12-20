"use strict";

function scanTabs(active) {
  const tabs = [
    ["scan", "Meal", "utensils"],
    ["plate", "Plate", "scan"],
    ["barcode", "Barcode", "scan-barcode"],
    ["label", "Label", "scan-text"],
  ];
  return `<div class="scanTabs">${tabs.map(([key, title, ic]) => btn(key, title, ic, key === active ? "active" : "")).join("")}</div>`;
}

function photoBox(title, description, ic) {
  return `<label class="drop">${icon(ic)}<b>${title}</b><small>${description}</small>
  <input id="packImage" type="file" name="file" accept="image/png,image/jpeg,image/webp"></label>
  <video id="liveVideo" muted playsinline hidden></video>
  ${btn("camera", "Use camera", "camera", "outline full")}
  <img id="packPreview" hidden alt="Selected package"><p id="reading" role="status"></p>`;
}

let cameraStream;
function stopCamera() {
  cameraStream?.getTracks().forEach((track) => track.stop());
  cameraStream = null;
}
function bindReader(process) {
  const token = requestId,
    button = $('[data-action="camera"]'),
    video = $("#liveVideo"),
    file = $("#packImage");
  const current = () => token === requestId && modal.open;
  const reset = () => {
    stopCamera();
    video.hidden = true;
    button.textContent = "Use camera";
    button.ariaLabel = button.title = button.textContent;
  };
  async function read(image) {
    if (!image || !current()) return;
    reset();
    $("#error").textContent = "";
    if (image.size > 10485760) {
      errorMsg(Error("Use a photo smaller than 10 MB."));
      return;
    }
    const preview = $("#packPreview"),
      status = $("#reading");
    if (scanUrl) URL.revokeObjectURL(scanUrl);
    scanUrl = URL.createObjectURL(image);
    preview.src = scanUrl;
    preview.hidden = false;
    file.disabled = button.disabled = true;
    try {
      status.textContent = "Reading image…";
      await process(image, current, status);
      if (current()) status.textContent = "";
    } catch (err) {
      if (current()) {
        status.textContent = "";
        errorMsg(err);
      }
    } finally {
      file.disabled = button.disabled = false;
    }
  }
  file.onchange = () => read(file.files[0]);
  button.onclick = async () => {
    if (!cameraStream) {
      button.disabled = true;
      try {
        const stream = await navigator.mediaDevices.getUserMedia({
          audio: false,
          video: {
            facingMode: { ideal: "environment" },
            width: { ideal: 1920 },
          },
        });
        if (!current()) {
          stream.getTracks().forEach((t) => t.stop());
          return;
        }
        cameraStream = stream;
        video.srcObject = stream;
        video.hidden = false;
        await video.play();
        button.textContent = "Capture photo";
        button.ariaLabel = button.title = button.textContent;
      } catch {
        if (current()) {
          reset();
          errorMsg(
            Error(
              "Camera unavailable. Allow camera access on localhost or upload a photo.",
            ),
          );
        }
      } finally {
        button.disabled = false;
      }
    } else if (video.videoWidth) {
      const canvas = document.createElement("canvas");
      canvas.width = video.videoWidth;
      canvas.height = video.videoHeight;
      canvas.getContext("2d").drawImage(video, 0, 0);
      canvas.toBlob(read, "image/jpeg", 0.95);
    }
  };
}

function barcodeScanner() {
  dialog(
    "Scan a package",
    scanTabs("barcode") +
      photoBox(
        "Choose a barcode photo",
        "Keep the bars and both white borders in view.",
        "scan-barcode",
      ) +
      `<form id="codeForm">${field("code", "Or enter the barcode", "", "text", 'required inputmode="numeric" maxlength="24" placeholder="EAN or UPC digits"')}
 ${submit("Check my library")}</form><div id="product"></div>`,
  );
  const input = $("#codeForm [name=code]");
  input.oninput = () => $("#product").replaceChildren();
  bindReader(async (image, current) => {
    input.value = "";
    $("#product").replaceChildren();
    const form = new FormData();
    form.append("file", image);
    const result = await api("barcode", form);
    if (current()) showProduct(result);
  });
  onSubmit("#codeForm", async (values) => {
    const token = requestId;
    const data = await api("barcode", values);
    if (token === requestId) showProduct(data);
  });
}
function showProduct({ code, saved, draft, message }) {
  $("#codeForm [name=code]").value = code;
  $("#error").textContent = "";
  const panel = $("#product");
  if (saved) {
    panel.innerHTML = `<div class="hint"><b>${esc(saved.food_name)}</b><small>In your library · ${saved.calories} kcal per 100 g</small></div>${btn("choose", "Log product", "plus", "primary full", saved.food_name)}${btn("editFood", "Edit product", "pencil", "outline full", saved.food_id)}`;
  } else {
    panel.innerHTML = `<div class="hint">${esc(message || "This code is new to your library.")}</div>
   ${draft && Object.keys(draft).length ? btn("reviewPack", "Review product", "check", "primary full") : btn("onlinePack", "Look up online", "globe", "outline full")}
   <small>${draft ? 'Data from <a href="https://world.openfoodfacts.org/product/' + code + '" target="_blank" rel="noopener">Open Food Facts</a> · ODbL. Check against the package.' : "Online lookup shares only the product code with Open Food Facts."}</small>
   ${btn("fromLabel", "Scan nutrition panel", "scan-text", "outline full")}
   ${btn("typeProduct", "Enter manually", "pencil", "link full")}`;
    const online = $('[data-action="onlinePack"]');
    if (online)
      online.onclick = async () => {
        const token = requestId;
        online.disabled = true;
        online.textContent = "Checking…";
        try {
          const response = await api("barcode", { code, online: true });
          if (token === requestId && online.isConnected) showProduct(response);
        } catch (e) {
          if (token === requestId) errorMsg(e);
        } finally {
          online.disabled = false;
          online.textContent = "Look up online";
        }
      };
    const review = $('[data-action="reviewPack"]');
    if (review) review.onclick = () => foodForm(draft, { code, review: true });
    $('[data-action="fromLabel"]').onclick = () => labelScanner(code);
    $('[data-action="typeProduct"]').onclick = () =>
      foodForm({ category: "Packaged" }, { code, review: true });
  }
  paint();
  panel.scrollIntoView({ block: "nearest" });
}

async function recognize(image, status) {
  const root = location.origin + "/static/ocr";
  const worker = await Tesseract.createWorker("eng", 1, {
    workerPath: root + "/worker.min.js",
    workerBlobURL: false,
    corePath: root + "/tesseract-core-lstm.wasm.js",
    langPath: root,
    logger: (m) => {
      if (m.status === "recognizing text")
        status.textContent = `Reading label · ${Math.round(m.progress * 100)}%`;
    },
  });
  try {
    const bitmap = await createImageBitmap(image);
    const ratio = Math.min(2, 2100 / Math.max(bitmap.width, bitmap.height));
    const canvas = document.createElement("canvas");
    canvas.width = bitmap.width * ratio;
    canvas.height = bitmap.height * ratio;
    const ctx = canvas.getContext("2d");
    ctx.fillStyle = "white";
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    ctx.filter = "grayscale(1) contrast(1.25)";
    ctx.drawImage(bitmap, 0, 0, canvas.width, canvas.height);
    bitmap.close();
    await worker.setParameters({ tessedit_pageseg_mode: "6" });
    const { data } = await worker.recognize(canvas);
    return data.text.trim();
  } finally {
    await worker.terminate();
  }
}

function labelScanner(code = "") {
  dialog(
    "Read a nutrition label",
    scanTabs("label") +
      (code ? `<p>Linking to ${esc(code)}</p>` : "") +
      photoBox(
        "Choose a nutrition panel",
        "Crop to an upright English label. OCR runs in your browser.",
        "scan-text",
      ) +
      `<form id="labelForm"><label>Check the extracted text or paste your own<textarea name="text" rows="6" maxlength="12000" required placeholder="Energy 360 kcal&#10;Protein 12 g&#10;Total fat 8 g&#10;Carbohydrates 60 g"></textarea></label>
 <div class="two">${select(
   "column",
   "Value column",
   [
     [0, "First"],
     [1, "Second"],
     [2, "Third"],
   ],
   0,
 )}
 ${field("grams", "Column weight (g)", "", "number", 'required step="any" min=".1" max="5000" placeholder="e.g. 100"')}</div>
 <small>Count amounts from the left, skipping % values. Enter 100 for a per-100 g column, or the serving weight in grams. Check units carefully.</small>
 ${submit("Review nutrients")}</form>${btn("manualLabel", "Enter manually", "pencil", "link full")}`,
  );
  const f = $("#labelForm").elements;
  $('[data-action="manualLabel"]').onclick = () =>
    foodForm({ category: "Packaged" }, { code, review: true });
  bindReader(async (image, current, status) => {
    f.text.value = "";
    f.grams.value = "";
    let text;
    try {
      text = await recognize(image, status);
    } catch {
      throw Error(
        "OCR couldn't read this file. Try a closer crop or paste the label text.",
      );
    }
    if (!current()) return;
    if (!text) throw Error("No label text found. Try a clearer crop.");
    f.text.value = text;
    if (/\bper\s*100\s*g\b/i.test(text) && !/serving/i.test(text))
      f.grams.value = 100;
    f.text.scrollIntoView({ block: "nearest" });
  });
  onSubmit("#labelForm", async (data) => {
    const token = requestId,
      draft = await api("label", data);
    if (token === requestId)
      foodForm(
        { ...draft, category: "Packaged" },
        { code, review: true, label: data.text },
      );
  });
}
document.addEventListener("click", (e) => {
  const action = e.target.closest("[data-action]")?.dataset.action;
  if (action === "barcode") barcodeScanner();
  if (action === "label") labelScanner();
});
