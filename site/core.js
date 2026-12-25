// The logic of the site, without any page code, so it can be tested in Node.

const wordChar = "[\\p{L}\\p{N}_]";
const escapeRegExp = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");

/* ---------- Venue matching: the same model as the Python app ---------- */

export function makeModel(facts, terms, buffer) {
  const n = terms.length;
  return {
    ...facts,
    index: new Map(terms.map((t, i) => [t, i])),
    terms,
    idf: new Float32Array(buffer, 0, n),
    weights: new Int8Array(buffer, n * 4),
    stop: new Set(facts.stopWords),
    namePattern: new RegExp(`\\b(${facts.names.map(escapeRegExp).join("|")})\\b`, "gi"),
  };
}

export function normalize(model, title, abstract) {
  return `${title}. ${abstract}`
    .replace(/https?:\/\/\S+/g, " ")
    .replace(/\\[a-zA-Z]+|\bet al\b/g, " ")
    .replace(model.namePattern, " ")
    .toLowerCase()
    .replace(/[^a-z]+/g, " ")
    .trim();
}

function countTerms(tokens) {
  const counts = new Map();
  const add = (t) => counts.set(t, (counts.get(t) || 0) + 1);
  tokens.forEach((t, i) => {
    add(t);
    if (i) add(`${tokens[i - 1]} ${t}`);
  });
  return counts;
}

function vectorize(model, title, abstract) {
  const tokens = normalize(model, title, abstract).split(" ").filter((t) => t.length > 1 && !model.stop.has(t));
  const row = [];
  for (const [term, count] of countTerms(tokens)) {
    const j = model.index.get(term);
    if (j !== undefined) row.push([j, (1 + Math.log(count)) * model.idf[j]]);
  }
  const norm = Math.hypot(...row.map(([, v]) => v)) || 1;
  return row.map(([j, v]) => [j, v / norm]);
}

/** Every venue from best fit to worst. Shares sum to 1; they are not chances of acceptance. */
export function rankVenues(model, title, abstract) {
  const row = vectorize(model, title, abstract);
  const n = model.terms.length;
  const scored = model.classes.map((key, c) => {
    const parts = row.map(([j, v]) => [j, v * model.weights[c * n + j] * model.scale[c]]);
    const sum = parts.reduce((s, [, p]) => s + p, model.intercept[c]);
    const shared = parts.filter(([, p]) => p > 0).sort((a, b) => b[1] - a[1]).slice(0, 6).map(([j]) => model.terms[j]);
    return { key, odds: 1 / (1 + Math.exp(-sum)), shared };
  });
  const total = scored.reduce((s, v) => s + v.odds, 0);
  return scored.map(({ key, odds, shared }) => ({ key, share: odds / total, shared })).sort((a, b) => b.share - a.share);
}

/* ---------- Finding references ---------- */

export function parseKeywords(text) {
  const found = [];
  for (const part of text.split(/[,;\n]/)) {
    const word = part
      .replace(/[^\p{L}\p{N}_\s\-+.]/gu, " ")
      .replace(/\s+/g, " ")
      .replace(/^[ \-+.]+|[ \-+.]+$/g, "");
    if (word && !found.some((f) => f.toLowerCase() === word.toLowerCase())) found.push(word);
  }
  return found.slice(0, 8);
}

const ENTITIES = { amp: "&", lt: "<", gt: ">", quot: '"', apos: "'", nbsp: " " };

export function clean(text) {
  return (text || "")
    .replace(/&(#x?[0-9a-f]+|[a-z]+);/gi, (whole, name) => {
      if (name[0] !== "#") return ENTITIES[name.toLowerCase()] ?? whole;
      const code = /^#x/i.test(name) ? parseInt(name.slice(2), 16) : parseInt(name.slice(1), 10);
      return code > 0 && code <= 0x10ffff ? String.fromCodePoint(code) : " ";
    })
    .replace(/<\/?[a-z][^>]*>/gi, " ")
    .replace(/\s+/g, " ")
    .trim();
}

const doiLink = (doi) => `https://doi.org/${encodeURIComponent(doi).replace(/%2F/g, "/")}`;

