import { api } from "./api.js";
import { handleRedirect, isSignedIn, login, logout } from "./auth.js";

const MIN_PARTICIPANTS = 3;
const LOCATION = "BAS"; // the only location for now
const view = document.getElementById("view");
const who = document.getElementById("who");
const errorBox = document.getElementById("error");

let users = {};
let me = null;

const byId = (list) => Object.fromEntries(list.map((u) => [u.userId, u]));

function showError(err) {
  if (err.status === 401) { signedOutView(); return; }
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

// Each navigation bumps routeSeq; a view whose data arrives after a newer navigation doesn't render.
let routeSeq = 0;

async function listView(seq = routeSeq) {
  const events = await api.listEvents();
  if (seq !== routeSeq) return;
  view.innerHTML = `
    <h1>Upcoming Play Dates</h1>
    ${me.level === "none" && !me.isAdmin ? `<p class="note">Welcome! An admin needs to approve your account before you can sign up for events.</p>` : ""}
    ${me.isAdmin ? `<p><a class="btn" href="#/new">+ New event</a> <a class="btn secondary" href="#/users">Users</a></p>` : ""}
    ${events.map((e) => `
      <a class="card" href="#/event/${e.id}">
        <h2>${esc(e.title)}</h2>
        <div>${show(e.startsAt)}</div>
        <div class="muted">${esc(e.location)} · ${e.participants.length} signed up</div>
        <div>${status(e)}${e.participants.some((p) => p.userId === me.userId) ? `<span class="badge lead">You're in</span>` : ""}</div>
      </a>`).join("") || "<p>No events yet.</p>"}`;
}

async function detailView(id, seq = routeSeq) {
  const e = await api.getEvent(id);
  if (seq !== routeSeq) return;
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
  const when = show(e.startsAt);
  on("#signup", guard(async () => {
    if (!confirm(`Sign up for "${e.title}" on ${when}?`)) return;
    await api.join(id);
    await detailView(id, seq);
  }));
  on("#leave", guard(async () => {
    if (!confirm(`Remove yourself from "${e.title}" on ${when}?`)) return;
    await api.leave(id);
    await detailView(id, seq);
  }));
  on("#delete", guard(async () => {
    if (confirm("Delete this event?")) { await api.deleteEvent(id); location.hash = "#/"; }
  }));
}

const isPending = (u) => u.level === "none" && !u.isAdmin;

async function usersView(seq = routeSeq) {
  if (!me.isAdmin) { view.innerHTML = "<p>Only admins can manage users.</p>"; return; }
  users = byId(await api.listUsers());
  if (seq !== routeSeq) return;
  const list = Object.values(users).sort((a, b) => isPending(b) - isPending(a));
  const pending = list.filter(isPending).length;
  view.innerHTML = `
    <p><a href="#/">&larr; All events</a></p>
    <h1>Users</h1>
    <p><a class="btn" href="#/add-users">+ Add users</a></p>
    ${pending ? `<p class="note">${pending} new ${pending === 1 ? "user is" : "users are"} waiting for a level. Set "wrangler" or "lead" to let them sign up for events.</p>` : ""}
    <ul class="people">
      ${list.map((u) => `
        <li class="${isPending(u) ? "pending" : ""}">
          <span>${esc(u.displayName || "(no name yet)")}${isPending(u) ? ` <span class="badge pending">Pending</span>` : ""}${u.isAdmin ? ` <span class="badge lead">Admin</span>` : ""}
            <br><span class="muted">${esc(u.email)}</span></span>
          <select data-user="${u.userId}" aria-label="Level for ${esc(u.displayName || u.email)}">
            ${["none", "wrangler", "lead"].map((l) => `<option${u.level === l ? " selected" : ""}>${l}</option>`).join("")}
          </select></li>`).join("")}
    </ul>
    <p class="note">Changing a level updates upcoming events. Setting "none" removes the user from them.</p>`;
  view.querySelectorAll("[data-user]").forEach((sel) =>
    sel.addEventListener("change", guard(async () => {
      await api.setUserLevel(sel.dataset.user, sel.value);
      me = await api.getMe();
      await usersView(seq);
    })));
}

const LEVELS = ["none", "wrangler", "lead"];
const newUserRow = () => `
  <fieldset class="new-user">
    <label>Email <input name="email" type="email" required autocomplete="off"></label>
    <label>Display name <input name="displayName" required maxlength="50" autocomplete="off"></label>
    <label>Level <select name="level">${LEVELS.map((l) => `<option${l === "wrangler" ? " selected" : ""}>${l}</option>`).join("")}</select></label>
    <p class="row-error" hidden></p>
  </fieldset>`;

function addUsersView() {
  if (!me.isAdmin) { view.innerHTML = "<p>Only admins can add users.</p>"; return; }
  view.innerHTML = `
    <p><a href="#/users">&larr; Users</a></p>
    <h1>Add users</h1>
    <p class="note">Each person gets an email from Cognito with a link to this site and a temporary password.
      They choose a new password the first time they sign in.</p>
    <form id="add-users">
      <div id="rows">${newUserRow()}</div>
      <div class="actions">
        <button id="add-row" type="button" class="secondary">+ Another person</button>
        <button type="submit">Create accounts</button>
      </div>
    </form>`;
  const rows = view.querySelector("#rows");
  view.querySelector("#add-row").addEventListener("click", () => rows.insertAdjacentHTML("beforeend", newUserRow()));
  view.querySelector("#add-users").addEventListener("submit", guard(async (ev) => {
    ev.preventDefault();
    for (const row of [...rows.querySelectorAll(".new-user")]) {
      const value = (name) => row.querySelector(`[name=${name}]`).value;
      const rowError = row.querySelector(".row-error");
      try {
        await api.createUser({ email: value("email"), displayName: value("displayName"), level: value("level") });
        row.remove();
      } catch (err) {
        if (err.status === 401) throw err;
        rowError.textContent = err.message;
        rowError.hidden = false;
      }
    }
    if (!rows.children.length) location.hash = "#/users";
  }));
}

// New events default to 10:00 AM Pacific, 3 days from today
function defaultStartsAt() {
  const day = utcIsoToPtLocal(new Date(Date.now() + 3 * 86400000).toISOString()).slice(0, 10);
  return ptToUtcIso(`${day}T10:00`);
}

async function formView(id, seq = routeSeq) {
  if (!me.isAdmin) { view.innerHTML = "<p>Only admins can create or edit events.</p>"; return; }
  const e = id ? await api.getEvent(id) : { title: "", notes: "", startsAt: defaultStartsAt() };
  if (seq !== routeSeq) return;
  if (!e) { view.innerHTML = "<p>Event not found.</p>"; return; }
  view.innerHTML = `
    <p><a href="#/">&larr; All events</a></p>
    <h1>${id ? "Edit" : "New"} event</h1>
    <form>
      <label>Title <input name="title" required value="${esc(e.title)}"></label>
      <label>Date &amp; time (Pacific) <input name="when" type="datetime-local" required value="${utcIsoToPtLocal(e.startsAt)}"></label>
      <label>Location <input name="location" readonly value="${LOCATION}"></label>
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
  routeSeq++;
  const [, page, id] = location.hash.split("/");
  if (page === "event") return detailView(id);
  if (page === "new") return formView();
  if (page === "edit") return formView(id);
  if (page === "users") return usersView();
  if (page === "add-users") return addUsersView();
  return listView();
});

function signedOutView() {
  who.hidden = true;
  view.innerHTML = `
    <h1>Welcome</h1>
    <p>Sign in to see and sign up for play dates. If an admin added you, sign in with the temporary password from your email.</p>
    <div class="actions">
      <button id="sign-in">Sign in</button>
    </div>`;
  view.querySelector("#sign-in").addEventListener("click", guard(() => login()));
}

function displayNameView() {
  view.innerHTML = `
    <h1>Choose a display name</h1>
    <p>This is how you'll appear to other people on event sign-up lists.</p>
    <form>
      <label>Display name <input name="displayName" required maxlength="50" value="${esc(me.displayName)}"></label>
      <button type="submit">Save</button>
    </form>`;
  view.querySelector("form").addEventListener("submit", guard(async (ev) => {
    ev.preventDefault();
    me = await api.updateMe(new FormData(ev.target).get("displayName"));
    start();
  }));
}

function start() {
  if (!me.displayName) return displayNameView();
  document.getElementById("who-name").textContent = me.displayName;
  who.hidden = false;
  route();
}

const init = guard(async () => {
  document.getElementById("logout").addEventListener("click", logout);
  window.addEventListener("hashchange", () => { if (me?.displayName) route(); });
  await handleRedirect().catch((err) => showError(err));
  if (!isSignedIn()) return signedOutView();
  me = await api.getMe();
  start();
});
init();
