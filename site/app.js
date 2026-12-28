import * as core from "./core.js";
import { setUp as setUpImprove } from "./improve.js";
import { setUpScenes } from "./scene.js";

const $ = (s) => document.querySelector(s);
const percent = (x, digits = 0) => `${(x * 100).toFixed(digits)}%`;

/** Builds an element. Text is always set as text, never as HTML, because it can come from other sites. */
function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (["width", "height", "left"].includes(k)) node.style[k] = v;
    else if (k.startsWith("on")) node.addEventListener(k.slice(2), v);
    else if (v !== undefined && v !== false) node.setAttribute(k, v === true ? "" : v);
  }
  node.append(...children.filter((c) => c !== null && c !== undefined));
  return node;
}

const message = (text) => el("p", { class: "message", role: "alert" }, text);
const highlighted = (text, phrases, whole) => core.markWords(text, phrases, whole).map(([piece, on]) => (on ? el("mark", {}, piece) : piece));
const describe = (v) => `${v.kind[0].toUpperCase()}${v.kind.slice(1)}, ${v.field}`;

/* ---------- Pages ---------- */

const HOME_TITLE = document.title;
const pages = [...document.querySelectorAll("main > section")];

function route() {
  const id = location.hash.slice(1);
  if (id === "main") return;
  const page = pages.find((p) => p.id === id) || pages[0];
  for (const p of pages) p.hidden = p !== page;
  for (const a of document.querySelectorAll("nav a")) {
    if (a.hash === `#${page.id}`) a.setAttribute("aria-current", "page");
    else a.removeAttribute("aria-current");
  }
  document.title = page.id === "home" ? HOME_TITLE : `${page.querySelector("h1").textContent} | Paper Reviewer`;
  scrollTo(0, 0);
  // The browser may still jump to the section itself, which would hide the header.
  requestAnimationFrame(() => scrollTo(0, 0));
}
addEventListener("hashchange", route);
route();

/* ---------- Data ---------- */

async function get(url) {
  const answer = await fetch(url);
  if (!answer.ok) throw new Error(`${url} answered ${answer.status}`);
  return answer;
}
const facts = get("data/venues.json").then((r) => r.json());
let loading;
let ready = false;
function loadModel() {
  loading ??= Promise.all([facts, get("data/terms.txt").then((r) => r.text()), get("data/weights.bin").then((r) => r.arrayBuffer())])
    .then(([f, terms, weights]) => {
      ready = true;
      return core.makeModel(f, terms.split("\n"), weights);
    })
    .catch((e) => {
      loading = undefined;
      throw e;
    });
  return loading;
}

/* ---------- Find venues ---------- */

const EXAMPLE = {
  title: "Retrieving evidence for long-form question answering in low-resource languages",
  abstract:
    "Question answering systems often fail in languages with little training data. We present a retrieval method that finds supporting passages across languages and a decoder that cites them while it writes. On a new benchmark of 12 languages, our approach improves answer accuracy and reduces unsupported claims compared with strong multilingual baselines. A study with native speakers shows that cited answers are easier to verify. We release the benchmark, the annotations and our code.",
};

const venueForm = $("#venue-form");
const fields = venueForm.elements;
const marks = $(".marks");
const MIN_TEXT = 100;
let chosen = null; // the venue whose words are highlighted
let showAll = false;

function drawMarks(phrases) {
  // The extra line keeps the copy as tall as the textarea when the text ends in a line break.
  marks.replaceChildren(...highlighted(fields.abstract.value, phrases), "\n");
  fitMarks();
}

/** Gives the copy the same text width as the textarea, or its lines would break in other places. */
function fitMarks() {
  marks.style.width = `${fields.abstract.clientWidth + 2}px`;
  marks.scrollTop = fields.abstract.scrollTop;
}
new ResizeObserver(fitMarks).observe(fields.abstract);

