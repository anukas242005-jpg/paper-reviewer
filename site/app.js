import * as core from "./core.js";

const $ = (s) => document.querySelector(s);
const percent = (x, digits = 0) => `${(x * 100).toFixed(digits)}%`;

/** Builds an element. Text is always set as text, never as HTML, because it can come from other sites. */
function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (k === "width") node.style.width = v;
    else if (k.startsWith("on")) node.addEventListener(k.slice(2), v);
    else if (v !== undefined && v !== false) node.setAttribute(k, v === true ? "" : v);
  }
  node.append(...children.filter((c) => c !== null && c !== undefined));
  return node;
}

const message = (text) => el("p", { class: "message", role: "alert" }, text);

/* ---------- Pages ---------- */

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
  document.title = `${page.querySelector("h1").textContent} | Paper Reviewer`;
  scrollTo(0, 0);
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
function loadModel() {
  loading ??= Promise.all([facts, get("data/terms.txt").then((r) => r.text()), get("data/weights.bin").then((r) => r.arrayBuffer())])
    .then(([f, terms, weights]) => core.makeModel(f, terms.split("\n"), weights))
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

function meter(share) {
  const bar = el("div", { class: "meter", role: "img", "aria-label": `${percent(share)} match` }, el("i", { width: percent(Math.max(share, 0.02)) }));
  return el("div", {}, el("b", {}, percent(share)), " match", bar);
}

const venueForm = $("#venue-form");
venueForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const { title, abstract, kind } = Object.fromEntries(new FormData(venueForm));
  const out = $("#venue-results");
  out.replaceChildren(el("p", { class: "note" }, "Matching. The first time takes a few seconds."));
  try {
    const model = await loadModel();
    const found = core.rankVenues(model, title, abstract).filter((v) => !kind || model.venues[v.key].kind === kind).slice(0, 5);
    const items = found.map(({ key, share, shared }, i) => {
      const v = model.venues[key];
      const rate = v.rates[0];
      return el(
        "li", {},
        el(
          "div", { class: "venue-head" },
          el("h3", {}, `${i + 1}. ${v.name}`),
          meter(share),
          el("p", { class: "meta" }, rate ? `${percent(rate.accepted / rate.submitted)} accepted in ${rate.year}` : "No sourced rate"),
        ),
        el("p", { class: "meta" }, `${v.kind[0].toUpperCase()}${v.kind.slice(1)}, ${v.field}`),
        shared.length ? el("p", { class: "meta" }, `Shared terms: ${shared.join(", ")}`) : null,
      );
    });
    out.replaceChildren(
      el("h2", {}, "Suitable venues"),
      el("ol", { class: "results" }, ...items),
      el("p", { class: "note" }, `This compares your topic and wording with accepted papers. It is not a chance of acceptance. In testing, the true venue was in the top 3 for ${percent(model.top3)} of papers.`),
    );
  } catch {
    out.replaceChildren(message("The venue data could not be loaded. Check your connection and try again."));
  }
});
$("#example").addEventListener("click", () => {
  venueForm.elements.title.value = EXAMPLE.title;
  venueForm.elements.abstract.value = EXAMPLE.abstract;
  venueForm.requestSubmit();
});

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

function save(name, text) {
  const link = el("a", { href: URL.createObjectURL(new Blob([text], { type: "application/x-bibtex" })), download: name });
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}

function showPapers(out, papers, problems) {
  const chosen = new Set();
  const button = el("button", { type: "button", onclick: () => save("references.bib", core.bibtex(chosen.size ? papers.filter((p) => chosen.has(p)) : papers)) });
  const label = () => (button.textContent = chosen.size ? `Download my list (${chosen.size}) as BibTeX` : `Download all ${papers.length} as BibTeX`);
  label();
  const items = papers.map((p, i) => {
    const names = p.authors.slice(0, 3).join(", ") + (p.authors.length > 3 ? " and others" : "");
    const cited = p.citations === null ? "" : `cited ${p.citations.toLocaleString("en")} ${p.citations === 1 ? "time" : "times"}`;
    const safe = p.url.startsWith("https://") ? p.url : undefined;
    return el(
      "li", {},
      el("h3", {}, `${i + 1}. `, el("a", { href: safe, target: "_blank", rel: "noopener noreferrer" }, p.title)),
      el("p", { class: "meta" }, [names, p.year, p.publishedIn, cited].filter(Boolean).join(" · ")),
      el("p", { class: "meta" }, `Mentions: ${p.matched.join(", ")}`),
      p.abstract ? el("details", {}, el("summary", {}, "Abstract"), el("p", {}, p.abstract)) : null,
      el("label", { class: "keep" }, el("input", { type: "checkbox", onchange: (e) => { e.target.checked ? chosen.add(p) : chosen.delete(p); label(); } }), " Add to my list"),
    );
  });
  out.replaceChildren(
    ...problems.map(message),
    el("h2", {}, "Papers to consider citing"),
    el("p", { class: "note" }, "Closest to your idea first. This compares wording, not quality, so read a paper before you cite it."),
    el("ol", { class: "results" }, ...items),
    button,
  );
}

