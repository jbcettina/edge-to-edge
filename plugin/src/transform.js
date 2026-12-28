// Picks the next picture from the feed. Runs on TRMNL's side at each refresh, so the plugin's
// refresh rate is how often the picture changes. It remembers what it showed, to avoid repeats.

function matches(work, s) {
  const words = String(s.search || "").toLowerCase().split(/[\s,]+/).filter(Boolean);
  const text = [work.title, work.artist, work.tags].join(" ").toLowerCase();
  const from = parseInt(s.year_from, 10);
  const to = parseInt(s.year_to, 10);
  return (!s.style || s.style === "all" || work.kind === s.style)
    && (!s.museum || s.museum === "all" || work.id.startsWith(s.museum + "-"))
    && words.every((w) => text.includes(w))
    && (Number.isNaN(from) || work.end >= from)
    && (Number.isNaN(to) || work.start <= to);
}

function pick(works, shown) {
  if (!works.length) return null;
  // Whatever hasn't been shown yet, or else the ones shown longest ago.
  const fresh = works.filter((w) => !shown.includes(w.id));
  if (fresh.length) return fresh[Math.floor(Math.random() * fresh.length)];
  return works.reduce((a, b) => (shown.lastIndexOf(b.id) < shown.lastIndexOf(a.id) ? b : a));
}

// Keeps a caption to one line: whole words, no half-open bracket, then an ellipsis.
function short(text, most) {
  // Some libraries put a whole title in brackets when they supplied it themselves.
  const t = String(text || "").replace(/^\[([^\]]*)\]$/, "$1");
  if (t.length <= most) return t;
  return t.slice(0, most).replace(/\s+\S*$/, "").replace(/\s*[([][^)\]]*$/, "").replace(/[\s,;:]+$/, "") + "…";
}

function run(input) {
  const works = input.works || [];
  const trmnl = input.trmnl || {};
  const device = trmnl.device || {};
  const s = (trmnl.plugin_settings || {}).custom_fields_values || {};
  const shown = (trmnl.state || {}).shown || [];
  const [narrow, long] = [device.width || 800, device.height || 480].sort((a, b) => a - b);
  // Big screens need the X's file. So do small ones nearer its 4:3 shape than the OG's 5:3, or they'd lose the sides.
  const size = s.fit === "whole" ? "whole" : long > 1000 || long / narrow < 1.49 ? "x" : "og";
  const upright = s.orientation === "portrait"
    || (s.orientation !== "landscape" && (device.orientation === "portrait" || device.height > device.width));

  const chosen = works.filter((w) => matches(w, s));
  const found = chosen.length > 0;
  const pool = found ? chosen : works; // a picture nobody asked for beats a blank wall

  const next = (orientation) => pick(pool.filter((w) => w.orientation === orientation), shown);
  const [across, up] = [next("landscape"), next("portrait")];
  const [landscape, portrait] = [across || up, up || across];
  const show = (work) => (
    work && {
      url: `${input.base}art/${work.id}-${size}.jpg`,
      title: short(work.title, 38),
      by: [short(work.artist, 28), work.date].filter(Boolean).join(", "),
    }
  );
  const now = [landscape, portrait].filter(Boolean).map((w) => w.id);
  return {
    full: show(upright ? portrait : landscape),
    wide: show(landscape),
    tall: show(portrait),
    fit: s.fit === "whole" ? "contain" : "cover",
    caption: s.caption === true || s.caption === "true",
    nothing_matched: !found,
    trmnl_state: { shown: [...shown.filter((id) => !now.includes(id)), ...now].slice(-400) },
  };
}

if (typeof module !== "undefined") module.exports = { run };
