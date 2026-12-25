"""Web page. Start it with: paper-reviewer app"""

import json
from datetime import date

import streamlit as st

from paper_reviewer import anchors, assistant, config, model, references, ui
from paper_reviewer.pdf import Paper, UnreadablePaper, read_pdf
from paper_reviewer.ui import plain
from paper_reviewer.venues import CATALOG, acceptance_rates

st.set_page_config(page_title="Paper Reviewer", page_icon=":material/rate_review:", layout="wide")


@st.cache_resource(show_spinner="Loading the venue model. The first time takes a few seconds.")
def load_model():
    return model.load()


@st.cache_data(show_spinner=False)
def typical_terms(key):
    return load_model().typical_terms(key)


def paper_links(papers):
    for p in papers:
        st.markdown(f"- [{plain(p['title'])}]({p['url']})")


def read_input():
    """The paper from an upload or pasted text, or None."""
    upload = st.file_uploader("Upload your paper as a PDF", type="pdf")
    with st.expander("No PDF? Paste the title and abstract"):
        title, abstract = st.text_input("Title"), st.text_area("Abstract", height=160)
    if upload:
        try:
            return read_pdf(upload.getvalue())
        except UnreadablePaper as e:
            st.error(str(e))
    elif title.strip() and len(abstract.strip()) >= 100:
        return Paper(title.strip(), abstract.strip(), f"{title}\n\nAbstract\n{abstract}")
    elif title.strip() or abstract.strip():
        st.info("Add a title and an abstract of at least 100 characters.")
    return None


def show_steps():
    steps = (
        (":material/travel_explore:", "Find venues", "See which conferences and journals publish work like yours."),
        (":material/speed:", "See where you stand", "Get scores with reasons for novelty, evidence, clarity and more."),
        (":material/build:", "Strengthen it", "Work through a prioritised list of fixes before you submit."),
    )
    for column, (icon, name, text) in zip(st.columns(3), steps):
        with column.container(border=True, height="stretch"):
            st.markdown(f"{icon} **{name}**")
            st.caption(text)


def show_matches(matches):
    st.subheader("Suitable venues")
    for i, m in enumerate(matches, 1):
        with st.container(border=True):
            name, meter, rate = st.columns([5, 3, 3], vertical_alignment="center")
            name.markdown(f"**{i}. {m.venue.name}**  \n{m.venue.kind.capitalize()} · {m.venue.field}")
            meter.html(ui.match_meter(m.share))
            if m.rate:
                rate.markdown(f"**{m.rate.value:.0%}** accepted in {m.rate.year}")
            else:
                rate.caption("No sourced acceptance rate")
            with st.expander("Why this venue"):
                if m.terms:
                    st.markdown("**Terms your paper shares with it:** " + ", ".join(m.terms))
                st.markdown("**Similar papers it accepted**")
                paper_links(m.similar)
    top3 = json.loads(model.METRICS.read_text("utf-8"))["venue_match"]["top3"]
    st.caption(
        "Match compares your topic and wording with accepted papers. It is not a chance of acceptance. "
        f"In testing, the true venue was in the top 3 for {top3:.0%} of papers."
    )


def show_placement(placed, references):
    st.html(ui.place_bar(placed["percentile"], anchors.sentence(placed["percentile"])))
    st.caption(assistant.PLACEMENT_NOTE)
    with st.expander("How it compares with similar rated papers"):
        st.markdown(ui.light_markdown(placed["comparison"]))
        st.markdown("**The papers it was compared with**")
        for letter, r in zip("ABCDEF", references):
            st.markdown(f"- {letter}: [{plain(r['title'])}]({r['url']}), rated above {r['percentile']}% of submissions")


