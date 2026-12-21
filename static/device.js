"use strict";
const vaultName = "nt.offline.1";
let installRequest,
  unlocked,
  reminderTimer,
  flushing = false;
const root = document.documentElement;
root.dataset.theme = localStorage.getItem("nt.theme") || "light";
window.addEventListener("beforeinstallprompt", (e) => {
  e.preventDefault();
  installRequest = e;
});
if ("serviceWorker" in navigator)
  navigator.serviceWorker
    .register("/sw.js", { updateViaCache: "none" })
    .then((reg) => {
      if (!navigator.serviceWorker.controller) return;
      navigator.serviceWorker.addEventListener(
        "controllerchange",
        () => notify("New version ready. Refresh after saving your changes."),
        { once: true },
      );
      reg.update().catch(() => {});
    })
    .catch(() =>
      notify("Offline support unavailable. Use localhost or HTTPS."),
    );
function resetDevice() {
  unlocked = null;
  clearInterval(reminderTimer);
}
function deviceMenu() {
  const saved = localStorage.getItem(vaultName),
    demo = state.demo;
  dialog(
    "Devices & offline",
    `<h3>Install NutriTrack</h3><p>Use your browser’s Install app or Add to Home Screen option on localhost or HTTPS.</p>
 ${installRequest ? btn("install", "Install app", "download", "outline full") : ""}
 <h3>Daily reminder</h3>
 <form id="reminder">${field("time", "Local time", localStorage.getItem("nt.alarm." + state.personal.ref) || "", "time", "")}
 <small>Works while this app is open. Clear the time to turn off.</small>${submit("Save reminder")}</form>
 <h3>Offline diary</h3>${
   demo
     ? "<p>Sign in to a personal account to enable offline storage.</p>"
     : `<p>Keep an encrypted copy of the last 30 days and your food list on this device. Use a separate passphrase. Lost passphrases cannot be recovered.</p>
 ${unlocked ? "<small>Unlocked · " + unlocked.pending.length + " waiting to sync</small>" : ""}
 <form id="vault">${field("pass", "Offline passphrase", "", "password", 'required minlength="10" autocomplete="off"')}
 ${submit(saved ? "Unlock and sync" : "Enable offline diary")}</form>
 ${saved ? btn("erase", "Remove offline data", "trash-2", "danger full") : ""}`
 }`,
  );
  onSubmit("#reminder", async (data) => {
    localStorage.setItem("nt.alarm." + state.personal.ref, data.time);
    if (
      data.time &&
      "Notification" in window &&
      Notification.permission === "default"
    )
      await Notification.requestPermission();
    deviceSync();
    closeDialog();
    notify(data.time ? "Reminder active while open" : "Reminder disabled");
  });
  if (!demo)
    onSubmit("#vault", async (data) => {
      const u = await unlock(data.pass);
      if (u.ref !== state.personal.ref)
        throw Error("Offline data belongs to another account.");
      unlocked = u;
      await flushQueue();
      closeDialog();
      notify("Offline diary updated");
    });
}
function deviceSync() {
  clearInterval(reminderTimer);
  const ref = state.personal.ref,
    time = localStorage.getItem("nt.alarm." + ref);
  if (time)
    reminderTimer = setInterval(async () => {
      const t = new Date(),
        key = "nt.sent." + ref;
      if (
        t.toTimeString().slice(0, 5) !== time ||
        localStorage.getItem(key) === t.toDateString()
      )
        return;
      localStorage.setItem(key, t.toDateString());
      notify("Time to review your diary");
      if (
        "Notification" in window &&
        Notification.permission === "granted" &&
        "serviceWorker" in navigator
      )
        (await navigator.serviceWorker.ready).showNotification("NutriTrack", {
          body: "Time to review your diary.",
        });
    }, 15000);
  if (unlocked && unlocked.ref !== ref) unlocked = null;
  if (unlocked && !flushing) flushQueue().catch(errorMsg);
}
const encode = new TextEncoder(),
  decode = new TextDecoder();
