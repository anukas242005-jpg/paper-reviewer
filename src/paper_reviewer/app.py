"""Web page. Start it with: paper-reviewer app"""

import json

import streamlit as st

from paper_reviewer import assistant, config, model
from paper_reviewer.pdf import Paper, UnreadablePaper, read_pdf
from paper_reviewer.venues import CATALOG, acceptance_rates

st.set_page_config(page_title="Paper Reviewer", page_icon="📄", layout="wide")


@st.cache_resource(show_spinner="Loading the venue model...")
def load_model():
    return model.load()


@st.cache_data
def typical_terms(key):
    return load_model().typical_terms(key)


def show_match(match, rank):
    with st.container(border=True):
        left, middle, right = st.columns([3, 1, 1])
        left.markdown(f"**{rank}. {match.venue.name}** · {match.venue.kind}, {match.venue.field}")
        middle.metric("Match", f"{match.share:.0%}")
        right.metric("Acceptance rate", f"{match.rate.value:.0%}" if match.rate else "n/a")
        if match.terms:
            left.caption("Shared terms: " + ", ".join(match.terms))
        with st.expander("Similar accepted papers"):
            for p in match.similar:
                st.markdown(f"- [{p['title']}]({p['url']})")


def show_assessment(a, venue, similar, source):
    st.subheader(f"{venue.name}: {a['level']}")
    st.write(a["summary"])
    for column, c in zip(st.columns(len(assistant.CRITERIA)), assistant.CRITERIA):
        column.metric(c.replace("_", " ").capitalize(), f"{a[c]['score']}/5")
        column.caption(a[c]["reason"])
    st.markdown("#### Strengths")
    for s in a["strengths"]:
        st.markdown(f"- {s}")
    st.markdown("#### What to improve, most important first")
    for i, x in enumerate(a["improvements"], 1):
        with st.container(border=True):
            st.markdown(f"**{i}. {x['weakness']}**  \nPriority: {x['priority']}")
            st.markdown(f"**Fix:** {x['fix']}")
    if similar:
        with st.expander(f"{source} reviews used as evidence"):
            for p in similar:
                st.markdown(f"- [{p['title']}]({p['url']})")
    st.caption("This is an AI judgement that has not been validated against real decisions. It can be wrong.")


def venue_page():
    key = st.selectbox("Venue", list(CATALOG), format_func=lambda k: CATALOG[k].name)
    venue, rates = CATALOG[key], acceptance_rates().get(key, [])
    st.markdown(f"**{venue.name}** is a {venue.kind} on {venue.field}.")
    if rates:
        st.markdown("#### Acceptance rate")
        rows = [
            {"Year": str(r.year), "Submitted": r.submitted, "Accepted": r.accepted, "Rate": f"{r.value:.1%}"}
            for r in rates
        ]
        st.dataframe(rows, hide_index=True)
        st.caption(f"Main track. Source: [OpenAccept]({rates[0].source}), CC BY-SA 4.0.")
    else:
        st.info("No sourced acceptance rate for this venue yet.")
    st.markdown("#### What sets its accepted papers apart")
    st.write(", ".join(typical_terms(key)))


def paper_page():
    upload = st.file_uploader("Your paper (PDF)", type="pdf")
    with st.expander("No PDF? Paste the title and abstract"):
        title, abstract = st.text_input("Title"), st.text_area("Abstract", height=160)
    paper = None
    if upload:
        try:
            paper = read_pdf(upload.getvalue())
        except UnreadablePaper as e:
            st.error(str(e))
    elif title.strip() and len(abstract.strip()) >= 100:
        paper = Paper(title.strip(), abstract.strip(), f"{title}\n\nAbstract\n{abstract}")
    elif title.strip() or abstract.strip():
        st.info("Add a title and an abstract of at least 100 characters.")
    if not paper:
        return
    st.markdown(f"### {paper.title or 'Your paper'}")

    st.markdown("## 1. Suitable venues")
    choice = st.radio("Show", ["All", "Conferences", "Journals"], horizontal=True)
    kind = {"Conferences": "conference", "Journals": "journal"}.get(choice)
    trained = load_model()
    matches = assistant.match_venues(trained, paper.title, paper.abstract, kind=kind)
    for i, m in enumerate(matches, 1):
        show_match(m, i)
    note = "Match compares your topic and wording with accepted papers. It is not a chance of acceptance."
    top3 = json.loads(model.METRICS.read_text("utf-8"))["venue_match"]["top3"]
    note += f" In testing, the true venue was in the top 3 for {top3:.0%} of papers."
    st.caption(note)

    st.markdown("## 2. Competitiveness and improvements")
    order = [m.venue.key for m in matches] + [k for k in CATALOG if k not in {m.venue.key for m in matches}]
    key = st.selectbox("Assess for", order, format_func=lambda k: CATALOG[k].name)
    st.caption("This sends your paper's text to Claude through your own account. It takes about a minute.")
    state = (paper.text, key)
    if st.button("Assess my paper", type="primary"):
        with st.spinner("Reading your paper..."):
            similar, source = assistant.similar_reviews(trained, paper.title, paper.abstract, key)
            try:
                result = assistant.assess(paper.text, CATALOG[key], similar)
            except RuntimeError as e:
                st.error(f"The assessment failed: {e}")
                return
        st.session_state["done"] = (state, result, similar, source)
    done = st.session_state.get("done")
    if done and done[0] == state:
        _, result, similar, source = done
        show_assessment(result, CATALOG[key], similar, source)
        text = assistant.report(paper, matches, CATALOG[key], result, similar, source)
        st.download_button("Download report", text, "paper-report.md", "text/markdown")


st.title("Paper Reviewer")
st.write("Match your paper to suitable venues, see how competitive it is, and strengthen it before you submit.")
if not (config.MODELS / model.MODEL_FILE).exists():
    st.warning("Setup needed. Run `paper-reviewer fetch`, then `paper-reviewer train`, and reload this page.")
    st.stop()
yours, explore = st.tabs(["Your paper", "Explore venues"])
with yours:
    paper_page()
with explore:
    venue_page()