def show_evaluation(e):
    a, similar, source = e.assessment, e.similar, e.source
    level = anchors.describe(e.placement["percentile"]) if e.placement else a["level"]
    icon, color = ui.LEVEL_STYLE[level]
    with st.container(border=True):
        st.subheader(f"Assessment for {e.venue.name}")
        st.badge(level.capitalize(), icon=icon, color=color)
        st.markdown(plain(a["summary"]))
        if e.placement:
            show_placement(e.placement, e.references)
        st.html(
            "".join(
                ui.score_row(c.replace("_", " ").capitalize(), a[c]["score"], a[c]["reason"])
                for c in assistant.CRITERIA
            )
        )
        st.caption(assistant.DISCLAIMER)
    fixes, strengths = st.tabs([f"What to improve ({len(a['improvements'])})", f"Strengths ({len(a['strengths'])})"])
    with fixes:
        for i, x in enumerate(a["improvements"], 1):
            with st.container(border=True):
                icon, color = ui.PRIORITY_STYLE[x["priority"]]
                st.badge(f"{x['priority'].capitalize()} priority", icon=icon, color=color)
                st.markdown(f"**{i}\\. {plain(x['weakness'])}**")
                st.markdown(f"**Fix:** {plain(x['fix'])}")
    with strengths:
        for s in a["strengths"]:
            st.markdown(f"- {plain(s)}")
    if similar:
        with st.expander(f"Based on {source} reviews of these similar papers"):
            paper_links(similar)


def paper_page():
    paper = read_input()
    if not paper:
        show_steps()
        return
    st.header(plain(paper.title or "Your paper"), divider="gray")
    choice = st.segmented_control("Venues to consider", ["All", "Conferences", "Journals"], default="All")
    kind = {"Conferences": "conference", "Journals": "journal"}.get(choice)
    trained = load_model()
    matches = assistant.match_venues(trained, paper.title, paper.abstract, kind=kind)

    shown = [m.venue.key for m in matches]
    pick, button = st.columns([3, 1], vertical_alignment="bottom")
    key = pick.selectbox(
        "Assess it for (best match first)",
        shown + [k for k in CATALOG if k not in shown],
        format_func=lambda k: CATALOG[k].name,
    )
    pressed = button.button("Assess my paper", type="primary", width="stretch")
    st.caption("Assessing sends your paper's text to Claude through your own account, and takes about a minute.")
    state = (paper.text, key)
    if pressed:
        with st.spinner("Reading your paper. This takes about a minute."):
            try:
                st.session_state["done"] = (state, assistant.evaluate(trained, paper, CATALOG[key]))
            except RuntimeError as e:
                st.error(f"The assessment failed: {e}")
    done = st.session_state.get("done")
    if done and done[0] == state:
        show_evaluation(done[1])
        text = assistant.report(paper, matches, done[1])
        st.download_button("Download report", text, "paper-report.md", "text/markdown", icon=":material/download:")
    show_matches(matches)


def venue_page():
    rates = acceptance_rates()
    key = st.selectbox("Venue", list(CATALOG), format_func=lambda k: CATALOG[k].name)
    venue, own = CATALOG[key], rates.get(key, [])
    st.header(venue.name, divider="gray")
    st.markdown(f"{venue.kind.capitalize()} · {venue.field}")
    st.markdown("**What sets its accepted papers apart**")
    st.markdown(" ".join(f":gray-badge[{t}]" for t in typical_terms(key)))
    st.markdown("**Acceptance rate by year**")
    if own:
        rows = [
            {"Year": str(r.year), "Submitted": r.submitted, "Accepted": r.accepted, "Rate": r.value}
            for r in reversed(own)
        ]
        st.altair_chart(ui.rate_history(rows), theme=None)
        with st.expander("Show as a table"):
            st.dataframe([{**r, "Rate": f"{r['Rate']:.1%}"} for r in rows], hide_index=True)
        st.caption(f"Main track. Source: [OpenAccept]({own[0].source}), CC BY-SA 4.0. It is not an official source.")
    else:
        st.info("There is no sourced acceptance rate for this venue yet.")

    st.subheader("How venues compare")
    latest = [
        {"Venue": CATALOG[k].name, "Year": str(r[0].year), "Submitted": r[0].submitted, "Accepted": r[0].accepted,
         "Rate": r[0].value}
        for k, r in rates.items()
    ]  # fmt: skip
    st.altair_chart(ui.rate_comparison(latest), theme=None)
    with st.expander("Show as a table"):
        ordered = sorted(latest, key=lambda r: r["Rate"])
        st.dataframe([{**r, "Rate": f"{r['Rate']:.1%}"} for r in ordered], hide_index=True)
    st.caption(
        f"Latest year available, for {len(latest)} of {len(CATALOG)} venues. A lower rate does not mean a better fit."
    )


