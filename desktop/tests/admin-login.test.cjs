"use strict";
const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs/promises");
const path = require("node:path");
const { CREDENTIAL_FILE, restoreAdminLogin } = require("../src/admin-login.cjs");
const origin = "https://paper.xiaozecarlog.cn";
const credentials = { version: 1, origin, email: "admin@fixture.test", password: "FixtureOnly123!" };
const admin = { role: "admin", email: credentials.email };
async function setup(t, value = credentials) {
  const root = path.join(__dirname, "../.test-output");
  await fs.mkdir(root, { recursive: true });
  const userData = await fs.mkdtemp(path.join(root, "admin-unit-"));
  t.after(() => fs.rm(userData, { recursive: true, force: true }));
  if (value) await fs.writeFile(path.join(userData, CREDENTIAL_FILE), "fixture ciphertext");
  const calls = [];
  let flushed = false;
  const replies = [{ user: null, csrf: "fixture-csrf" }, { user: admin }];
  const options = { userData, origin,
    safeStorage: { isAsyncEncryptionAvailable: async () => true,
      decryptStringAsync: async () => ({ result: JSON.stringify(value) }) },
    appSession: { fetch: async (url, init) => {
      calls.push({ url, init });
      return { ok: true, json: async () => replies.shift() };
    }, cookies: { flushStore: async () => { flushed = true; } } },
  };
  return { options, calls, replies, get flushed() { return flushed; } };
}
test("unconfigured installations do not access the account", async (t) => {
  const s = await setup(t, null);
  assert.equal((await restoreAdminLogin(s.options)).status, "disabled");
  assert.equal(s.calls.length, 0);
});
test("expired sessions restore the configured administrator with CSRF and the window cookie jar", async (t) => {
  const s = await setup(t);
  assert.equal((await restoreAdminLogin(s.options)).status, "restored");
  assert.equal(s.flushed, true);
  assert.deepEqual(s.calls.map((c) => c.url), [origin + "/api/session", origin + "/api/auth/login"]);
  for (const { init } of s.calls) { assert.equal(init.redirect, "error"); assert.equal(init.credentials, "include"); }
  assert.equal(s.calls[1].init.headers["X-CSRF-Token"], "fixture-csrf");
  assert.deepEqual(JSON.parse(s.calls[1].init.body), { email: credentials.email, password: credentials.password });
});
test("valid administrator sessions do not resubmit the password", async (t) => {
  const s = await setup(t); s.replies[0] = { user: admin };
  assert.equal((await restoreAdminLogin(s.options)).status, "already-admin");
  assert.equal(s.calls.length, 1);
});
test("credentials cannot be sent to a different origin", async (t) => {
  const s = await setup(t, { ...credentials, origin: "https://elsewhere.test" });
  assert.equal((await restoreAdminLogin(s.options)).status, "configuration-unavailable");
  assert.equal(s.calls.length, 0);
});
test("encryption failures never fall back to plaintext", async (t) => {
  const s = await setup(t); s.options.safeStorage.isAsyncEncryptionAvailable = async () => false;
  assert.equal((await restoreAdminLogin(s.options)).status, "encryption-unavailable");
  assert.equal(s.calls.length, 0);
});
test("a customer response is not accepted as administrator login", async (t) => {
  const s = await setup(t); s.replies[1] = { user: { ...admin, role: "customer" } };
  assert.equal((await restoreAdminLogin(s.options)).status, "credentials-rejected");
  assert.equal(s.flushed, false);
});
test("a failed login or network never logs secrets or repeatedly retries", async (t) => {
  const s = await setup(t); s.options.appSession.fetch = async () => { throw new Error(credentials.password); };
  const result = await restoreAdminLogin(s.options);
  assert.deepEqual(result, { status: "connection-unavailable" });
  assert.equal(JSON.stringify(result).includes(credentials.password), false);
});
