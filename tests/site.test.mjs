// Run with: node --test tests/site.test.mjs
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import * as core from "../site/core.js";

const read = (path) => readFileSync(new URL(path, import.meta.url));
const facts = JSON.parse(read("../site/data/venues.json"));
const bytes = read("../site/data/weights.bin");
const buffer = bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.length);
const model = core.makeModel(facts, read("../site/data/terms.txt").toString().split("\n"), buffer);
const stop = new Set(facts.stopWords);

test("the data files fit together", () => {
  assert.equal(buffer.byteLength, model.terms.length * (4 + model.classes.length));
  assert.deepEqual([...model.classes].sort(), Object.keys(model.venues).sort());
});

test("venues are ranked as in the Python model", () => {
  for (const { title, abstract, ranking } of JSON.parse(read("./site_cases.json"))) {
    const found = core.rankVenues(model, title, abstract);
    assert.equal(found[0].key, ranking[0][0], title);
    for (const [key, share] of ranking) {
      const mine = found.find((f) => f.key === key).share;
      assert.ok(Math.abs(mine - share) < 0.02, `${title}: ${key} ${mine} ${share}`);
    }
  }
});

test("keywords cannot change the search", () => {
  assert.deepEqual(core.parseKeywords('peer review; "LLM") OR all:x, Peer Review\n'), ["peer review", "LLM OR all x"]);
  assert.deepEqual(core.parseKeywords(" , ;"), []);
});

test("only keywords and years are sent", () => {
  const url = decodeURIComponent(core.openAlexUrl(["peer review", "scores"], 2020, 2024, "AND"));
  assert.ok(url.includes('"peer+review"+AND+"scores"') && url.includes("2020-2024"));
  assert.equal(core.openAlexUrl.length, 4); // no parameter through which the idea could be sent
  assert.equal(core.crossrefUrl.length, 3);
});

test("both sources are read and merged", () => {
  const [a] = core.readOpenAlex({ results: [{ id: "https://openalex.org/W1", doi: "https://doi.org/10.48550/arXiv.2401.1", title: "Peer  review", publication_year: 2024, cited_by_count: 3, abstract_inverted_index: { b: [1], a: [0] }, authorships: [], primary_location: null }] });
  const [b, none] = core.readCrossref({ message: { items: [{ DOI: "10.1/<x>", title: ["Peer &lt;i&gt;Review&lt;/i&gt;"], issued: { "date-parts": [[2024]] }, "container-title": ["J &amp; K"], author: [{ family: "Rao" }, {}] }, { DOI: "10.1/y", title: ["X"], issued: { "date-parts": [[null]] } }] } });
  assert.equal(none, undefined);
  assert.equal(b.url, "https://doi.org/10.1/%3Cx%3E");
  const [one, ...rest] = core.merge([a, b]);
  assert.equal(rest.length, 0);
  assert.deepEqual([one.publishedIn, one.abstract, one.arxivId, one.citations, one.authors], ["J & K", "a b", "2401.1", 3, ["Rao"]]);
});

const paper = (title, abstract = "", more = {}) => ({ title, abstract, authors: ["Zoë Müller"], year: 2024, url: "https://e.org", publishedIn: "", doi: "", arxivId: "", citations: null, ...more });

test("notices about papers are left out", () => {
  const titles = ["Publisher Correction: A", "Retraction Note: B", "Error correction: a survey", "Correction of bias"];
  assert.deepEqual(core.merge(titles.map((t) => paper(t))).map((p) => p.title), titles.slice(2));
});

test("the idea decides the order, and papers without a keyword are dropped", () => {
  const found = core.rankPapers(
    [paper("Peer review in medicine", "Hospital journals and editors."), paper("Peer review calibration", "Calibrating scores with similar papers."), paper("Compositional art", "Paintings.")],
    "calibrating scores using similar papers", ["peer reviews"], stop);
  assert.deepEqual(found.map((p) => p.title), ["Peer review calibration", "Peer review in medicine"]);
  assert.deepEqual(core.rankPapers([], "x", ["y"], stop), []);
});

test("BibTeX is escaped and its keys are unique", () => {
  const text = core.bibtex([paper("Costs & {gains}", "", { publishedIn: "J" }), paper("Costs again", "", { arxivId: "1" })]);
  assert.ok(text.includes("@article{muller2024costs,") && text.includes("@misc{muller2024costs2,"));
  assert.ok(text.includes("title = {{Costs \\& gains}}") && text.includes("eprint = {1}"));
});

test("highlighting keeps the text and marks whole words", () => {
  const text = "Models <b>answer</b> questions; remodel.";
  const pieces = core.markWords(text, ["question answering", "model"]);
  assert.equal(pieces.map(([p]) => p).join(""), text);
  assert.deepEqual(pieces.filter(([, m]) => m).map(([p]) => p), ["Models", "questions"]);
  const whole = core.markWords("Large models, large language models.", ["large language model"], true);
  assert.deepEqual(whole.filter(([, m]) => m).map(([p]) => p), ["large language models"]);
  assert.deepEqual(core.markWords("a", []), [["a", false]]);
});
