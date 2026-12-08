import { api } from "./api.js";

const MIN_VOLUNTEERS = 3;
const LEAVE_CUTOFF_HOURS = 24;
const view = document.getElementById("view");
const select = document.getElementById("user-select");

let users = {};
let me = null;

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
  const leads = e.participants.filter((id) => users[id]?.isLead).length;
  const ok = e.participants.length >= MIN_VOLUNTEERS && leads >= 1;
  const missing = [];
  if (e.participants.length < MIN_VOLUNTEERS) missing.push(`needs ${MIN_VOLUNTEERS - e.participants.length} more`);
  if (leads < 1) missing.push("needs a lead");
  return ok
    ? `<span class="badge ok">Confirmed</span>`
    : `<span class="badge warn">${missing.join(", ")}</span>`;
}

async function listView() {
  const events = await api.listEvents();
  view.innerHTML = `
    <h1>Upcoming Play Dates</h1>
    ${me.isLead ? `<p><a class="btn" href="#/new">+ New event</a></p>` : ""}
    ${events.map((e) => `
      <a class="card" href="#/event/${e.id}">
        <h2>${esc(e.title)}</h2>
        <div>${show(e.startsAt)}</div>
        <div class="muted">${esc(e.location)} · ${e.participants.length} signed up</div>
        <div>${status(e)}${e.participants.includes(me.id) ? `<span class="badge lead">You're in</span>` : ""}</div>
      </a>`).join("") || "<p>No events yet.</p>"}`;
}

async function detailView(id) {
  const e = await api.getEvent(id);
  if (!e) { view.innerHTML = "<p>Event not found.</p>"; return; }
  const joined = e.participants.includes(me.id);
  const hoursAway = (new Date(e.startsAt) - Date.now()) / 3600000;
  const canLeave = hoursAway > LEAVE_CUTOFF_HOURS;
  const lead = users[e.createdBy];

  let action = "";
  if (me.id === "admin") action = `<p class="note">The admin can't sign up for events.</p>`;
  else if (!joined) action = `<button id="signup">Sign me up</button>`;
  else if (canLeave) action = `<button id="leave" class="secondary">Remove me</button>`;
  else action = `<p class="note">Less than 24h away. Contact ${esc(lead?.name)} to be removed.</p>`;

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
        <li><span>${esc(users[p].name)} ${users[p].isLead ? `<span class="badge lead">Lead</span>` : ""}</span>
        ${me.isLead ? `<button class="small secondary" data-remove="${p}">Remove</button>` : ""}</li>`).join("")}
    </ul>
    ${me.isLead ? `<div class="actions"><a class="btn secondary" href="#/edit/${e.id}">Edit</a><button class="danger" id="delete">Delete event</button></div>` : ""}`;

  const on = (sel, fn) => view.querySelector(sel)?.addEventListener("click", fn);
  on("#signup", async () => { await api.signup(id, me.id); detailView(id); });
  on("#leave", async () => { await api.leave(id, me.id); detailView(id); });
  on("#delete", async () => {
    if (confirm("Delete this event?")) { await api.deleteEvent(id); location.hash = "#/"; }
  });
  view.querySelectorAll("[data-remove]").forEach((b) =>
    b.addEventListener("click", async () => { await api.leave(id, b.dataset.remove); detailView(id); }));
}

async function formView(id) {
  if (!me.isLead) { view.innerHTML = "<p>Only leads can create or edit events.</p>"; return; }
  const e = id ? await api.getEvent(id) : { title: "", location: "", notes: "", startsAt: new Date(Date.now() + 7 * 86400000).toISOString() };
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
  view.querySelector("form").addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const f = new FormData(ev.target);
    const fields = { title: f.get("title"), location: f.get("location"), notes: f.get("notes"), startsAt: ptToUtcIso(f.get("when")) };
    const saved = id ? await api.updateEvent(id, fields) : await api.createEvent(fields, me.id);
    location.hash = `#/event/${saved.id}`;
  });
}

function route() {
  const [, page, id] = location.hash.split("/");
  if (page === "event") return detailView(id);
  if (page === "new") return formView();
  if (page === "edit") return formView(id);
  return listView();
}

async function init() {
  users = await api.users();
  users.admin = { id: "admin", name: "Admin", isLead: false };
  select.innerHTML = Object.values(users).map((u) => `<option value="${u.id}">${esc(u.name)}${u.id === "admin" ? " (admin)" : u.isLead ? " (lead)" : ""}</option>`).join("");
  me = users.u2;
  select.value = me.id;
  select.addEventListener("change", () => { me = users[select.value]; route(); });
  window.addEventListener("hashchange", route);
  route();
}
init();