export function readOpenAlex(data) {
  return data.results
    .filter((r) => r.title && r.publication_year)
    .map((r) => {
      const words = [];
      for (const [w, places] of Object.entries(r.abstract_inverted_index || {})) for (const i of places) words[i] = w;
      const doi = (r.doi || "").replace("https://doi.org/", "");
      const arxiv = /^10\.48550\/arxiv\.(.+)$/i.exec(doi);
      return {
        title: clean(r.title),
        authors: r.authorships.map((a) => a.author.display_name).filter(Boolean),
        year: r.publication_year,
        abstract: clean(words.join(" ")),
        url: doi ? doiLink(doi) : r.id,
        publishedIn: arxiv ? "arXiv" : clean(r.primary_location?.source?.display_name),
        doi,
        arxivId: arxiv ? arxiv[1] : "",
        citations: r.cited_by_count ?? null,
      };
    });
}

export function readCrossref(data) {
  return data.message.items
    .filter((r) => r.title?.length && r.issued?.["date-parts"]?.[0]?.[0])
    .map((r) => ({
      title: clean(r.title[0]),
      authors: (r.author || []).map((a) => clean(`${a.given || ""} ${a.family || ""}`)).filter(Boolean),
      year: r.issued["date-parts"][0][0],
      abstract: clean(r.abstract).replace(/^Abstract /, ""),
      url: doiLink(r.DOI),
      publishedIn: clean(r["container-title"]?.[0]),
      doi: r.DOI,
      arxivId: "",
      citations: r["is-referenced-by-count"] ?? null,
    }));
}

export function openAlexUrl(keywords, first, last, operator) {
  return `https://api.openalex.org/works?${new URLSearchParams({
    search: keywords.map((k) => `"${k}"`).join(` ${operator} `),
    filter: `publication_year:${first}-${last},type:article|preprint|review,is_retracted:false`,
    "per-page": 60,
    select: "id,doi,title,publication_year,cited_by_count,abstract_inverted_index,authorships,primary_location",
  })}`;
}

export function crossrefUrl(keywords, first, last) {
  return `https://api.crossref.org/works?${new URLSearchParams({
    "query.bibliographic": keywords.join(" "),
    filter: `from-pub-date:${first},until-pub-date:${last},type:journal-article,type:proceedings-article`,
    rows: 60,
    select: "DOI,title,abstract,issued,container-title,is-referenced-by-count,author",
  })}`;
}

// Notices about a paper carry its title but are not something to cite.
const NOTICE = /^(publisher |author )?(correction|erratum|corrigendum|retraction|retracted)\b.{0,12}:/i;
const isPreprint = (p) => !p.publishedIn || p.publishedIn === "arXiv";

/** One entry per title. The published version wins, and missing details are filled in from the other. */
export function merge(papers) {
  const kept = new Map();
  for (const p of papers) {
    if (NOTICE.test(p.title)) continue;
    const key = p.title.normalize("NFKD").toLowerCase().replace(/[^a-z0-9]+/g, "") || p.title;
    const old = kept.get(key);
    if (!old) {
      kept.set(key, p);
      continue;
    }
    const [best, other] = isPreprint(old) && !isPreprint(p) ? [p, old] : [old, p];
    const counts = [best.citations, other.citations].filter((c) => c !== null);
    kept.set(key, {
      ...best,
      abstract: best.abstract || other.abstract,
      arxivId: best.arxivId || other.arxivId,
      doi: best.doi || other.doi,
      citations: counts.length ? Math.max(...counts) : null,
    });
  }
  return [...kept.values()];
}

/** 1 if the keyword appears (plurals and two words in between allowed), 0.5 if its words are scattered, else 0. */
function mentions(keyword, text) {
  const words = keyword.toLowerCase().split(" ").map((w) => `(?<!${wordChar})${escapeRegExp(w.replace(/s+$/, "") || w)}${wordChar}{0,3}(?!${wordChar})`);
  const gap = `(?:[^\\p{L}\\p{N}_]+${wordChar}+){0,2}?[^\\p{L}\\p{N}_]+`;
  if (new RegExp(words.join(gap), "u").test(text)) return 1;
  return words.every((w) => new RegExp(w, "u").test(text)) ? 0.5 : 0;
}

