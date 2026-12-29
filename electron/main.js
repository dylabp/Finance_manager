// Zero-dependency Electron shell for LifeLedger.
// Uses system Electron directly (e.g. /usr/lib/electron44/electron on CachyOS) — no npm install needed!

const { app, BrowserWindow, Menu, shell, dialog, nativeImage } = require("electron");
const { spawn } = require("child_process");
const http = require("http");
const path = require("path");
const fs = require("fs");

const APP_TITLE = "LifeLedger";
const ROOT_DIR = path.resolve(__dirname, "..");
const HOST = process.env.PULSE_HOST || "127.0.0.1";
const PORT = parseInt(process.env.PULSE_PORT || "8742", 10);
const TARGET_URL = process.env.PULSE_APP_URL || `http://${HOST}:${PORT}`;

app.setName(APP_TITLE);
if (process.platform === "win32" && process.env.LIFELEDGER_HW_ACCEL !== "1") {
  // Prevent Electron/Chromium DirectComposition white-window deadlocks when opening DevTools on Windows
  app.commandLine.appendSwitch("disable-gpu-compositing");
}
if (typeof app.setAppUserModelId === "function") {
  app.setAppUserModelId("com.lifeledger.app");
}
if (process.platform === "linux" && typeof app.setDesktopName === "function") {
  app.setDesktopName("lifeledger.desktop");
}

let mainWindow = null;
let serverProc = null;
let ownsServer = false;
let isQuitting = false;

// `LifeLedger.exe --repair-shortcuts` rewrites the Windows shortcuts and exits (used by the installer and
// Settings -> System -> Desktop setup). It must not be blocked by an already running copy.
const REPAIR_SHORTCUTS_ONLY = process.argv.includes("--repair-shortcuts");

// Single-instance lock so double-clicking the desktop icon focuses the existing window
const gotLock = REPAIR_SHORTCUTS_ONLY ? true : app.requestSingleInstanceLock();
if (!gotLock) {
  app.quit();
  process.exit(0);
}

app.on("second-instance", () => {
  if (mainWindow) {
    if (mainWindow.isMinimized()) mainWindow.restore();
    mainWindow.focus();
  }
});

// ---- Windows shortcuts -------------------------------------------------------------------------
// A taskbar pin / Start Menu / Desktop shortcut only opens LifeLedger (and not plain Electron or a
// Chrome app window) when it launches THIS exe with no arguments and has the same AppUserModelID as
// the window. We keep every LifeLedger shortcut that way.
const WIN_AUMID = "com.lifeledger.app";

function isRealWinExe() {
  return process.platform === "win32" && path.basename(process.execPath).toLowerCase() === "lifeledger.exe";
}

function winShortcutOptions() {
  const icon = path.join(__dirname, "icon.ico");
  return {
    target: process.execPath,
    cwd: ROOT_DIR,
    description: "LifeLedger Personal Life Hub",
    icon: fs.existsSync(icon) ? icon : process.execPath,
    iconIndex: 0,
    appUserModelId: WIN_AUMID,
  };
}

function sameFile(a, b) {
  try { return path.resolve(String(a || "")).toLowerCase() === path.resolve(String(b || "")).toLowerCase(); } catch { return false; }
}

function winShortcutsNeedingFix(lnk, opts) {
  try {
    const cur = shell.readShortcutLink(lnk);
    return !sameFile(cur.target, opts.target) || String(cur.args || "").trim() !== "" || cur.appUserModelId !== opts.appUserModelId;
  } catch { return true; }
}

// A pinned item that Windows or Chrome made earlier: points at electron.exe / a Chrome app window for our port.
function isOldLifeLedgerPin(lnk) {
  try {
    const cur = shell.readShortcutLink(lnk);
    const args = String(cur.args || "");
    const tgt = String(cur.target || "").toLowerCase();
    const ours = tgt.includes(path.join(ROOT_DIR, "electron-runtime").toLowerCase());
    const chromeApp = /--app=https?:\/\/(127\.0\.0\.1|localhost):\d+/i.test(args);
    return ours || chromeApp;
  } catch { return false; }
}

