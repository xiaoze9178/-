"use strict";
const fs = require("node:fs");
const path = require("node:path");
const http = require("node:http");
const assert = require("node:assert/strict");
const electron = require("electron");
const { app, safeStorage, session } = electron;
const { startDesktop } = require("../src/main.cjs");
const { SESSION_PARTITION } = require("../src/policy.cjs");
const { CREDENTIAL_FILE } = require("../src/admin-login.cjs");
const folder = path.resolve(__dirname, "../.test-output");
const phase = process.argv.at(-1);
const profile = path.join(folder, "admin-runtime-profile");
fs.mkdirSync(profile, { recursive: true });
app.setPath("userData", profile);
const email = "admin@fixture.test", password = "FixtureOnly123!";
const admin = { name: "Fixture administrator", email, role: "admin" };
let logins = 0, server;
const delay = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
async function waitFor(check) {
  for (let i = 0; i < 150; i++) { if (await check()) return; await delay(100); }
  throw new Error("Administrator fixture did not render");
}
(async () => {
  await app.whenReady();
  let port = phase === "seed" ? 0 : JSON.parse(fs.readFileSync(path.join(folder, "admin-runtime-port.json"))).port;
  server = http.createServer(async (req, res) => {
    const cookie = req.headers.cookie || "";
    if (req.url === "/api/session") {
      res.setHeader("Content-Type", "application/json");
      if (!cookie.includes("fixture-csrf=ok")) res.setHeader("Set-Cookie", "fixture-csrf=ok; Path=/; HttpOnly; Max-Age=600; SameSite=Lax");
      res.end(JSON.stringify({ user: cookie.includes("fixture-admin=ok") ? admin : null, csrf: "fixture-token" }));
    } else if (req.url === "/api/auth/login") {
      let body = ""; for await (const chunk of req) body += chunk;
      const fields = JSON.parse(body);
      const valid = req.method === "POST" && cookie.includes("fixture-csrf=ok") &&
        req.headers["x-csrf-token"] === "fixture-token" && fields.email === email && fields.password === password;
      res.statusCode = valid ? 200 : 403;
      res.setHeader("Content-Type", "application/json");
      if (valid) { logins++; res.setHeader("Set-Cookie", "fixture-admin=ok; Path=/; HttpOnly; Max-Age=600; SameSite=Lax"); }
      res.end(JSON.stringify({ user: valid ? admin : null }));
    } else {
      res.setHeader("Content-Type", "text/html; charset=utf-8");
      res.end("<!doctype html><title>Administrator fixture</title><h1 id='role'>" +
        (cookie.includes("fixture-admin=ok") ? "admin" : "guest") + "</h1>");
    }
  });
  await new Promise((resolve) => server.listen(port, "127.0.0.1", resolve));
  port = server.address().port;
  const origin = `http://127.0.0.1:${port}`;
  const jar = session.fromPartition(SESSION_PARTITION);
  if (phase === "seed") {
    await jar.clearStorageData({ storages: ["cookies"] });
    assert.equal(await safeStorage.isAsyncEncryptionAvailable(), true);
    const bytes = await safeStorage.encryptStringAsync(JSON.stringify({ version: 1, origin, email, password }));
    assert.ok(!bytes.includes(Buffer.from(password)));
    fs.writeFileSync(path.join(profile, CREDENTIAL_FILE), bytes);
    fs.writeFileSync(path.join(folder, "admin-runtime-port.json"), JSON.stringify({ port }));
  } else if (phase === "expired") {
    await jar.cookies.remove(origin, "fixture-admin");
    await jar.cookies.flushStore();
  }
  const started = await startDesktop(electron, { testUrl: origin + "/", show: false });
  const window = started.getWindow();
  await waitFor(async () => window.webContents.getURL() === origin + "/" &&
    await window.webContents.executeJavaScript("document.querySelector('#role')?.textContent === 'admin'"));
  const status = JSON.parse(fs.readFileSync(path.join(profile, "admin-login-status.json")));
  assert.equal(status.status, phase === "persisted" ? "already-admin" : "restored");
  assert.equal(logins, phase === "persisted" ? 0 : 1);
  const remote = await window.webContents.executeJavaScript("({require:typeof require,bridge:typeof window.paperDesktop})");
  assert.deepEqual(remote, { require: "undefined", bridge: "undefined" });
  fs.writeFileSync(path.join(folder, `admin-runtime-${phase}.json`), JSON.stringify({
    passed: true, phase, encryptedCredential: true, status: status.status,
    loginRequests: logins, remoteHasNoNativeBridge: true,
  }, null, 2));
  await new Promise((resolve) => server.close(resolve));
  window.close();
})().catch((error) => {
  fs.writeFileSync(path.join(folder, `admin-runtime-${phase}.json`), JSON.stringify({ passed: false, error: String(error.stack) }));
  app.exit(1);
});