/** Closest in wording to the idea and keywords first. Everything here happens in the browser. */
export function rankPapers(papers, idea, keywords, stop) {
  const texts = papers.map((p) => `${p.title}. ${p.abstract}`.toLowerCase());
  const counted = [...texts, `${idea} ${keywords.join(" ")}`.toLowerCase()].map((t) =>
    countTerms((t.match(/[\p{L}\p{N}_]{2,}/gu) || []).filter((w) => !stop.has(w))),
  );
  const seenIn = new Map();
  for (const c of counted) for (const t of c.keys()) seenIn.set(t, (seenIn.get(t) || 0) + 1);
  const rows = counted.map((c) => {
    const row = new Map();
    for (const [t, k] of c) row.set(t, (1 + Math.log(k)) * (Math.log((1 + counted.length) / (1 + seenIn.get(t))) + 1));
    const norm = Math.hypot(...row.values()) || 1;
    for (const [t, v] of row) row.set(t, v / norm);
    return row;
  });
  const query = rows.pop();
  const closeness = rows.map((r) => [...query].reduce((s, [t, v]) => s + v * (r.get(t) || 0), 0));
  const top = Math.max(...closeness, 0) || 1;
  const ranked = papers
    .map((p, i) => {
      const found = keywords.map((k) => mentions(k, texts[i]));
      const close = closeness[i] * (p.abstract ? 1 : 0.6); // a short title alone looks closer than it is
      const score = close / top + found.reduce((a, b) => a + b, 0) / keywords.length;
      return { ...p, matched: keywords.filter((_, k) => found[k]), score };
    })
    .filter((p) => p.matched.length)
    .sort((a, b) => b.score - a.score);
  return ranked.filter((p) => p.score >= 0.4 * ranked[0].score);
}

const tex = (s) => s.replace(/[\\{}]/g, " ").replace(/\s+/g, " ").trim().replace(/([&%$#_])/g, "\\$1");

export function bibtex(papers) {
  const used = new Set();
  return papers
    .map((p) => {
      const surname = p.authors[0]?.split(" ").pop() || "unknown";
      const word = /[A-Za-z]{4,}/.exec(p.title)?.[0] || "paper";
      const base = `${surname}${p.year}${word}`.normalize("NFKD").toLowerCase().replace(/[^a-z0-9]/g, "");
      let key = base;
      for (let n = 2; used.has(key); n++) key = `${base}${n}`;
      used.add(key);
      const fields = {
        title: `{${tex(p.title)}}`,
        author: tex(p.authors.join(" and ")),
        year: String(p.year),
        journal: isPreprint(p) ? "" : tex(p.publishedIn),
        doi: p.doi,
        eprint: p.arxivId,
        archivePrefix: p.arxivId ? "arXiv" : "",
        url: p.url,
      };
      const lines = Object.entries(fields).filter(([, v]) => v).map(([k, v]) => `  ${k} = {${v}},\n`);
      return `@${isPreprint(p) ? "misc" : "article"}{${key},\n${lines.join("")}}\n`;
    })
    .join("\n");
}

/* ---------- Highlighting ---------- */

/** Splits text into [piece, marked] pairs. Plurals match too. Marks single words, or only whole phrases. */
export function markWords(text, phrases, wholePhrases = false) {
  const targets = wholePhrases ? phrases : phrases.flatMap((p) => p.split(" ")).filter((w) => w.length > 1);
  if (!targets.length) return [[text, false]];
  const word = (w) => `${escapeRegExp(w.replace(/s$/, "") || w)}${wordChar}{0,3}`;
  const ends = targets.map((p) => p.toLowerCase().split(" ").map(word).join("[^\\p{L}\\p{N}_]+")).join("|");
  const pieces = text.split(new RegExp(`((?<!${wordChar})(?:${ends})(?!${wordChar}))`, "giu"));
  return pieces.map((p, i) => [p, i % 2 === 1]).filter(([p]) => p);
}
