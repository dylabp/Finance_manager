// Zero-dependency Electron shell for LifeLedger.
// Uses system Electron directly (e.g. /usr/lib/electron44/electron on CachyOS) — no npm install needed!

const { app, BrowserWindow, shell, dialog } = require("electron");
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

// Single-instance lock so double-clicking the desktop icon focuses the existing window
const gotLock = app.requestSingleInstanceLock();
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
  if (process.platform === "win32") return "python";
  return "python3";
}

function startBackendIfNeeded() {
  if (process.env.PULSE_APP_URL) return; // app.py launched us and already owns the server
  const dataDir = process.env.LIFELEDGER_DATA_DIR
    ? path.resolve(process.env.LIFELEDGER_DATA_DIR)
    : path.join(ROOT_DIR, "data");
  fs.mkdirSync(dataDir, { recursive: true });
  const logFd = fs.openSync(path.join(dataDir, "pulse-finance.log"), "a");

  ownsServer = true;
  serverProc = spawn(
    findPython(),
    [path.join(ROOT_DIR, "app.py"), "--host", HOST, "--port", String(PORT), "--no-browser"],
    {
      cwd: ROOT_DIR,
      stdio: ["ignore", logFd, logFd],
      env: { ...process.env, PULSE_NO_BROWSER: "1", PULSE_DESKTOP_APP: "1" },
    }
  );
  serverProc.on("exit", (code) => {
    serverProc = null;
    if (!isQuitting && code === 0 && mainWindow && !mainWindow.isDestroyed()) {
      isQuitting = true;
      app.quit();
    }
  });
  serverProc.on("error", (err) => {
    if (!isQuitting) {
      dialog.showErrorBox(APP_TITLE, `Could not start Python backend:\n${err.message}`);
    }
  });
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
  if (process.platform === "win32") {
    const ico = path.join(__dirname, "icon.ico");
    if (fs.existsSync(ico)) return ico;
  }
  const png = path.join(__dirname, "icon.png");
  if (fs.existsSync(png)) return png;
  const svg = path.join(__dirname, "icon.svg");
  if (fs.existsSync(svg)) return svg;
  return undefined;
}

function openPersonalHubWin(targetUrl) {
  let hostTitle = "Personal Hub";
  try { hostTitle = new URL(targetUrl).hostname || "Personal Hub"; } catch (_) {}
  const win = new BrowserWindow({
    width: 1280,
    height: 860,
    minWidth: 720,
    minHeight: 520,
    title: hostTitle,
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
  mainWindow = new BrowserWindow({
    width: 1440,
    height: 920,
    minWidth: 960,
    minHeight: 620,
    title: APP_TITLE,
    backgroundColor: "#0b0e11",
    autoHideMenuBar: true,
    show: false,
    icon: getIconPath(),
    webPreferences: {
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true,
      spellcheck: false,
    },
  });

  mainWindow.once("ready-to-show", () => {
    mainWindow.show();
  });

  // Keep page title clean and consistent
  mainWindow.on("page-title-updated", (e, title) => {
    if (!title || title.startsWith("http")) e.preventDefault();
  });

  // Open Personal Hub (hub.pizzahouse.games or ANY user-configured custom domain) in a sandboxed app window
  const origin = new URL(url).origin;
  mainWindow.webContents.setWindowOpenHandler(({ url: navUrl, frameName }) => {
    if (navUrl.startsWith(origin)) return { action: "allow" };
    if (
      /^https?:\/\//i.test(navUrl) &&
      (frameName === "LifeLedgerPersonalHub" || navUrl.startsWith("https://hub.pizzahouse.games"))
    ) {
      openPersonalHubWin(navUrl);
      return { action: "deny" };
    }
    shell.openExternal(navUrl);
    return { action: "deny" };
  });
  mainWindow.webContents.on("will-navigate", (e, navUrl) => {
    if (!navUrl.startsWith(origin) && !navUrl.startsWith("data:") && !navUrl.startsWith("blob:")) {
      e.preventDefault();
      shell.openExternal(navUrl);
    }
  });

  // Keyboard shortcuts: Ctrl+R / F5 reload, F12 / Ctrl+Shift+I DevTools
  mainWindow.webContents.on("before-input-event", (e, input) => {
    if (input.type !== "keyDown") return;
    if (input.key === "F5" || ((input.control || input.meta) && input.key.toLowerCase() === "r")) {
      mainWindow.webContents.reload();
      e.preventDefault();
    } else if (input.key === "F12" || ((input.control || input.meta) && input.shift && input.key.toLowerCase() === "i")) {
      mainWindow.webContents.toggleDevTools();
      e.preventDefault();
    }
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

  mainWindow.on("closed", () => {
    mainWindow = null;
  });
}

app.whenReady().then(async () => {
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

app.on("window-all-closed", () => {
  isQuitting = true;
  stopBackend();
  app.quit();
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
