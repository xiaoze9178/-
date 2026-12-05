"use strict";
const { contextBridge, ipcRenderer } = require("electron");

// Cloud documents receive no native bridge. The main process separately checks
// the exact built-in status-page URL and frame identity for every invocation.
if (
  window.location.protocol === "file:" &&
  window.top === window &&
  /\/ui\/status\.html$/.test(new URL(window.location.href).pathname)
) {
  contextBridge.exposeInMainWorld(
    "paperDesktop",
    Object.freeze({
      retry: () => ipcRenderer.invoke("paper-cloud:retry"),
    }),
  );
}
