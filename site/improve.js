/** The "Improve" page: reads a PDF in the browser, checks it, and optionally asks Claude with the visitor's own key. */
import * as check from "./check.js";

const MAX_BYTES = 40 * 1024 * 1024;

async function readPdf(file) {
  const pdfjs = await import("./vendor/pdf.js");
  pdfjs.GlobalWorkerOptions.workerSrc = new URL("./vendor/pdf.worker.js", import.meta.url).href;
  const task = pdfjs.getDocument({ data: await file.arrayBuffer(), isEvalSupported: false, enableXfa: false });
  try {
    const doc = await task.promise;
    const pages = [];
    let title = "";
    for (let n = 1; n <= Math.min(doc.numPages, 150); n++) {
      const page = await doc.getPage(n);
      const { items } = await page.getTextContent();
      const lines = [""];
      for (const item of items) {
        lines[lines.length - 1] += item.str;
        if (item.hasEOL) lines.push("");
      }
      pages.push(lines.map((l) => l.replace(/[\u0000-\u001f]/g, "")));
      if (n === 1) {
        // The title is the largest level text in the top half. Text on its side is the arXiv stamp.
        const middle = page.view[1] + (page.view[3] - page.view[1]) / 2;
        const top = items.filter((i) => Math.abs(i.transform[1]) < 0.1 && i.transform[5] > middle);
        const biggest = Math.max(0, ...top.filter((i) => i.str.trim().length > 3 || /^\p{Lu}$/u.test(i.str.trim())).map((i) => i.transform[3]));
        // Whole lines are taken, because small capitals mix two sizes in one title.
        const levels = top.filter((i) => i.str.trim() && i.transform[3] > biggest - 0.5).map((i) => i.transform[5]);
        let last;
        for (const i of top.filter((t) => levels.some((y) => Math.abs(y - t.transform[5]) < 2))) {
          title += (last !== undefined && Math.abs(last - i.transform[5]) > 2 ? " " : "") + i.str;
          last = i.transform[5];
        }
        title = title.replace(/\s+/g, " ").trim().slice(0, 300);
      }
    }
    return { title, pages };
  } finally {
    task.destroy();
  }
}

