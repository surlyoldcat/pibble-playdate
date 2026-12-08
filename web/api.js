// Mock API with hard-coded data. Phase 3 replaces these with fetch() calls to API Gateway.
const HOUR = 3600 * 1000;
const iso = (hoursFromNow) => new Date(Date.now() + hoursFromNow * HOUR).toISOString();

const users = {
  u1: { id: "u1", name: "Alex Rivera", isLead: true },
  u2: { id: "u2", name: "Sam Chen", isLead: false },
  u3: { id: "u3", name: "Jordan Lee", isLead: false },
  u4: { id: "u4", name: "Priya Patel", isLead: true },
  u5: { id: "u5", name: "Casey Brooks", isLead: false },
};

let events = [
  { id: "e1", title: "Park Play Date", location: "Griffith Park Pony Rides", startsAt: iso(10), createdBy: "u1", participants: ["u1", "u2"], notes: "Meet by the main gate." },
  { id: "e2", title: "Beach Meetup", location: "Dockweiler Beach", startsAt: iso(72), createdBy: "u4", participants: ["u4", "u2", "u3", "u5"], notes: "Bring towels and water." },
  { id: "e3", title: "Dog Park Social", location: "Laurel Canyon Dog Park", startsAt: iso(150), createdBy: "u1", participants: ["u1", "u3", "u5"], notes: "" },
];

const delay = (v) => new Promise((r) => setTimeout(() => r(structuredClone(v)), 120));
const find = (id) => events.find((e) => e.id === id);

export const api = {
  users: () => delay(users),
  listEvents: () => delay([...events].sort((a, b) => a.startsAt.localeCompare(b.startsAt))),
  getEvent: (id) => delay(find(id)),
  createEvent(ev, leadId) {
    const e = { ...ev, id: "e" + Date.now(), createdBy: leadId, participants: [leadId] };
    events.push(e);
    return delay(e);
  },
  updateEvent(id, fields) {
    Object.assign(find(id), fields);
    return delay(find(id));
  },
  deleteEvent(id) {
    events = events.filter((e) => e.id !== id);
    return delay(true);
  },
  signup(id, userId) {
    const e = find(id);
    if (!e.participants.includes(userId)) e.participants.push(userId);
    return delay(e);
  },
  leave(id, userId) {
    const e = find(id);
    e.participants = e.participants.filter((p) => p !== userId);
    return delay(e);
  },
};