const bytes = (s) => Uint8Array.from(atob(s), (ch) => ch.charCodeAt(0));
function base64(buffer) {
  const data = new Uint8Array(buffer);
  let s = "";
  for (let i = 0; i < data.length; i += 4096)
    s += String.fromCharCode(...data.subarray(i, i + 4096));
  return btoa(s);
}
async function unlock(pass) {
  const store = JSON.parse(localStorage.getItem(vaultName) || "null");
  const salt = store
    ? bytes(store.salt)
    : crypto.getRandomValues(new Uint8Array(16));
  const material = await crypto.subtle.importKey(
    "raw",
    encode.encode(pass),
    "PBKDF2",
    false,
    ["deriveKey"],
  );
  const key = await crypto.subtle.deriveKey(
    { name: "PBKDF2", salt, hash: "SHA-256", iterations: 600000 },
    material,
    { name: "AES-GCM", length: 256 },
    false,
    ["encrypt", "decrypt"],
  );
  if (!store) return { key, salt, ref: state.personal.ref, pending: [] };
  try {
    const data = await crypto.subtle.decrypt(
      { name: "AES-GCM", iv: bytes(store.iv) },
      key,
      bytes(store.data),
    );
    return { ...JSON.parse(decode.decode(data)), key, salt, version: store.iv };
  } catch {
    throw Error("Could not unlock. Check your offline passphrase.");
  }
}
async function persist(u) {
  const iv = crypto.getRandomValues(new Uint8Array(12));
  const { key, salt, version, ...values } = u;
  const data = await crypto.subtle.encrypt(
    { name: "AES-GCM", iv },
    key,
    encode.encode(JSON.stringify(values)),
  );
  if (JSON.parse(localStorage.getItem(vaultName) || "null")?.iv !== version)
    throw Error("Offline copy changed in another tab. Unlock it again.");
  localStorage.setItem(
    vaultName,
    JSON.stringify({ iv: base64(iv), data: base64(data), salt: base64(salt) }),
  );
  u.version = base64(iv);
}
async function flushQueue() {
  const u = unlocked;
  if (!u || !state || flushing || state.personal.ref !== u.ref) return;
  flushing = true;
  try {
    const dirty = u.pending.length;
    for (const payload of [...u.pending]) {
      await api("commit", payload);
      u.pending.shift();
      await persist(u);
    }
    if (dirty) await sync();
    if (!state || state.personal.ref !== u.ref) return;
    u.entries = state.entries.filter((e) => e.date >= addDays(state.date, -29));
    u.foods = state.foods.map(({ food_name, calories }) => ({
      food_name,
      calories,
    }));
    u.date = state.date;
    await persist(u);
    if (dirty) notify("Offline meals synced");
  } finally {
    flushing = false;
  }
}
function offlineStart(error) {
  if (!localStorage.getItem(vaultName)) {
    showSignedOut();
    const status = document.createElement("div");
    status.className = "nt-connection";
    status.setAttribute("role", "status");
    status.innerHTML = `<span>Studio is offline. Start the local server to sign in or use the demo.</span>${btn("retry", "Reconnect", "refresh-cw")}`;
    $("#welcome").prepend(status);
    return;
  }
  $("#workspace").hidden = true;
  $("#account").hidden = false;
  $("#account").innerHTML =
    `<div class="card offline"><h1>Offline diary</h1><p>Unlock the copy saved on this device.</p><form id="offlineKey">${field("pass", "Offline passphrase", "", "password")}${submit("Unlock")}</form>${btn("retry", "Reconnect", "refresh-cw", "outline full")}</div>`;
  onSubmit("#offlineKey", async (d) => {
    unlocked = await unlock(d.pass);
    offlinePage();
  });
}
function offlinePage() {
  const u = unlocked;
  const now = new Date(),
    today =
      now.getFullYear() +
      "-" +
      String(now.getMonth() + 1).padStart(2, "0") +
      "-" +
      String(now.getDate()).padStart(2, "0");
  $("#account").innerHTML =
    `<div class="card offline"><h1>Offline diary</h1><p>Saved through ${u.date} · ${u.pending.length} waiting to sync</p>
 <form id="offlineMeal">${select(
   "food",
   "Saved food",
   u.foods.map((f) => [f.food_name, f.food_name]),
   "",
 )}
 ${field("grams", "Grams", "", "number", 'step=".1" min=".1" max="5000" required')}
 <div class="two">${field("date", "Date", today, "date", 'max="' + today + '" required')}${field("time", "Time", now.toTimeString().slice(0, 5), "time")}</div>
 ${submit("Save offline")}</form>
 ${btn("retry", "Reconnect and sync", "refresh-cw", "outline full")}${btn("lock", "Lock", "lock", "link full")}
 <small>Sign in to the same account and unlock in Devices & offline if your session has expired.</small>
 ${u.pending.map((p) => `<p>Pending · ${p.date} · ${esc(p.items[0].name)} · ${p.items[0].grams} g</p>`).join("")}
 <h3>Recent meals</h3>${[...u.entries]
   .reverse()
   .map((e) => `<p>${e.date} · ${esc(e.food_name)} · ${e.calories} kcal</p>`)
   .join("")}</div>`;
  paint();
  onSubmit("#offlineMeal", async (d) => {
    u.pending.push({
      date: d.date,
      time: d.time,
      ref: u.ref,
      token: crypto.randomUUID(),
      items: [{ name: d.food, grams: d.grams }],
    });
    try {
      await persist(u);
    } catch (err) {
      u.pending.pop();
      throw err;
    }
    offlinePage();
  });
}
window.addEventListener("online", () => {
  if (unlocked)
    sync().catch(() => notify("Reconnect when the server is available."));
});
window.addEventListener("offline", () => {
  if (unlocked && state) {
    modal.close();
    offlinePage();
    $("#workspace").hidden = true;
    $("#account").hidden = false;
  }
});
document.addEventListener("click", async (e) => {
  const action = e.target.closest("[data-action]")?.dataset.action;
  if (action === "theme") {
    root.dataset.theme = root.dataset.theme === "dark" ? "light" : "dark";
    localStorage.setItem("nt.theme", root.dataset.theme);
    if (state && view === "lab") render();
  }
  if (action === "device") deviceMenu();
  if (action === "install" && installRequest) {
    await installRequest.prompt();
    installRequest = null;
  }
  if (action === "retry")
    sync().catch(() => notify("Server still unavailable"));
  if (action === "lock") {
    unlocked = null;
    offlineStart();
  }
  if (
    action === "erase" &&
    confirm(
      "Remove the encrypted copy and any unsynced meals from this device?",
    )
  ) {
    unlocked = null;
    localStorage.removeItem(vaultName);
    deviceMenu();
  }
});
