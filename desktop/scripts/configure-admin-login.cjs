"use strict";
// Run with the development Electron binary as the actual Windows user.
// Neither this utility nor the distributable contains an administrator password.
const fs = require("node:fs/promises");
const path = require("node:path");
const { app, safeStorage } = require("electron");
const { CREDENTIAL_FILE, validateCredentials } = require("../src/admin-login.cjs");
const { FIXED_CLOUD_URL } = require("../src/policy.cjs");
const args = process.argv.slice(2);
function option(name) { const i = args.indexOf(name); return i >= 0 ? args[i + 1] : null; }
const profile = option("--profile");
if (!profile || !path.isAbsolute(profile) || process.platform !== "win32" ||
    /CodexSandbox/i.test(process.env.USERNAME || "")) {
  console.error("An absolute profile path and the actual Windows user are required.");
  app.exit(1);
} else {
  app.setPath("userData", profile);
  app.whenReady().then(async () => {
    const target = path.join(profile, CREDENTIAL_FILE);
    if (args.includes("--disable")) {
      await fs.rename(target, target + ".disabled");
      console.log(JSON.stringify({ enabled: false }));
      return;
    }
    const source = option("--credentials");
    if (!source || !path.isAbsolute(source)) throw new Error("Credentials file required");
    const access = JSON.parse((await fs.readFile(source, "utf8")).replace(/^\uFEFF/, ""));
    const credentials = validateCredentials({ version: 1,
      origin: new URL(access.url).origin, email: access.admin_email,
      password: access.admin_password,
    }, new URL(FIXED_CLOUD_URL).origin);
    if (!(await safeStorage.isAsyncEncryptionAvailable())) throw new Error("Encryption unavailable");
    const bytes = await safeStorage.encryptStringAsync(JSON.stringify(credentials));
    const decoded = await safeStorage.decryptStringAsync(bytes);
    if (decoded.result !== JSON.stringify(credentials)) throw new Error("Encryption verification failed");
    await fs.mkdir(profile, { recursive: true });
    try { await fs.copyFile(target, target + ".previous"); }
    catch (error) { if (error.code !== "ENOENT") throw error; }
    await fs.writeFile(target + ".tmp", bytes, { mode: 0o600 });
    await fs.rename(target + ".tmp", target);
    console.log(JSON.stringify({ enabled: true, encrypted: true, roundTripVerified: true }));
  }).then(() => app.quit()).catch(() => {
    // No exception, decrypted data or credentials are written to output.
    console.error("Local administrator login configuration failed.");
    app.exit(1);
  });
}