// create=true also (re)creates the Desktop + Start Menu shortcuts. Always repairs ones that already exist.
function syncWindowsShortcuts(create) {
  if (!isRealWinExe()) return [];
  const opts = winShortcutOptions();
  const programs = path.join(app.getPath("appData"), "Microsoft", "Windows", "Start Menu", "Programs");
  const wanted = [
    { lnk: path.join(app.getPath("desktop"), "LifeLedger.lnk"), make: create },
    { lnk: path.join(programs, "LifeLedger", "LifeLedger.lnk"), make: create },
    { lnk: path.join(programs, "LifeLedger.lnk"), make: false }, // older layout: fix if present, never create
  ];
  const pinDir = path.join(app.getPath("appData"), "Microsoft", "Internet Explorer", "Quick Launch", "User Pinned", "TaskBar");
  try {
    for (const f of fs.readdirSync(pinDir)) {
      if (/\.lnk$/i.test(f) && /lifeledger|electron|chrome|edge|brave/i.test(f)) {
        const lnk = path.join(pinDir, f);
        if (isOldLifeLedgerPin(lnk)) wanted.push({ lnk, make: false });
      }
    }
  } catch {}
  const touched = [];
  for (const w of wanted) {
    try {
      const exists = fs.existsSync(w.lnk);
      if (!exists && !w.make) continue;
      if (exists && !winShortcutsNeedingFix(w.lnk, opts)) continue;
      fs.mkdirSync(path.dirname(w.lnk), { recursive: true });
      if (shell.writeShortcutLink(w.lnk, exists ? "replace" : "create", opts)) touched.push(w.lnk);
    } catch (err) {
      writeAppLog(`shortcut ${w.lnk}: ${err && err.message ? err.message : err}`);
    }
  }
  return touched;
}

function pingServer(url) {
  return new Promise((resolve) => {
    const req = http.get(`${url}/api/meta`, { timeout: 1000 }, (res) => {
      let body = "";
      res.on("data", (c) => {
        body += c;
      });
      res.on("end", () => {
        resolve(res.statusCode === 200 && body.includes("account_types"));
      });
    });
    req.on("error", () => resolve(false));
    req.on("timeout", () => {
      req.destroy();
      resolve(false);
    });
  });
}

async function waitForServer(url, maxMs = 15000) {
  const start = Date.now();
  while (Date.now() - start < maxMs) {
    if (await pingServer(url)) return true;
    await new Promise((r) => setTimeout(r, 180));
  }
  return false;
}

function findPython() {
  if (process.platform === "win32") return "pythonw";
  const cands = [
    path.join(ROOT_DIR, ".venv", "bin", "python"),
    "/opt/homebrew/bin/python3",
    "/usr/local/bin/python3",
    "/usr/bin/python3",
  ];
  for (const c of cands) {
    try { if (fs.existsSync(c)) return c; } catch {}
  }
  return "python3";
}

function resolveDataDir() {
  if (process.env.LIFELEDGER_DATA_DIR) return path.resolve(process.env.LIFELEDGER_DATA_DIR);
  if (process.platform === "darwin" && ROOT_DIR.includes(".app/Contents/")) {
    return path.join(app.getPath("userData"), "data");
  }
  return path.join(ROOT_DIR, "data");
}

function buildMacMenu() {
  if (process.platform !== "darwin") return;
  const template = [
    { role: "appMenu" },
    { role: "editMenu" },
    { role: "viewMenu" },
    { role: "windowMenu" },
  ];
  Menu.setApplicationMenu(Menu.buildFromTemplate(template));
}

function startBackendIfNeeded() {
  if (process.env.PULSE_APP_URL) return; // app.py launched us and already owns the server
  const dataDir = resolveDataDir();
  fs.mkdirSync(dataDir, { recursive: true });
  const logFd = fs.openSync(path.join(dataDir, "pulse-finance.log"), "a");

  ownsServer = true;
  const spawnOpts = {
    cwd: ROOT_DIR,
    stdio: ["ignore", logFd, logFd],
    windowsHide: true,
    env: { ...process.env, LIFELEDGER_DATA_DIR: dataDir, PULSE_NO_BROWSER: "1", PULSE_DESKTOP_APP: "1" },
  };
  const launchPy = (bin, allowFallback) => {
    const proc = spawn(
      bin,
      [path.join(ROOT_DIR, "app.py"), "--host", HOST, "--port", String(PORT), "--no-browser"],
      spawnOpts
    );
    serverProc = proc;
    proc.on("exit", (code) => {
      if (serverProc === proc) serverProc = null;
      if (!isQuitting && code === 0 && mainWindow && !mainWindow.isDestroyed()) {
        isQuitting = true;
        app.quit();
      }
    });
    proc.on("error", (err) => {
      if (allowFallback && process.platform === "win32" && err && err.code === "ENOENT") {
        launchPy("python", false);
        return;
      }
      if (!isQuitting) {
        dialog.showErrorBox(APP_TITLE, `Could not start Python backend:\n${err.message}`);
      }
    });
  };
  launchPy(findPython(), true);
}

function stopBackend() {
  if (ownsServer && serverProc && !serverProc.killed) {
    try {
      serverProc.kill("SIGTERM");
    } catch (_) {}
    serverProc = null;
  }
}