def show_references(papers, keywords):
    st.subheader("Papers to consider citing")
    st.caption("Closest to your idea first. Read a paper before you cite it: this compares wording, not quality.")
    chosen = []
    for i, p in enumerate(papers, 1):
        with st.container(border=True):
            names = ", ".join(p.authors[:3]) + (" and others" if len(p.authors) > 3 else "")
            st.markdown(f"**{i}\\. [{plain(p.title)}]({p.url})**")
            details = [names, str(p.year), p.published_in]
            if p.citations is not None:
                details.append(f"cited {p.citations:,} times")
            st.caption(plain(" · ".join(d for d in details if d)))
            if len(keywords) > 1:
                st.caption("Mentions: " + plain(", ".join(p.matched)))
            if p.abstract:
                with st.expander("Abstract"):
                    st.markdown(plain(p.abstract))
            if st.checkbox("Add to my list", key=f"cite-{p.url}"):
                chosen.append(p)
    name = f"Download my list ({len(chosen)})" if chosen else f"Download all {len(papers)}"
    st.download_button(
        f"{name} as BibTeX", references.bibtex(chosen or papers), "references.bib", icon=":material/download:"
    )


def reference_page():
    st.markdown("Describe your idea and get papers to cite, from the years you choose.")
    this_year = date.today().year
    with st.form("references", border=False):
        idea = st.text_area("Your idea", height=120, placeholder="What you want to study, in a sentence or two")
        words = st.text_input("Keywords, separated by commas", placeholder="peer review, language models")
        first, last, count = st.columns(3)
        start = first.number_input("From year", 1900, this_year, this_year - 5)
        end = last.number_input("To year", 1900, this_year, this_year)
        number = count.selectbox("How many papers", [10, 20, 40], index=1)
        pressed = st.form_submit_button("Find papers", type="primary")
    st.caption("Only keywords and years are sent, to OpenAlex, Crossref and arXiv. Your idea stays on this computer.")
    if pressed:
        st.session_state.pop("found", None)
        keywords = references.parse_keywords(words)
        try:
            with st.spinner("Searching. This can take up to a minute."):
                st.session_state["found"] = (keywords, *references.find(idea, keywords, start, end, number))
        except (ValueError, references.SearchFailed) as e:
            st.error(str(e))
    if "found" in st.session_state:
        keywords, papers, problems = st.session_state["found"]
        for problem in problems:
            st.warning(problem)
        if papers:
            show_references(papers, keywords)
        else:
            st.info("No papers found. Try broader keywords or more years.")


st.html(ui.CSS)
st.title("Paper Reviewer")
st.markdown("Match your paper to suitable venues, see how competitive it is, and strengthen it before you submit.")
ready = (config.MODELS / model.MODEL_FILE).exists()
if not ready:
    st.warning(
        "Venue matching needs setup. Run `paper-reviewer fetch`, then `paper-reviewer train`, and reload this page."
    )
tabs = st.tabs(["Your paper", "Explore venues", "Find references"] if ready else ["Find references"])
with tabs[-1]:
    reference_page()
if ready:
    with tabs[0]:
        paper_page()
    with tabs[1]:
        venue_page()