function venueRow(model, { key, share, shared }, open) {
  const v = model.venues[key];
  const rate = v.rates[0];
  const row = el(
    "button", { type: "button", class: "match", "aria-expanded": String(open), "data-key": key, onclick: async () => { chosen = open ? "" : key; await drawVenues(); $(`[data-key="${key}"]`)?.focus(); } },
    el("span", {}, v.name),
    el("span", { class: "meter" }, el("i", { width: percent(Math.max(share, 0.01)) })),
    el("b", {}, percent(share)),
  );
  if (!open) return el("li", {}, row);
  return el(
    "li", {}, row,
    el("div", { class: "why" },
      el("p", { class: "meta" }, describe(v) + (rate ? `. Accepted ${percent(rate.accepted / rate.submitted)} of papers in ${rate.year}.` : ". No sourced acceptance rate.")),
      shared.length ? el("p", {}, "Your words that point here:") : null,
      shared.length ? el("ul", { class: "tags pen" }, ...shared.map((s) => el("li", {}, s))) : null),
  );
}

async function drawVenues() {
  const out = $("#venue-results");
  const { title, abstract } = { title: fields.title.value, abstract: fields.abstract.value };
  $("#clear").hidden = !title && !abstract;
  const missing = MIN_TEXT - abstract.trim().length;
  if (missing > 0) {
    drawMarks([]);
    const started = abstract.trim().length > 0;
    out.replaceChildren(el("p", { class: "empty" }, el("b", {}, started ? "Keep going" : "Nothing to match yet"),
      started ? `${missing} more characters and the ranking starts.` : "Paste an abstract, or try the example to see how it works."));
    return;
  }
  if (!ready) out.replaceChildren(el("p", { class: "empty" }, el("b", {}, "Loading the venue data"), "This happens once and takes a few seconds."));
  let model;
  try {
    model = await loadModel();
  } catch {
    out.replaceChildren(message("The venue data could not be loaded. Check your connection, then edit your text to try again."));
    return;
  }
  if (abstract !== fields.abstract.value || title !== fields.title.value) return; // newer text is on its way
  const kind = $("input[name=kind]:checked").value;
  const all = core.rankVenues(model, title, abstract).filter((v) => !kind || model.venues[v.key].kind === kind);
  const shown = showAll ? all : all.slice(0, 6);
  if (chosen === null || (chosen && !shown.some((v) => v.key === chosen))) chosen = shown[0].key;
  drawMarks(all.find((v) => v.key === chosen)?.shared || []);
  const more = all.length > 6 ? el("button", { type: "button", class: "link more", onclick: () => { showAll = !showAll; drawVenues(); } }, showAll ? "Show fewer" : `Show all ${all.length}`) : null;
  out.replaceChildren(
    el("ol", { class: "matches" }, ...shown.map((v) => venueRow(model, v, v.key === chosen))),
    ...(more ? [more] : []),
    el("p", { class: "note" }, `A match compares topic and wording with accepted papers. It is not a chance of acceptance. In testing, the true venue was in the top 3 for ${percent(model.top3)} of papers.`),
  );
  $("#venue-status").textContent = `Best match: ${model.venues[all[0].key].name}, ${percent(all[0].share)}.`;
}

let timer;
venueForm.addEventListener("input", () => {
  chosen = null;
  clearTimeout(timer);
  timer = setTimeout(drawVenues, 120);
});
venueForm.addEventListener("submit", (event) => event.preventDefault());
venueForm.addEventListener("focusin", () => loadModel().catch(() => {}), { once: true });
fields.abstract.addEventListener("scroll", () => (marks.scrollTop = fields.abstract.scrollTop));
for (const radio of document.querySelectorAll("input[name=kind]")) radio.addEventListener("change", () => { chosen = null; drawVenues(); });
function fill(title, abstract) {
  fields.title.value = title;
  fields.abstract.value = abstract;
  chosen = null;
  drawVenues();
}
$("#example").addEventListener("click", () => fill(EXAMPLE.title, EXAMPLE.abstract));
$("#hero-example").addEventListener("click", () => fill(EXAMPLE.title, EXAMPLE.abstract));
$("#clear").addEventListener("click", () => { fill("", ""); fields.title.focus(); });
drawVenues();

/* ---------- Improve ---------- */

setUpImprove({ $, el, message, facts, save, matchVenues: (title, abstract) => { fill(title, abstract); location.hash = "venues"; } });

/* ---------- Find references ---------- */

const pause = (seconds) => new Promise((done) => setTimeout(done, seconds * 1000));