function getIconPath() {
  const dataDir = process.env.LIFELEDGER_DATA_DIR
    ? path.resolve(process.env.LIFELEDGER_DATA_DIR)
    : path.join(ROOT_DIR, "data");
  if (process.platform === "win32") {
    const activeIco = path.join(dataDir, "active_icon.ico");
    if (fs.existsSync(activeIco)) return activeIco;
    const ico = path.join(__dirname, "icon.ico");
    if (fs.existsSync(ico)) return ico;
  }
  const activePng = path.join(dataDir, "active_icon.png");
  if (fs.existsSync(activePng)) return activePng;
  const png = path.join(__dirname, "icon.png");
  if (fs.existsSync(png)) return png;
  const svg = path.join(__dirname, "icon.svg");
  if (fs.existsSync(svg)) return svg;
  return undefined;
}

function watchDynamicIcon(win) {
  const dataDir = process.env.LIFELEDGER_DATA_DIR
    ? path.resolve(process.env.LIFELEDGER_DATA_DIR)
    : path.join(ROOT_DIR, "data");
  const target = process.platform === "win32"
    ? path.join(dataDir, "active_icon.ico")
    : path.join(dataDir, "active_icon.png");
  let lastMtime = 0;
  try { lastMtime = fs.statSync(target).mtimeMs; } catch (_) {}
  const iv = setInterval(() => {
    if (!win || win.isDestroyed()) { clearInterval(iv); return; }
    try {
      const mt = fs.statSync(target).mtimeMs;
      if (mt && mt !== lastMtime) {
        lastMtime = mt;
        const img = nativeImage.createFromPath(target);
        if (img && !img.isEmpty()) win.setIcon(img);
      }
    } catch (_) {}
  }, 3000);
}

function writeAppLog(line) {
  try {
    const dataDir = resolveDataDir();
    fs.mkdirSync(dataDir, { recursive: true });
    fs.appendFileSync(path.join(dataDir, "pulse-finance.log"), `[electron] ${new Date().toISOString()} ${line}\n`, "utf8");
  } catch {}
}

function safeToggleDevTools(win) {
  if (!win || win.isDestroyed()) return;
  const wc = win.webContents;
  if (!wc || wc.isDestroyed()) return;
  try {
    if (wc.isDevToolsOpened()) {
      wc.closeDevTools();
      return;
    }
    if (process.platform === "win32") {
      wc.openDevTools({ mode: "detach", activate: true });
    } else {
      wc.toggleDevTools();
    }
  } catch (err) {
    writeAppLog(`DevTools toggle failed: ${err && err.message ? err.message : err}`);
  }
}

function openPersonalHubWin(targetUrl) {
  const win = new BrowserWindow({
    width: 1280,
    height: 860,
    minWidth: 720,
    minHeight: 520,
    title: "PizzaHouse Hub",
    backgroundColor: "#0b0e11",
    autoHideMenuBar: true,
    icon: getIconPath(),
    webPreferences: {
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true,
    },
  });
  win.loadURL(targetUrl);
}