const refForm = $("#reference-form");
const thisYear = new Date().getFullYear();
for (const [name, value] of [["first", thisYear - 5], ["last", thisYear]]) {
  refForm.elements[name].value = value;
  refForm.elements[name].max = thisYear;
}
refForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const { idea, keywords: words, first, last, count } = Object.fromEntries(new FormData(refForm));
  const out = $("#reference-results");
  const keywords = core.parseKeywords(words);
  if (!keywords.length) return out.replaceChildren(message("Add at least one keyword."));
  if (+first > +last) return out.replaceChildren(message("The first year must not be after the last year."));
  const button = refForm.querySelector("button");
  button.disabled = true;
  out.replaceChildren(el("p", { class: "note" }, "Searching. This can take up to a minute."));
  try {
    const { stopWords } = await facts;
    const [alex, cross] = await Promise.allSettled([searchOpenAlex(keywords, +first, +last), searchCrossref(keywords, +first, +last)]);
    if (alex.status === "rejected" && cross.status === "rejected") throw new Error("no source");
    const problems = [];
    if (alex.status === "rejected") problems.push("OpenAlex did not answer, so some papers may be missing, especially preprints. Try again in a few minutes.");
    if (cross.status === "rejected") problems.push("Crossref did not answer, so some published papers may be missing.");
    const papers = core.merge([...(alex.value || []), ...(cross.value || [])]).filter((p) => p.year >= +first && p.year <= +last);
    const ranked = core.rankPapers(papers, idea, keywords, new Set(stopWords)).slice(0, +count);
    if (ranked.length) showPapers(out, ranked, problems);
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

/** Horizontal bars, with exact numbers on hover or focus and in a table. */
function bars(rows, firstColumn) {
  const top = Math.max(...rows.map((r) => r.rate));
  const chart = rows.map((r) =>
    withTip(
      el("div", { class: "bar", tabindex: 0, role: "img", "aria-label": `${r.label}: ${percent(r.rate, 1)}, ${r.detail}` },
        el("span", {}, r.label), el("div", {}, el("i", { width: `${(r.rate / top) * 80}%` }), el("b", {}, percent(r.rate)))),
      `${percent(r.rate, 1)}: ${r.detail}`,
    ),
  );
  const head = [firstColumn, "Rate", "Accepted", "Submitted", "Year"];
  const body = rows.map((r) => el("tr", {}, el("th", { scope: "row" }, r.label), ...[percent(r.rate, 1), r.accepted.toLocaleString("en"), r.submitted.toLocaleString("en"), r.year].map((c) => el("td", {}, String(c)))));
  return [
    el("div", { class: "bars" }, ...chart),
    el("details", {}, el("summary", {}, "Show as a table"),
      el("div", { class: "scroll" }, el("table", {}, el("thead", {}, el("tr", {}, ...head.map((h) => el("th", { scope: "col" }, h)))), el("tbody", {}, ...body)))),
  ];
}
const toRow = (label, r) => ({ label, ...r, rate: r.accepted / r.submitted, detail: `${r.accepted.toLocaleString("en")} of ${r.submitted.toLocaleString("en")} papers in ${r.year}` });

facts
  .then(({ venues }) => {
    const rated = Object.values(venues).filter((v) => v.rates.length);
    const latest = rated.map((v) => toRow(v.name, v.rates[0])).sort((a, b) => a.rate - b.rate);
    $("#comparison").replaceChildren(...bars(latest, "Venue"), el("p", { class: "note" }, `Latest year available, for ${rated.length} of ${Object.keys(venues).length} venues. A lower rate does not mean a better fit.`));
    const pick = $("#venue-pick");
    pick.append(...Object.entries(venues).map(([key, v]) => el("option", { value: key }, v.name)));
    const show = () => {
      const v = venues[pick.value];
      $("#venue-detail").replaceChildren(
        el("p", { class: "meta" }, `${v.kind[0].toUpperCase()}${v.kind.slice(1)}, ${v.field}`),
        el("p", {}, el("b", {}, "Words that set its accepted papers apart")),
        el("ul", { class: "tags" }, ...v.terms.map((t) => el("li", {}, t))),
        el("p", {}, el("b", {}, "Acceptance rate by year")),
        ...(v.rates.length ? bars(v.rates.map((r) => toRow(String(r.year), r)), "Year") : [el("p", { class: "note" }, "There is no sourced acceptance rate for this venue yet.")]),
      );
    };
    pick.addEventListener("change", show);
    show();
  })
  .catch(() => $("#comparison").replaceChildren(message("The venue data could not be loaded. Reload the page to try again.")));