async function ask(url) {
  for (const wait of [3, 8, null]) {
    const answer = await fetch(url, { signal: AbortSignal.timeout(30000), credentials: "omit" });
    if (answer.ok) return answer.json();
    if (![429, 503].includes(answer.status) || wait === null) throw new Error(`answered ${answer.status}`);
    await pause(wait);
  }
}

async function searchOpenAlex(keywords, first, last) {
  const all = core.readOpenAlex(await ask(core.openAlexUrl(keywords, first, last, "AND")));
  if (all.length >= 20 || keywords.length < 2) return all;
  const any = await ask(core.openAlexUrl(keywords, first, last, "OR")).catch(() => ({ results: [] }));
  return [...all, ...core.readOpenAlex(any)];
}
const searchCrossref = async (...query) => core.readCrossref(await ask(core.crossrefUrl(...query)));

function save(name, text, type = "application/x-bibtex") {
  const link = el("a", { href: URL.createObjectURL(new Blob([text], { type })), download: name });
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}

const ORDERS = {
  "Closest to your idea": (a, b) => b.score - a.score,
  Newest: (a, b) => b.year - a.year || b.score - a.score,
  "Most cited": (a, b) => (b.citations ?? -1) - (a.citations ?? -1),
};

function paperItem(p, keywords, list, changed) {
  const names = p.authors.slice(0, 3).join(", ") + (p.authors.length > 3 ? " and others" : "");
  const cited = p.citations ? `cited ${p.citations.toLocaleString("en")} ${p.citations === 1 ? "time" : "times"}` : "";
  const safe = p.url.startsWith("https://") ? p.url : undefined;
  const box = el("input", { type: "checkbox", "aria-label": `Add to my list: ${p.title}`, onchange: () => { box.checked ? list.add(p) : list.delete(p); changed(); } });
  box.checked = list.has(p);
  const text = p.abstract ? el("p", { class: "text clamp" }, ...highlighted(p.abstract, keywords, true)) : null;
  const more = p.abstract.length > 180 ? el("button", { type: "button", class: "link", "aria-expanded": "false", onclick: () => {
    const open = !text.classList.toggle("clamp");
    more.textContent = open ? "Show less" : "Read the abstract";
    more.setAttribute("aria-expanded", String(open));
  } }, "Read the abstract") : null;
  return el("li", {}, box, el("div", {},
    el("h3", {}, el("a", { href: safe, target: "_blank", rel: "noopener noreferrer" }, p.title)),
    el("p", { class: "meta" }, [names, p.year, p.publishedIn, cited].filter(Boolean).join(" · ")), text, more));
}

function showPapers(out, papers, problems, keywords) {
  const list = new Set();
  const save_ = el("button", { type: "button", onclick: () => save("references.bib", core.bibtex(list.size ? papers.filter((p) => list.has(p)) : papers)) });
  const label = () => (save_.textContent = list.size ? `Download my list (${list.size}) as BibTeX` : `Download all ${papers.length} as BibTeX`);
  const items = el("ol", { class: "papers" });
  const order = el("select", { onchange: () => draw() }, ...Object.keys(ORDERS).map((o) => el("option", {}, o)));
  const draw = () => items.replaceChildren(...[...papers].sort(ORDERS[order.value]).map((p) => paperItem(p, keywords, list, label)));
  label();
  draw();
  out.replaceChildren(
    ...problems.map(message),
    el("div", { class: "toolbar" }, el("label", {}, "Sort by", order), save_),
    items,
    el("p", { class: "note" }, "The order compares wording, not quality. Tick papers to build your list, and read each one before you cite it."),
  );
}