function createWindow(url) {
  const iconPath = getIconPath();
  mainWindow = new BrowserWindow({
    width: 1440,
    height: 920,
    minWidth: 960,
    minHeight: 620,
    title: APP_TITLE,
    backgroundColor: "#0b0e11",
    autoHideMenuBar: true,
    show: false,
    icon: iconPath,
    webPreferences: {
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true,
      spellcheck: false,
    },
  });
  if (process.platform === "win32" && iconPath && typeof mainWindow.setIcon === "function") {
    try { mainWindow.setIcon(iconPath); } catch (_) {}
  }

  mainWindow.once("ready-to-show", () => {
    mainWindow.show();
  });

  // Keep page title clean and consistent
  mainWindow.on("page-title-updated", (e, title) => {
    if (!title || title.startsWith("http")) e.preventDefault();
  });

  // Open personal hub (*.pizzahouse.games or explicit LifeLedgerPersonalHub window) in a sandboxed app window
  const origin = new URL(url).origin;
  const _isHttpUrl = (u) => {
    try { const p = new URL(u).protocol; return p === "http:" || p === "https:"; } catch { return false; }
  };
  const _sameOrigin = (u) => {
    try { return new URL(u).origin === origin; } catch { return false; }
  };
  mainWindow.webContents.setWindowOpenHandler(({ url: navUrl, frameName }) => {
    if (_sameOrigin(navUrl)) return { action: "allow" };
    if (!_isHttpUrl(navUrl)) return { action: "deny" };
    let isPizza = false;
    try {
      const h = new URL(navUrl).hostname.toLowerCase();
      isPizza = h === "pizzahouse.games" || h.endsWith(".pizzahouse.games");
    } catch {}
    if (frameName === "LifeLedgerPersonalHub" || isPizza) {
      openPersonalHubWin(navUrl);
      return { action: "deny" };
    }
    shell.openExternal(navUrl);
    return { action: "deny" };
  });
  mainWindow.webContents.on("will-navigate", (e, navUrl) => {
    if (!_sameOrigin(navUrl) && !navUrl.startsWith("data:") && !navUrl.startsWith("blob:")) {
      e.preventDefault();
      if (_isHttpUrl(navUrl)) shell.openExternal(navUrl);
    }
  });

  // Keyboard shortcuts: Ctrl+R / F5 reload, F12 / Ctrl+Shift+I DevTools
  mainWindow.webContents.on("before-input-event", (e, input) => {
    if (input.type !== "keyDown") return;
    const key = String(input.key || "").toLowerCase();
    if (input.key === "F5" || ((input.control || input.meta) && key === "r")) {
      mainWindow.webContents.reload();
      e.preventDefault();
    } else if (
      input.key === "F12" ||
      ((input.control || input.meta) && input.shift && key === "i") ||
      (process.platform === "darwin" && input.meta && input.alt && key === "i")
    ) {
      safeToggleDevTools(mainWindow);
      e.preventDefault();
    }
  });

  mainWindow.webContents.on("render-process-gone", (_ev, details) => {
    const reason = (details && details.reason) || "unknown";
    writeAppLog(`render-process-gone: reason=${reason} exitCode=${details && details.exitCode}`);
    if (reason === "clean-exit" || isQuitting || !mainWindow || mainWindow.isDestroyed()) return;
    try { mainWindow.webContents.closeDevTools(); } catch {}
    dialog.showMessageBox(mainWindow, {
      type: "warning",
      title: APP_TITLE,
      message: `The window stopped responding (${reason}).`,
      detail: "Your saved data is safe. Click Reload to recover (if this happened when opening DevTools on Windows, it will now open in a detached window).",
      buttons: ["Reload", "Close"],
      defaultId: 0,
    }).then((res) => {
      if (res.response === 0 && mainWindow && !mainWindow.isDestroyed()) mainWindow.webContents.reload();
    }).catch(() => {});
  });
  mainWindow.on("unresponsive", () => {
    writeAppLog("mainWindow unresponsive");
  });

  // Handle .json backup downloads smoothly
  mainWindow.webContents.session.on("will-download", (_event, item) => {
    item.once("done", (_ev, state) => {
      if (state === "completed" && mainWindow && !mainWindow.isDestroyed()) {
        mainWindow.webContents.executeJavaScript(
          `console.log(${JSON.stringify("Saved: " + item.getSavePath())})`
        ).catch(() => {});
      }
    });
  });

  mainWindow.loadURL(url);
  watchDynamicIcon(mainWindow);

  mainWindow.on("closed", () => {
    mainWindow = null;
  });
}

app.on("child-process-gone", (_ev, details) => {
  if (!details) return;
  writeAppLog(`child-process-gone: type=${details.type} reason=${details.reason} exitCode=${details.exitCode}`);
});

app.whenReady().then(async () => {
  if (REPAIR_SHORTCUTS_ONLY) {
    const made = syncWindowsShortcuts(true);
    writeAppLog(`repair-shortcuts: ${made.length ? made.join(", ") : "nothing to change"}`);
    app.quit();
    return;
  }
  try { syncWindowsShortcuts(false); } catch {} // keep existing pins pointed at LifeLedger.exe
  buildMacMenu();
  if (process.platform === "darwin" && app.dock) {
    try {
      const ico = path.join(__dirname, "icon.png");
      if (fs.existsSync(ico)) app.dock.setIcon(ico);
    } catch {}
  }
  let alreadyUp = await pingServer(TARGET_URL);
  if (!alreadyUp) {
    startBackendIfNeeded();
    alreadyUp = await waitForServer(TARGET_URL, 15000);
  }
  if (!alreadyUp) {
    dialog.showErrorBox(
      APP_TITLE,
      `The local backend did not respond at ${TARGET_URL}.\n\nCheck data/pulse-finance.log for details.`
    );
    stopBackend();
    app.quit();
    return;
  }
  createWindow(TARGET_URL);
});

app.on("activate", async () => {
  if (BrowserWindow.getAllWindows().length === 0) {
    if (await pingServer(TARGET_URL)) createWindow(TARGET_URL);
    else { startBackendIfNeeded(); if (await waitForServer(TARGET_URL, 10000)) createWindow(TARGET_URL); }
  }
});

app.on("window-all-closed", () => {
  if (process.platform !== "darwin") {
    isQuitting = true;
    stopBackend();
    app.quit();
  }
});

app.on("before-quit", () => {
  isQuitting = true;
  stopBackend();
});

process.on("SIGINT", () => {
  isQuitting = true;
  stopBackend();
  process.exit(0);
});

process.on("SIGTERM", () => {
  isQuitting = true;
  stopBackend();
  process.exit(0);
});
