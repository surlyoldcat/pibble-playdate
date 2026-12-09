// Mock API with hard-coded data. Phase 3 replaces these with fetch() calls to API Gateway.
const HOUR = 3600 * 1000;
const iso = (hoursFromNow) => new Date(Date.now() + hoursFromNow * HOUR).toISOString();

const users = {
  u1: { userId: "u1", displayName: "Alex Rivera", level: "lead", isAdmin: false },
  u2: { userId: "u2", displayName: "Sam Chen", level: "wrangler", isAdmin: false },
  u3: { userId: "u3", displayName: "Jordan Lee", level: "wrangler", isAdmin: false },
  u4: { userId: "u4", displayName: "Priya Patel", level: "lead", isAdmin: false },
  u5: { userId: "u5", displayName: "Casey Brooks", level: "none", isAdmin: false },
  admin: { userId: "admin", displayName: "Admin", level: "none", isAdmin: true },
};

const participant = (id) => ({ userId: id, displayName: users[id].displayName, level: users[id].level });
const computeStatus = (ps) => (ps.length >= 3 && ps.some((p) => p.level === "lead") ? "confirmed" : "unconfirmed");
const seed = (e) => ({ ...e, participants: e.participants.map(participant), status: undefined });

let events = [
  { id: "e1", title: "Park Play Date", location: "Griffith Park Pony Rides", startsAt: iso(10), participants: ["u1", "u2"], notes: "Meet by the main gate." },
  { id: "e2", title: "Beach Meetup", location: "Dockweiler Beach", startsAt: iso(72), participants: ["u4", "u2", "u3"], notes: "Bring towels and water." },
  { id: "e3", title: "Dog Park Social", location: "Laurel Canyon Dog Park", startsAt: iso(150), participants: ["u2", "u3", "u5"], notes: "" },
].map(seed);
events.forEach((e) => (e.status = computeStatus(e.participants)));

const delay = (v) => new Promise((r) => setTimeout(() => r(structuredClone(v)), 120));
const find = (id) => events.find((e) => e.id === id);
const save = (e) => { e.status = computeStatus(e.participants); return delay(e); };

export const api = {
  users: () => delay(users),
  listEvents: () => delay([...events].sort((a, b) => a.startsAt.localeCompare(b.startsAt))),
  getEvent: (id) => delay(find(id)),
  createEvent(ev) {
    const e = { ...ev, id: "e" + Date.now(), participants: [] };
    events.push(e);
    return save(e);
  },
  updateEvent(id, fields) {
    const e = find(id);
    Object.assign(e, fields);
    return save(e);
  },
  deleteEvent(id) {
    events = events.filter((e) => e.id !== id);
    return delay(true);
  },
  join(id, userId) {
    if (users[userId].level === "none") return Promise.reject(new Error("403: level is none"));
    const e = find(id);
    if (!e.participants.some((p) => p.userId === userId)) e.participants.push(participant(userId));
    return save(e);
  },
  leave(id, userId) {
    const e = find(id);
    e.participants = e.participants.filter((p) => p.userId !== userId);
    return save(e);
  },
  setUserLevel(userId, level) {
    users[userId].level = level;
    const now = new Date().toISOString();
    for (const e of events.filter((e) => e.startsAt > now && e.participants.some((p) => p.userId === userId))) {
      e.participants = level === "none"
        ? e.participants.filter((p) => p.userId !== userId)
        : e.participants.map((p) => (p.userId === userId ? { ...p, level } : p));
      e.status = computeStatus(e.participants);
    }
    return delay(users[userId]);
  },
};
