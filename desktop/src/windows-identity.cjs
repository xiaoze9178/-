"use strict";
const fs = require("node:fs");
const path = require("node:path");
const { APP_USER_MODEL_ID } = require("./policy.cjs");
function windowsIdentity(app) {
  const sourceIcon = path.join(__dirname, "../assets/paper.ico");
  let iconPath = app.isPackaged ? path.join(process.resourcesPath, "paper.ico") : sourceIcon;
  if (!fs.existsSync(iconPath)) iconPath = sourceIcon;
  let launcher = process.execPath;
  const versionDirectory = path.dirname(process.execPath);
  const installRoot = path.dirname(versionDirectory);
  if (app.isPackaged && /^app-\d+\.\d+\.\d+(?:[-.].*)?$/.test(path.basename(versionDirectory)) && fs.existsSync(path.join(installRoot, "Update.exe"))) {
    const stableIcon = path.join(installRoot, "app.ico");
    try {
      const bytes = fs.readFileSync(iconPath);
      if (!fs.existsSync(stableIcon) || !fs.readFileSync(stableIcon).equals(bytes)) fs.writeFileSync(stableIcon, bytes);
      iconPath = stableIcon;
    } catch {
      // A read-only install can still use the real icon in its resources directory.
    }
    const stableLauncher = path.join(installRoot, "PaperDays.exe");
    if (fs.existsSync(stableLauncher)) launcher = stableLauncher;
  }
  return Object.freeze({
    appId: APP_USER_MODEL_ID,
    appIconPath: iconPath,
    appIconIndex: 0,
    relaunchCommand: app.isPackaged ? '\"' + launcher + '\"' : '\"' + process.execPath + '\" \"' + app.getAppPath() + '\"',
    relaunchDisplayName: "纸间商店",
  });
}
module.exports = { windowsIdentity };