const refForm = $("#reference-form");
const thisYear = new Date().getFullYear();
for (const [name, value] of [["first", thisYear - 5], ["last", thisYear]]) {
  refForm.elements[name].value = value;
  refForm.elements[name].max = thisYear;
}
$("#reference-results").replaceChildren(el("p", { class: "empty" }, el("b", {}, "Your papers will appear here"), "Specific keywords work best. Two or three are usually enough."));
refForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const { idea, keywords: words, first, last, count } = Object.fromEntries(new FormData(refForm));
  const out = $("#reference-results");
  const keywords = core.parseKeywords(words);
  if (!keywords.length) return out.replaceChildren(message("Add at least one keyword."));
  if (+first > +last) return out.replaceChildren(message("The first year must not be after the last year."));
  const button = refForm.querySelector("button");
  button.disabled = true;
  out.replaceChildren(el("p", { class: "note" }, "Searching two databases. This can take up to a minute."), el("div", { class: "wait" }, el("i"), el("i"), el("i"), el("i")));
  if (innerWidth < 900) out.scrollIntoView({ block: "start" });
  try {
    const { stopWords } = await facts;
    const [alex, cross] = await Promise.allSettled([searchOpenAlex(keywords, +first, +last), searchCrossref(keywords, +first, +last)]);
    if (alex.status === "rejected" && cross.status === "rejected") throw new Error("no source");
    const problems = [];
    if (alex.status === "rejected") problems.push("OpenAlex did not answer, so some papers may be missing, especially preprints. Try again in a few minutes.");
    if (cross.status === "rejected") problems.push("Crossref did not answer, so some published papers may be missing.");
    const papers = core.merge([...(alex.value || []), ...(cross.value || [])]).filter((p) => p.year >= +first && p.year <= +last);
    const ranked = core.rankPapers(papers, idea, keywords, new Set(stopWords)).slice(0, +count);
    if (ranked.length) showPapers(out, ranked, problems, keywords);
    else out.replaceChildren(...problems.map(message), message("No papers found. Try broader keywords or more years."));
  } catch {
    out.replaceChildren(message("The paper databases did not answer. Check your connection, or try again in a minute."));
  } finally {
    button.disabled = false;
  }
});

/* ---------- Acceptance rates ---------- */

const tip = $("#tip");
function withTip(node, text) {
  const show = (x, y) => {
    tip.textContent = text;
    tip.hidden = false;
    tip.style.left = `${Math.min(x + 14, innerWidth - tip.offsetWidth - 8)}px`;
    tip.style.top = `${Math.min(y + 14, innerHeight - tip.offsetHeight - 8)}px`;
  };
  node.addEventListener("pointermove", (e) => show(e.clientX, e.clientY));
  node.addEventListener("focus", () => { const r = node.getBoundingClientRect(); show(r.left + 90, r.bottom - 14); });
  for (const e of ["pointerleave", "blur"]) node.addEventListener(e, () => (tip.hidden = true));
  return node;
}

function table(rows, firstColumn) {
  const head = [firstColumn, "Rate", "Accepted", "Submitted", "Year"];
  const body = rows.map((r) => el("tr", {}, el("th", { scope: "row" }, r.label), ...[percent(r.rate, 1), r.accepted.toLocaleString("en"), r.submitted.toLocaleString("en"), r.year].map((c) => el("td", {}, String(c)))));
  return el("details", {}, el("summary", {}, "Show as a table"),
    el("div", { class: "scroll" }, el("table", {}, el("thead", {}, el("tr", {}, ...head.map((h) => el("th", { scope: "col" }, h)))), el("tbody", {}, ...body))));
}
const toRow = (label, r) => ({ label, ...r, rate: r.accepted / r.submitted, detail: `${r.accepted.toLocaleString("en")} of ${r.submitted.toLocaleString("en")} papers in ${r.year}` });

function columns(rows, active = true) {
  const top = Math.max(...rows.map((r) => r.rate));
  return [
    el("div", { class: "columns" }, ...rows.map((r) => (active ? withTip : (node) => node)(
      el("div", { tabindex: active ? 0 : undefined, role: "img", "aria-label": `${r.label}: ${percent(r.rate, 1)}, ${r.detail}` }, el("b", {}, percent(r.rate)), el("i", { height: `${(r.rate / top) * 82}%` })),
      `${percent(r.rate, 1)}: ${r.detail}`))),
    el("div", { class: "years", "aria-hidden": "true" }, ...rows.map((r) => el("span", {}, r.label))),
  ];
}

