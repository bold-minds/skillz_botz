// A stand-in for claude.ai's db, as its guide describes it: update merges into the document and needs it to exist, set
// replaces it, and each one takes time. It is kept in the browser at `db`, and is down while `store` is `down`. Two
// writes at once, which the guide asks a page not to make, are recorded next to what the browser keeps.
const all = () => JSON.parse(localStorage.getItem("db") ?? "{}");
const keep = (path, held) => localStorage.setItem("db", JSON.stringify({...all(), [path]: held}));
const merge = (held, given) =>
  Object.fromEntries(Object.keys({...held, ...given}).map((id) => [id, {...held[id], ...given[id]}]));
const refuse = (when, code) => { if (when) throw Object.assign(new Error(code), {code}); };
const moment = () => new Promise((done) => setTimeout(done, 500));
let writing = false;
window.claude = {use: async () => ({doc: (path) => ({
  get: async () => {
    const held = all()[path];
    await moment();
    return {exists: Boolean(held), data: () => held};
  },
  update: async (given) => {
    refuse(localStorage.getItem("store") === "down", "unavailable");
    refuse(!all()[path], "invalid_argument");
    if (writing) localStorage.setItem("answers/stamp/two writes at once", "true");
    writing = true;
    await moment();
    writing = false;
    keep(path, merge(all()[path], given));
  },
  set: async (given) => keep(path, given),
})})};
