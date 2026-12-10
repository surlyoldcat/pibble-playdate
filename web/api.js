import { API_URL } from "./config.js";

let callerId = null;
export const setCaller = (userId) => { callerId = userId; };

export class ApiError extends Error {
  constructor(status, message) {
    super(message);
    this.status = status;
  }
}

async function request(method, path, body) {
  const headers = {};
  if (callerId) headers["X-User-Id"] = callerId;
  if (body !== undefined) headers["Content-Type"] = "application/json";
  let res;
  try {
    res = await fetch(API_URL + path, { method, headers, body: body === undefined ? undefined : JSON.stringify(body) });
  } catch (err) {
    throw new ApiError(0, "Network error: " + err.message);
  }
  const text = await res.text();
  let data = null;
  try { data = text ? JSON.parse(text) : null; } catch { /* non-JSON body */ }
  if (!res.ok) throw new ApiError(res.status, data?.message ?? res.statusText);
  return data;
}

const orNull = (promise) => promise.catch((err) => {
  if (err.status === 404) return null;
  throw err;
});

export const api = {
  listUsers: () => request("GET", "/users"),
  getMe: () => request("GET", "/users/me"),
  setUserLevel: (userId, level) => request("PUT", `/users/${encodeURIComponent(userId)}/level`, { level }),
  listEvents: () => request("GET", "/events"),
  getEvent: (id) => orNull(request("GET", `/events/${encodeURIComponent(id)}`)),
  createEvent: (fields) => request("POST", "/events", fields),
  updateEvent: (id, fields) => request("PUT", `/events/${encodeURIComponent(id)}`, fields),
  deleteEvent: (id) => request("DELETE", `/events/${encodeURIComponent(id)}`),
  join: (id) => request("PUT", `/events/${encodeURIComponent(id)}/participants/me`),
  leave: (id) => request("DELETE", `/events/${encodeURIComponent(id)}/participants/me`),
};