facts
  .then(({ venues }) => {
    const entries = Object.entries(venues);
    const rated = entries.filter(([, v]) => v.rates.length).map(([key, v]) => ({ key, ...toRow(v.name, v.rates[0]) })).sort((a, b) => a.rate - b.rate);
    const top = rated.at(-1).rate;
    const show = (key, move) => {
      const v = venues[key];
      const years = [...v.rates].reverse().map((r) => toRow(String(r.year), r));
      for (const b of document.querySelectorAll("#comparison [data-venue]")) b.setAttribute("aria-pressed", String(b.dataset.venue === key));
      $("#venue-detail").replaceChildren(el("div", { class: "detail" },
        el("h2", {}, v.name), el("p", { class: "meta" }, describe(v)),
        el("h3", {}, "Acceptance rate by year"),
        ...(years.length ? [...columns(years), table(years, "Edition")] : [el("p", { class: "note" }, "There is no sourced acceptance rate for this venue yet.")]),
        el("h3", {}, "Words that set its accepted papers apart"),
        el("ul", { class: "tags" }, ...v.terms.map((t) => el("li", {}, t)))));
      if (move && innerWidth < 900) $("#venue-detail").scrollIntoView({ block: "start" });
    };
    const pick = (key, props, ...children) => el("button", { type: "button", "data-venue": key, "aria-pressed": "false", onclick: () => show(key, true), ...props }, ...children);
    const bars = rated.map((r) => withTip(
      pick(r.key, { class: "bar", "aria-label": `${r.label}: ${percent(r.rate, 1)}, ${r.detail}` }, el("span", {}, r.label), el("div", {}, el("i", { width: `${(r.rate / top) * 82}%` }), el("b", {}, percent(r.rate)))),
      `${percent(r.rate, 1)}: ${r.detail}`));
    const others = entries.filter(([, v]) => !v.rates.length).map(([key, v]) => pick(key, {}, v.name));
    $("#comparison").replaceChildren(...bars, table(rated, "Venue"),
      el("div", { class: "others" }, el("p", { class: "note" }, "No sourced rate yet, but you can see what they publish:"), el("div", {}, ...others)),
      el("p", { class: "note" }, "Latest year available. A lower rate does not mean a better fit."));
    show("iclr");
    $("#rate-window").replaceChildren(...rated.filter((r, i) => i % 2 === 0 || r === rated.at(-1)).map((r) =>
      el("div", { class: "rate" }, el("span", {}, r.label), el("div", {}, el("i", { width: `${(r.rate / top) * 75}%` }), el("b", {}, percent(r.rate))))));
    $("#year-window").replaceChildren(...columns([...venues.iclr.rates].reverse().map((r) => toRow(String(r.year), r)), false));
    $("#lowest").replaceChildren(el("b", {}, percent(rated[0].rate)), `at ${rated[0].label}, the lowest here`);
    $("#highest").replaceChildren(el("b", {}, percent(top)), `at ${rated.at(-1).label}, the highest`);
  })
  .catch(() => $("#comparison").replaceChildren(message("The venue data could not be loaded. Reload the page to try again.")));

/* ---------- The study ---------- */

{
  const [low, high] = [0.3, 0.55];
  const at = (x) => `${((x - low) / (high - low)) * 100}%`;
  const rows = [...document.querySelectorAll("#study tbody tr")].map((tr) => {
    const [name, value, range] = [...tr.children].map((c) => c.textContent);
    const [from, to] = range.split(" to ").map(Number);
    return withTip(el("div", { class: "interval", tabindex: 0, role: "img", "aria-label": `${name}: ${value}, 95% interval ${range}` },
      el("span", {}, name), el("div", { class: "plot" }, el("i", { left: at(from), width: `${((to - from) / (high - low)) * 100}%` }), el("u", { left: at(+value) })), el("b", {}, value)),
      `95% interval: ${range}`);
  });
  const axis = el("div", { class: "interval", "aria-hidden": "true" }, el("span"), el("div", { class: "plot" }, ...[0.3, 0.4, 0.5].map((x) => el("s", { left: at(x) }, x.toFixed(1)))), el("b"));
  $("#intervals").replaceChildren(el("figcaption", {}, "Agreement with reviewers on 600 ICLR 2027 abstracts, where 1 is perfect. Lines show 95% intervals. They overlap almost completely."), ...rows, axis);
}

/* ---------- The app ---------- */

$("#copy").addEventListener("click", async (event) => {
  const button = event.currentTarget;
  try {
    await navigator.clipboard.writeText($("#app pre").textContent);
    button.textContent = "Copied";
  } catch {
    button.textContent = "Select the text to copy it";
  }
  setTimeout(() => (button.textContent = "Copy"), 2500);
});

setUpScenes();
