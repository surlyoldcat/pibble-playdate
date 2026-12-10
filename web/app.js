import { api, setCaller } from "./api.js";

const MIN_PARTICIPANTS = 3;
const view = document.getElementById("view");
const select = document.getElementById("user-select");
const errorBox = document.getElementById("error");

let users = {};
let me = null;

const byId = (list) => Object.fromEntries(list.map((u) => [u.userId, u]));

function showError(err) {
  errorBox.textContent = err.status === 403 ? `Not allowed: ${err.message}` : err.message || String(err);
  errorBox.hidden = false;
}
const clearError = () => { errorBox.hidden = true; };
const guard = (fn) => async (...args) => {
  clearError();
  try { await fn(...args); } catch (err) { showError(err); }
};

const fmt = new Intl.DateTimeFormat("en-US", {
  timeZone: "America/Los_Angeles",
  dateStyle: "medium",
  timeStyle: "short",
});
const show = (iso) => fmt.format(new Date(iso)) + " PT";
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);

// <input type="datetime-local"> values are interpreted as Pacific time
function ptToUtcIso(local) {
  const asUtc = new Date(local + ":00Z");
  const ptWall = new Date(utcIsoToPtLocal(asUtc.toISOString()) + ":00Z");
  return new Date(asUtc.getTime() + (asUtc - ptWall)).toISOString();
}
function utcIsoToPtLocal(iso) {
  const p = Object.fromEntries(
    new Intl.DateTimeFormat("en-CA", { timeZone: "America/Los_Angeles", hourCycle: "h23", year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit" })
      .formatToParts(new Date(iso)).map((x) => [x.type, x.value])
  );
  return `${p.year}-${p.month}-${p.day}T${p.hour}:${p.minute}`;
}

function status(e) {
  if (e.status === "confirmed") return `<span class="badge ok">Confirmed</span>`;
  const leads = e.participants.filter((p) => p.level === "lead").length;
  const missing = [];
  if (e.participants.length < MIN_PARTICIPANTS) missing.push(`needs ${MIN_PARTICIPANTS - e.participants.length} more`);
  if (leads < 1) missing.push("needs a lead");
  return `<span class="badge warn">${missing.join(", ")}</span>`;
}

async function listView() {
  const events = await api.listEvents();
  view.innerHTML = `
    <h1>Upcoming Play Dates</h1>
    ${me.isAdmin ? `<p><a class="btn" href="#/new">+ New event</a> <a class="btn secondary" href="#/users">Manage levels</a></p>` : ""}
    ${events.map((e) => `
      <a class="card" href="#/event/${e.id}">
        <h2>${esc(e.title)}</h2>
        <div>${show(e.startsAt)}</div>
        <div class="muted">${esc(e.location)} · ${e.participants.length} signed up</div>
        <div>${status(e)}${e.participants.some((p) => p.userId === me.userId) ? `<span class="badge lead">You're in</span>` : ""}</div>
      </a>`).join("") || "<p>No events yet.</p>"}`;
}

async function detailView(id) {
  const e = await api.getEvent(id);
  if (!e) { view.innerHTML = "<p>Event not found.</p>"; return; }
  const joined = e.participants.some((p) => p.userId === me.userId);

  let action = "";
  if (joined) action = `<button id="leave" class="secondary">Remove me</button>`;
  else if (me.level === "none") action = `<p class="note">You haven't been approved to sign up for events. Ask an admin.</p>`;
  else action = `<button id="signup">Sign me up</button>`;

  view.innerHTML = `
    <p><a href="#/">&larr; All events</a></p>
    <h1>${esc(e.title)}</h1>
    <div>${show(e.startsAt)}</div>
    <div class="muted">${esc(e.location)}</div>
    <p>${status(e)}</p>
    ${e.notes ? `<p>${esc(e.notes)}</p>` : ""}
    <div class="actions">${action}</div>
    <h2>Signed up (${e.participants.length})</h2>
    <ul class="people">
      ${e.participants.map((p) => `
        <li><span>${esc(p.displayName)} ${p.level === "lead" ? `<span class="badge lead">Lead</span>` : ""}</span></li>`).join("")}
    </ul>
    ${me.isAdmin ? `<div class="actions"><a class="btn secondary" href="#/edit/${e.id}">Edit</a><button class="danger" id="delete">Delete event</button></div>` : ""}`;

  const on = (sel, fn) => view.querySelector(sel)?.addEventListener("click", fn);
  on("#signup", guard(async () => { await api.join(id); await detailView(id); }));
  on("#leave", guard(async () => { await api.leave(id); await detailView(id); }));
  on("#delete", guard(async () => {
    if (confirm("Delete this event?")) { await api.deleteEvent(id); location.hash = "#/"; }
  }));
}

async function usersView() {
  if (!me.isAdmin) { view.innerHTML = "<p>Only admins can manage levels.</p>"; return; }
  users = byId(await api.listUsers());
  view.innerHTML = `
    <p><a href="#/">&larr; All events</a></p>
    <h1>Manage levels</h1>
    <ul class="people">
      ${Object.values(users).map((u) => `
        <li><span>${esc(u.displayName)}</span>
        <select data-user="${u.userId}">
          ${["none", "wrangler", "lead"].map((l) => `<option${u.level === l ? " selected" : ""}>${l}</option>`).join("")}
        </select></li>`).join("")}
    </ul>
    <p class="note">Changing a level updates upcoming events. Setting "none" removes the user from them.</p>`;
  view.querySelectorAll("[data-user]").forEach((sel) =>
    sel.addEventListener("change", guard(async () => {
      await api.setUserLevel(sel.dataset.user, sel.value);
      users = byId(await api.listUsers());
      me = await api.getMe();
      select.innerHTML = userOptions();
      select.value = me.userId;
    })));
}

async function formView(id) {
  if (!me.isAdmin) { view.innerHTML = "<p>Only admins can create or edit events.</p>"; return; }
  const e = id ? await api.getEvent(id) : { title: "", location: "", notes: "", startsAt: new Date(Date.now() + 7 * 86400000).toISOString() };
  if (!e) { view.innerHTML = "<p>Event not found.</p>"; return; }
  view.innerHTML = `
    <p><a href="#/">&larr; All events</a></p>
    <h1>${id ? "Edit" : "New"} event</h1>
    <form>
      <label>Title <input name="title" required value="${esc(e.title)}"></label>
      <label>Date &amp; time (Pacific) <input name="when" type="datetime-local" required value="${utcIsoToPtLocal(e.startsAt)}"></label>
      <label>Location <input name="location" required value="${esc(e.location)}"></label>
      <label>Notes <textarea name="notes" rows="3">${esc(e.notes)}</textarea></label>
      <button type="submit">Save</button>
    </form>`;
  view.querySelector("form").addEventListener("submit", guard(async (ev) => {
    ev.preventDefault();
    const f = new FormData(ev.target);
    const fields = { title: f.get("title"), location: f.get("location"), notes: f.get("notes"), startsAt: ptToUtcIso(f.get("when")) };
    const saved = id ? await api.updateEvent(id, fields) : await api.createEvent(fields);
    location.hash = `#/event/${saved.id}`;
  }));
}

const route = guard(async () => {
  const [, page, id] = location.hash.split("/");
  if (page === "event") return detailView(id);
  if (page === "new") return formView();
  if (page === "edit") return formView(id);
  if (page === "users") return usersView();
  return listView();
});

const userOptions = () => Object.values(users).map((u) =>
  `<option value="${u.userId}">${esc(u.displayName)}${u.isAdmin ? " (admin)" : ""}${u.level !== "none" ? ` (${u.level})` : ""}</option>`).join("");

// Testing aid until Phase 4 auth: load users as admin, then act as whichever user is selected.
const init = guard(async () => {
  setCaller("admin");
  users = byId(await api.listUsers());
  select.innerHTML = userOptions();
  const first = Object.values(users).find((u) => !u.isAdmin && u.level !== "none") ?? users.admin;
  select.value = first.userId;
  setCaller(first.userId);
  me = await api.getMe();
  select.addEventListener("change", guard(async () => {
    setCaller(select.value);
    me = await api.getMe();
    route();
  }));
  window.addEventListener("hashchange", route);
  route();
});
init();
