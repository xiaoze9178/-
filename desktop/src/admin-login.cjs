"use strict";
const fs = require("node:fs/promises");
const path = require("node:path");
const { FIXED_CLOUD_URL } = require("./policy.cjs");

const CREDENTIAL_FILE = "admin-login.enc";

function validateCredentials(value, origin = new URL(FIXED_CLOUD_URL).origin) {
  if (
    !value || value.version !== 1 || value.origin !== origin ||
    typeof value.email !== "string" || !value.email.includes("@") ||
    value.email.length > 190 || typeof value.password !== "string" ||
    !value.password.length || value.password.length > 128
  ) throw new Error("Invalid local administrator configuration");
  return value;
}

async function restoreAdminLogin({ appSession, safeStorage, userData, origin }) {
  let encrypted;
  try {
    encrypted = await fs.readFile(path.join(userData, CREDENTIAL_FILE));
  } catch (error) {
    if (error.code === "ENOENT") return { status: "disabled" };
    return { status: "configuration-unavailable" };
  }
  let credentials;
  try {
    if (!(await safeStorage.isAsyncEncryptionAvailable()))
      return { status: "encryption-unavailable" };
    const decrypted = await safeStorage.decryptStringAsync(encrypted);
    credentials = validateCredentials(JSON.parse(decrypted.result), origin);
  } catch {
    return { status: "configuration-unavailable" };
  }
  // Use the same Chromium cookie jar as the window, never a renderer bridge.
  // Refuse redirects so a login body cannot be sent to another destination.
  async function request(endpoint, init = {}) {
    const response = await appSession.fetch(new URL(endpoint, origin).href, {
      credentials: "include", redirect: "error", cache: "no-store",
      signal: AbortSignal.timeout(8000), ...init,
    });
    if (!response.ok) return null;
    return response.json();
  }
  const expectedAdmin = (value) => value?.user?.role === "admin" &&
    value.user.email?.toLowerCase() === credentials.email.toLowerCase();
  try {
    const current = await request("/api/session");
    if (!current) return { status: "session-unavailable" };
    if (expectedAdmin(current)) return { status: "already-admin" };
    if (typeof current.csrf !== "string" || !current.csrf)
      return { status: "session-unavailable" };
    const loggedIn = await request("/api/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-CSRF-Token": current.csrf },
      body: JSON.stringify({ email: credentials.email, password: credentials.password }),
    });
    if (!expectedAdmin(loggedIn)) return { status: "credentials-rejected" };
    await appSession.cookies.flushStore();
    return { status: "restored" };
  } catch {
    return { status: "connection-unavailable" };
  }
}

module.exports = { CREDENTIAL_FILE, validateCredentials, restoreAdminLogin };
