"use strict";
const fs = require("node:fs");
const path = require("node:path");
const { windowsIdentity } = require("./windows-identity.cjs");
const { restoreAdminLogin } = require("./admin-login.cjs");
const {
  APP_USER_MODEL_ID,
  SESSION_PARTITION,
  RETRY_CHANNEL,
  createPolicy,
  restoreBounds,
  classifyLoadError,
  sanitizeDownloadName,
} = require("./policy.cjs");

async function startDesktop(electron, config = {}) {
  const { app, BrowserWindow, session, ipcMain, screen, Menu, nativeImage, shell } = electron;
  if (app.isPackaged && Object.keys(config).length)
    throw new Error("Packaged clients do not accept test configuration");
  const policy = createPolicy({
    testUrl: config.testUrl,
    packaged: app.isPackaged,
    statusPagePath: path.join(__dirname, "../ui/status.html"),
  });
  const dialogs = config.dialog || electron.dialog;
  app.setName("纸间商店");
  if (process.platform === "win32") app.setAppUserModelId(APP_USER_MODEL_ID);
  if (!app.requestSingleInstanceLock()) {
    app.quit();
    return {
      getWindow: () => null,
      session: null,
      targetUrl: policy.targetUrl,
    };
  }
  let window = null,
    stateTimer = null,
    loadTimer = null,
    attempt = 0;
  let retrying = false,
    loadingFailure = false;
  let allowQuit = false,
    quitFlushPending = false;
  app.on("second-instance", () => {
    if (!window || window.isDestroyed()) return;
    if (window.isMinimized()) window.restore();
    if (config.show !== false) window.show();
    window.focus();
  });
  await app.whenReady();
  Menu.setApplicationMenu(null);
  const taskbarDetails = process.platform === "win32" ? windowsIdentity(app) : null;
  const windowIcon = nativeImage.createFromPath(taskbarDetails?.appIconPath || path.join(__dirname, "../assets/paper.ico"));
  const stateFile = path.join(app.getPath("userData"), "window-state.json");
  const appSession = session.fromPartition(SESSION_PARTITION, { cache: true });
  app.on("before-quit", (event) => {
    if (allowQuit) return;
    event.preventDefault();
    if (quitFlushPending) return;
    quitFlushPending = true;
    appSession.cookies
      .flushStore()
      .catch(() => {})
      .finally(() => {
        quitFlushPending = false;
        allowQuit = true;
        app.quit();
      });
  });
  appSession.cookies.on("changed", () => {
    void appSession.cookies.flushStore().catch(() => {});
  });
  appSession.setPermissionRequestHandler(
    (_webContents, _permission, callback) => callback(false),
  );
  appSession.setPermissionCheckHandler(() => false);
  appSession.setDevicePermissionHandler(() => false);
  appSession.setDisplayMediaRequestHandler((_request, callback) =>
    callback({}),
  );
  appSession.on("select-hid-device", (event, _details, callback) => {
    event.preventDefault();
    callback("");
  });
  appSession.on("select-usb-device", (event, _details, callback) => {
    event.preventDefault();
    callback();
  });
  appSession.webRequest.onBeforeRequest(
    { urls: ["<all_urls>"] },
    (details, callback) => {
      const isSubFrame = details.resourceType === "subFrame";
      callback({
        cancel:
          isSubFrame ||
          !policy.isAllowedRequest(details.url, details.resourceType),
      });
    },
  );
  // Default TLS validation remains enabled; never override certificate trust.
  app.on(
    "certificate-error",
    (event, _contents, _url, _error, _certificate, callback) => {
      event.preventDefault();
      callback(false);
    },
  );
  app.on("login", (event, _contents, _details, _authInfo, callback) => {
    event.preventDefault();
    callback();
  });

  function saveState() {
    if (!window || window.isDestroyed()) return;
    try {
      const contents = JSON.stringify({
        bounds: window.getNormalBounds(),
        maximized: window.isMaximized(),
      });
      fs.mkdirSync(path.dirname(stateFile), { recursive: true });
      const temporary = stateFile + "." + process.pid + ".tmp";
      fs.writeFileSync(temporary, contents, { encoding: "utf8", mode: 0o600 });
      fs.renameSync(temporary, stateFile);
    } catch {
      /* Window placement must never prevent normal closing. */
    }
  }
  function scheduleSave() {
    clearTimeout(stateTimer);
    stateTimer = setTimeout(saveState, 300);
  }
  async function showStatus(reason) {
    if (!window || window.isDestroyed()) return;
    clearTimeout(loadTimer);
    loadingFailure = true;
    try {
      await window.loadFile(path.join(__dirname, "../ui/status.html"), {
        query: { reason, network: policy.channel },
      });
    } catch {
      /* The local page has no network dependency. */
    }
  }
  async function loadCloud() {
    if (!window || window.isDestroyed() || retrying) return false;
    retrying = true;
    loadingFailure = false;
    const currentAttempt = ++attempt;
    clearTimeout(loadTimer);
    loadTimer = setTimeout(() => {
      if (currentAttempt !== attempt || !window || window.isDestroyed()) return;
      window.webContents.stop();
      void showStatus("load");
    }, 30000);
    try {
      const login = await restoreAdminLogin({
        appSession, safeStorage: electron.safeStorage,
        userData: app.getPath("userData"), origin: policy.origin,
      });
      if (login.status !== "disabled") {
        try {
          fs.writeFileSync(path.join(app.getPath("userData"), "admin-login-status.json"),
            JSON.stringify({ ...login, checkedAt: new Date().toISOString() }));
        } catch { /* Diagnostics must not block the store. */ }
      }
      if (currentAttempt !== attempt || !window || window.isDestroyed() || loadingFailure) return false;
      await window.loadURL(policy.targetUrl);
      return true;
    } catch (error) {
      if (
        currentAttempt === attempt &&
        window &&
        !window.isDestroyed() &&
        !loadingFailure
      )
        await showStatus(
          classifyLoadError(error.errno, error.code || error.message),
        );
      return false;
    } finally {
      if (currentAttempt === attempt) {
        clearTimeout(loadTimer);
        retrying = false;
      }
    }
  }

  appSession.on("will-download", (event, item, sourceContents) => {
    const owner = window;
    const filename = sanitizeDownloadName(item.getFilename());
    if (
      !owner ||
      owner.isDestroyed() ||
      sourceContents !== owner.webContents ||
      !filename ||
      !policy.isTrustedDownload({
        urlChain: item.getURLChain(),
        filename,
        webContentsUrl: sourceContents.getURL(),
        initiatorOrigin:
          typeof item.getInitiatorOrigin === "function"
            ? item.getInitiatorOrigin()
            : undefined,
      })
    ) {
      event.preventDefault();
      return;
    }
    const extension = path.extname(filename).slice(1).toLowerCase();
    const chosen = dialogs.showSaveDialogSync(owner, {
      title:
        extension === "csv" ? "保存 纸间 导出记录" : "保存 纸间 恢复码",
      defaultPath: path.join(app.getPath("downloads"), filename),
      filters: [
        {
          name: extension === "csv" ? "CSV 表格" : "文本文件",
          extensions: [extension],
        },
      ],
      properties: ["showOverwriteConfirmation", "createDirectory"],
    });
    if (!chosen || path.extname(chosen).slice(1).toLowerCase() !== extension) {
      event.preventDefault();
      return;
    }
    item.setSavePath(chosen);
    item.once("done", (_event, result) => {
      if (result === "interrupted" && !owner.isDestroyed())
        dialogs.showMessageBoxSync(owner, {
          type: "warning",
          title: "下载未完成",
          buttons: ["知道了"],
          message: "文件未能完整保存，请检查网络和保存位置后重新下载。",
        });
    });
  });

  ipcMain.handle(RETRY_CHANNEL, (event) => {
    if (
      !window ||
      window.isDestroyed() ||
      event.sender !== window.webContents ||
      event.senderFrame !== window.webContents.mainFrame ||
      !policy.isStatusPage(event.senderFrame.url) ||
      retrying
    )
      return { accepted: false };
    void loadCloud();
    return { accepted: true };
  });

  function createWindow() {
    let previous = null;
    try {
      previous = JSON.parse(fs.readFileSync(stateFile, "utf8"));
    } catch {}
    const placement = restoreBounds(previous, screen.getAllDisplays());
    const primaryArea = screen.getDisplayMatching(placement).workArea;
    window = new BrowserWindow({
      title: "纸间商店",
      ...placement,
      minWidth: Math.min(900, primaryArea.width),
      minHeight: Math.min(640, primaryArea.height),
      show: false,
      backgroundColor: "#f6f1e7",
      autoHideMenuBar: true,
      icon: windowIcon,
      webPreferences: {
        session: appSession,
        preload: path.join(__dirname, "preload.cjs"),
        nodeIntegration: false,
        contextIsolation: true,
        sandbox: true,
        webSecurity: true,
        allowRunningInsecureContent: false,
        webviewTag: false,
        plugins: false,
        spellcheck: false,
        navigateOnDragDrop: false,
        devTools: !app.isPackaged,
      },
    });
    const current = window;
    if (taskbarDetails) {
      current.setIcon(windowIcon);
      current.setAppDetails(taskbarDetails);
    }
    const contents = current.webContents;
    current.removeMenu();
    if (placement.maximized) current.maximize();
    contents.setWindowOpenHandler(({url}) => {
      if (policy.isExternalLink(url)) void shell.openExternal(url).catch(() => {});
      return {action:'deny'};
    });
    contents.on("will-attach-webview", (event) => event.preventDefault());
    const blockNavigation = (event, legacyURL) => {
      const url = event.url || legacyURL;
      if (event.isMainFrame === false || !policy.isAllowedNavigation(url))
        event.preventDefault();
    };
    contents.on("will-navigate", blockNavigation);
    contents.on("will-frame-navigate", blockNavigation);
    contents.on("will-redirect", blockNavigation);
    contents.on("content-bounds-updated", (event) => event.preventDefault());
    contents.on("will-prevent-unload", (event) => {
      const choice = dialogs.showMessageBoxSync(current, {
        type: "question",
        title: "离开 纸间？",
        message: "当前页面有尚未保存的修改。",
        detail: "选择继续编辑可返回页面保存内容。",
        buttons: ["继续编辑", "放弃修改并离开"],
        defaultId: 0,
        cancelId: 0,
      });
      if (choice === 1) event.preventDefault();
      else allowQuit = false;
    });
    contents.on(
      "did-fail-load",
      (_event, code, description, url, isMainFrame) => {
        if (
          !isMainFrame ||
          code === -3 ||
          loadingFailure ||
          !policy.isTrustedRemote(url)
        )
          return;
        void showStatus(classifyLoadError(code, description));
      },
    );
    contents.on("did-navigate", (_event, url, responseCode) => {
      if (policy.isTrustedRemote(url) && responseCode >= 400)
        void showStatus("load");
    });
    contents.on("render-process-gone", () => {
      void showStatus("load");
    });
    contents.on("before-input-event", (event, input) => {
      if (input.type !== "keyDown") return;
      if (
        input.key === "F5" ||
        ((input.control || input.meta) && input.key.toLowerCase() === "r")
      ) {
        event.preventDefault();
        if (policy.isStatusPage(contents.getURL())) void loadCloud();
        else if (policy.isTrustedRemote(contents.getURL())) contents.reload();
      } else if (
        (input.control || input.meta) &&
        input.key.toLowerCase() === "w"
      ) {
        event.preventDefault();
        current.close();
      }
    });
    current.on("move", scheduleSave);
    current.on("resize", scheduleSave);
    current.on("maximize", scheduleSave);
    current.on("unmaximize", scheduleSave);
    current.on("close", saveState);
    current.on("closed", () => {
      clearTimeout(stateTimer);
      clearTimeout(loadTimer);
      if (window === current) window = null;
      attempt += 1;
      retrying = false;
      void appSession.flushStorageData();
    });
    current.once("ready-to-show", () => {
      if (config.show !== false) current.show();
    });
    void showStatus("loading").then(() => loadCloud());
    return current;
  }
  createWindow();
  app.on("activate", () => {
    if (!window) createWindow();
  });
  app.on("window-all-closed", () => {
    if (process.platform !== "darwin") app.quit();
  });
  return {
    getWindow: () => window,
    session: appSession,
    targetUrl: policy.targetUrl,
  };
}

module.exports = { startDesktop };
if (require.main === module) {
  const electron = require("electron");
  if (!require("electron-squirrel-startup")) {
    startDesktop(electron).catch(() => {
      electron.app.quit();
      process.exitCode = 1;
    });
  }
}