export function setUp({ $, el, message, facts, save, matchVenues }) {
  const form = $("#improve-form");
  const input = $("#pdf");
  const drop = $("#drop");
  const out = $("#check-results");
  const ai = $("#ai-form");
  const answerBox = $("#ai-results");
  let paper = null; // {parts, results}
  let running = null; // the Claude request in progress
  let turn = 0;

  const download = (venue, answer) =>
    el("button", { type: "button", onclick: () => save("paper-feedback.md", check.report(paper.parts, paper.results, venue, answer), "text/markdown") }, "Download as text");

  function resultItem(r) {
    return el("li", { class: r.status },
      el("h3", {}, r.title), el("p", {}, r.detail),
      r.examples.length ? el("ul", { class: "quotes" }, ...r.examples.map((e) => el("li", {}, el("b", {}, `Page ${e.page}`), ` ${e.text}`))) : null);
  }

  function showChecks() {
    const { parts, results } = paper;
    const part = (status) => results.filter((r) => r.status === status);
    const group = (status, name) => (part(status).length ? [el("h2", {}, `${name} (${part(status).length})`), el("ul", { class: "checks" }, ...part(status).map(resultItem))] : []);
    out.replaceChildren(
      el("div", { class: "panel-head" }, el("h2", { class: "paper-title" }, parts.title || "Your paper"), download()),
      el("ul", { class: "tally" }, ...[["missing", "to fix or add"], ["look", "worth a look"], ["good", "look fine"]].filter(([s]) => part(s).length).map(([s, name]) => {
        const item = el("li", { class: s }, el("b", {}, String(part(s).length)), name);
        item.style.setProperty("--n", part(s).length);
        return item;
      })),
      ...group("missing", "Fix or add"),
      ...group("look", "Worth a look"),
      ...(part("good").length ? [el("details", {}, el("summary", {}, `Looks fine (${part("good").length})`), el("ul", { class: "checks" }, ...part("good").map(resultItem)))] : []),
      el("p", { class: "note" }, "These checks look for words and patterns. They do not understand your paper and can be wrong, so use them as a reminder list."),
    );
  }

  async function open(file) {
    if (!file) return;
    const mine = ++turn;
    running?.abort();
    paper = null;
    ai.hidden = true;
    $("#to-venues").hidden = true;
    answerBox.replaceChildren();
    $("#file-name").textContent = file.name;
    out.replaceChildren(el("p", { class: "note" }, "Reading your paper…"), el("div", { class: "wait" }, el("i"), el("i"), el("i")));
    try {
      if (file.size > MAX_BYTES) throw new Error("This file is larger than 40 MB. Try a smaller PDF.");
      const parts = check.readParts(await readPdf(file));
      if (mine !== turn) return;
      if (parts.text.length < 1000) throw new Error("There is too little text in this PDF. It may be a scan, which this page cannot read.");
      paper = { parts, results: check.checkPaper(parts) };
    } catch (e) {
      if (mine !== turn) return;
      const known = { PasswordException: "This PDF has a password. Save a copy without one and try again.", InvalidPDFException: "This file is not a readable PDF." };
      out.replaceChildren(message(known[e.name] || (e.name === "Error" ? e.message : "This PDF could not be read. Reload the page or try another copy.")));
      return;
    }
    showChecks();
    ai.hidden = false;
    $("#to-venues").hidden = !paper.parts.abstract;
    if (innerWidth < 900) out.scrollIntoView({ block: "start" });
  }

  input.addEventListener("change", () => {
    open(input.files[0]);
    input.value = ""; // so that choosing the same, corrected file again works
  });
  form.addEventListener("submit", (e) => e.preventDefault());
  for (const type of ["dragenter", "dragover"]) drop.addEventListener(type, (e) => { e.preventDefault(); drop.classList.add("over"); });
  for (const type of ["dragleave", "drop"]) drop.addEventListener(type, (e) => { e.preventDefault(); drop.classList.remove("over"); });
  drop.addEventListener("drop", (e) => open(e.dataTransfer.files[0]));
  // A file dropped beside the box would otherwise replace the page.
  for (const type of ["dragover", "drop"]) addEventListener(type, (e) => e.preventDefault());
  $("#to-venues").addEventListener("click", () => matchVenues(paper.parts.title, paper.parts.abstract));

  facts.then(({ venues }) => {
    const options = Object.entries(venues).map(([key, v]) => [key, v.name]).sort((a, b) => a[1].localeCompare(b[1]));
    ai.elements.venue.replaceChildren(...options.map(([key, name]) => el("option", { value: key }, name)));
    ai.elements.venue.value = "iclr";
  }).catch(() => {});

  function showAnswer(venue, answer, reply) {
    const { input_tokens: read, output_tokens: wrote } = reply.usage;
    const cost = reply.model === check.MODEL ? `This cost about $${((read * check.PRICE.input + wrote * check.PRICE.output) / 1e6).toFixed(2)}.` : `Answered by ${reply.model}. See your Claude account for the cost.`;
    answerBox.replaceChildren(
      el("div", { class: "panel" },
        el("div", { class: "panel-head" }, el("h2", {}, `AI feedback for ${venue.name}: ${answer.level}`), download(venue, answer)),
        el("p", {}, answer.summary),
        el("h2", {}, "What to improve, most important first"),
        el("ol", { class: "fixes" }, ...answer.improvements.map((x) => el("li", {}, el("h3", {}, x.weakness), el("p", {}, x.fix), el("p", { class: "meta" }, `${x.priority[0].toUpperCase()}${x.priority.slice(1)} priority`)))),
        el("h2", {}, "Scores"),
        el("ul", { class: "scores" }, ...Object.entries(check.CRITERIA).map(([c, name]) => el("li", {}, el("b", {}, name), el("span", { class: "meter", "aria-hidden": "true" }, el("i", { width: `${answer[c].score * 20}%` })), el("b", {}, `${answer[c].score}/5`), el("p", {}, answer[c].reason)))),
        el("h2", {}, "Strengths"),
        el("ul", { class: "plain" }, ...answer.strengths.map((s) => el("li", {}, s))),
        el("p", { class: "note" }, `This is one AI opinion, not a chance of acceptance. It can be wrong, so check each point against your paper. ${cost}`)),
    );
  }

  ai.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (running) return running.abort();
    const button = ai.querySelector("button");
    const key = ai.elements.key.value.trim();
    const current = paper;
    const mine = (running = new AbortController());
    button.textContent = "Stop";
    answerBox.replaceChildren(el("div", { class: "panel" }, el("p", { class: "note", role: "status" }, "Claude is reading your paper. This can take a few minutes."), el("div", { class: "wait" }, el("i"), el("i"), el("i"))));
    answerBox.scrollIntoView({ block: "nearest" });
    let Anthropic;
    try {
      const venue = (await facts).venues[ai.elements.venue.value];
      ({ Anthropic } = await import("./vendor/anthropic.js"));
      // The key belongs to the visitor, is kept only in the form, and goes only to Anthropic.
      const client = new Anthropic({ apiKey: key, authToken: null, dangerouslyAllowBrowser: true });
      const reply = await client.beta.messages.stream(check.feedbackRequest(current.parts, venue), { signal: mine.signal }).finalMessage();
      const answer = check.readFeedback(reply);
      if (current === paper) showAnswer(venue, answer, reply);
    } catch (e) {
      if (current !== paper) return;
      if (mine.signal.aborted) return answerBox.replaceChildren();
      const is = (name) => Anthropic?.[name] && e instanceof Anthropic[name];
      let text = e.message;
      if (is("AuthenticationError")) text = "Claude did not accept this key. Check that you copied all of it.";
      else if (is("PermissionDeniedError")) text = "This key is not allowed to use the model this page needs.";
      else if (is("RateLimitError")) text = "Your account has reached a usage limit. Wait a little and try again.";
      else if (is("APIConnectionError")) text = "Claude could not be reached. Check your connection, and any ad blocker, then try again.";
      else if (is("BadRequestError") && /credit balance/i.test(e.message)) text = "Your Claude account has no API credit. Add some in the Claude Console, then try again.";
      else if (is("APIError")) text = `Claude could not answer (error ${e.status ?? "unknown"}). Please try again later.`;
      else if (!Anthropic) text = "The page could not load everything it needs. Reload it and try again.";
      answerBox.replaceChildren(message(text));
    } finally {
      if (running === mine) {
        running = null;
        button.textContent = "Get AI feedback";
      }
    }
  });
}
