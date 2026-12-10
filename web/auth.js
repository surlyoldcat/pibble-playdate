import { COGNITO_DOMAIN, CLIENT_ID } from "./config.js";

const TOKENS_KEY = "playdate.tokens";
const PENDING_KEY = "playdate.pendingLogin";
const redirectUri = () => location.origin + "/";

const b64url = (bytes) => btoa(String.fromCharCode(...new Uint8Array(bytes)))
  .replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
const randomString = () => b64url(crypto.getRandomValues(new Uint8Array(32)));

const loadTokens = () => JSON.parse(localStorage.getItem(TOKENS_KEY) || "null");
const saveTokens = (t) => localStorage.setItem(TOKENS_KEY, JSON.stringify(t));
export const clearTokens = () => localStorage.removeItem(TOKENS_KEY);
export const isSignedIn = () => loadTokens() !== null;

// page is "login" or "signup" (Cognito hosted UI endpoints)
export async function login(page = "login") {
  const verifier = randomString();
  const state = randomString();
  const challenge = b64url(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(verifier)));
  sessionStorage.setItem(PENDING_KEY, JSON.stringify({ verifier, state, hash: location.hash }));
  const params = new URLSearchParams({
    response_type: "code",
    client_id: CLIENT_ID,
    redirect_uri: redirectUri(),
    scope: "openid email profile",
    code_challenge_method: "S256",
    code_challenge: challenge,
    state,
  });
  location.assign(`${COGNITO_DOMAIN}/${page}?${params}`);
}

export function logout() {
  clearTokens();
  const params = new URLSearchParams({ client_id: CLIENT_ID, logout_uri: redirectUri() });
  location.assign(`${COGNITO_DOMAIN}/logout?${params}`);
}

async function tokenRequest(fields) {
  const res = await fetch(`${COGNITO_DOMAIN}/oauth2/token`, {
    method: "POST",
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
    body: new URLSearchParams({ client_id: CLIENT_ID, ...fields }),
  });
  if (!res.ok) throw new Error(`Sign-in failed (${res.status})`);
  const data = await res.json();
  return { idToken: data.id_token, refreshToken: data.refresh_token, expiresAt: Date.now() + data.expires_in * 1000 };
}

// Finishes a login redirect (?code=...&state=...). Returns true if one was handled.
export async function handleRedirect() {
  const params = new URLSearchParams(location.search);
  if (!params.has("code") && !params.has("error")) return false;
  const pending = JSON.parse(sessionStorage.getItem(PENDING_KEY) || "null");
  sessionStorage.removeItem(PENDING_KEY);
  history.replaceState(null, "", location.pathname + (pending?.hash || ""));
  if (params.has("error")) throw new Error(params.get("error_description") || params.get("error"));
  if (!pending || params.get("state") !== pending.state) throw new Error("Sign-in failed (state mismatch). Please try again.");
  saveTokens(await tokenRequest({
    grant_type: "authorization_code",
    code: params.get("code"),
    redirect_uri: redirectUri(),
    code_verifier: pending.verifier,
  }));
  return true;
}

let refreshing = null;

// Returns a valid ID token, refreshing it if needed, or null if the user must sign in again.
export async function getIdToken() {
  const tokens = loadTokens();
  if (!tokens) return null;
  if (tokens.expiresAt - Date.now() > 60_000) return tokens.idToken;
  refreshing ??= tokenRequest({ grant_type: "refresh_token", refresh_token: tokens.refreshToken })
    .then((fresh) => {
      saveTokens({ ...fresh, refreshToken: tokens.refreshToken });
      return fresh.idToken;
    })
    .catch(() => { clearTokens(); return null; })
    .finally(() => { refreshing = null; });
  return refreshing;
}
