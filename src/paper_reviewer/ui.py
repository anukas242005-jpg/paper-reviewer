"""Small visual pieces for the web page. All outside text is escaped before it becomes HTML."""

from html import escape

import altair as alt
import streamlit as st

# Accent, its lighter track, and secondary text, chosen separately for each theme.
_LIGHT = {"accent": "#257de0", "track": "#cce3fd", "muted": "#666666", "grid": "#e4e4e4", "surface": "#ffffff"}
_DARK = {"accent": "#338ced", "track": "#0f4a96", "muted": "#9c9c9c", "grid": "#383838", "surface": "#191919"}

# Icon and words carry the meaning; colour only supports them.
LEVEL_STYLE = {
    "needs major work": (":material/construction:", "orange"),
    "borderline": (":material/balance:", "yellow"),
    "competitive": (":material/check_circle:", "green"),
    "weaker than most": (":material/construction:", "orange"),
    "middle of the field": (":material/balance:", "yellow"),
    "stronger than most": (":material/check_circle:", "green"),
}
PRIORITY_STYLE = {
    "high": (":material/priority_high:", "red"),
    "medium": (":material/drag_handle:", "orange"),
    "low": (":material/keyboard_arrow_down:", "gray"),
}

CSS = """
<style>
[data-testid="stMainBlockContainer"] {max-width: 60rem; padding-top: 2.5rem}
.pr-muted {opacity: .7; font-size: .9rem}
.pr-row {display: grid; grid-template-columns: 8.5rem 8rem 1fr; gap: .4rem 1.1rem; align-items: start;
         padding: .7rem 0; border-top: 1px solid rgba(128,128,128,.25)}
.pr-name {font-weight: 600}
.pr-score {display: flex; align-items: center; gap: 2px; height: 1.5rem}
.pr-score i {width: 16px; height: 8px; border-radius: 2px}
.pr-score b {margin-left: .5rem; white-space: nowrap}
.pr-meter {height: 8px; border-radius: 4px; margin-top: .45rem; overflow: hidden}
.pr-meter i {display: block; height: 100%; border-radius: 4px}
@media (max-width: 640px) {
  .pr-row {grid-template-columns: 1fr auto}
  .pr-row p {grid-column: 1 / -1}
}
</style>
"""


def colors():
    return _DARK if st.context.theme.type == "dark" else _LIGHT


def plain(text):
    """Escape text for st.markdown, so symbols such as $ and * in a paper stay as written."""
    return "".join("\\" + c if c in r"\`*_{}[]()#+-.!|$~<>:" else c for c in str(text)).replace("\n", " ")


def score_row(name, score, reason):
    c = colors()
    steps = "".join(f'<i style="background:{c["accent"] if i < score else c["track"]}"></i>' for i in range(5))
    return (
        f'<div class="pr-row"><span class="pr-name">{escape(name)}</span>'
        f'<span class="pr-score" role="img" aria-label="{score} out of 5">{steps}<b>{score} / 5</b></span>'
        f'<p style="margin:0">{escape(reason)}</p></div>'
    )


def light_markdown(text):
    """Keep only paragraphs, bold text and bullet points; everything else is shown as written."""
    lines = [plain(line.strip()).replace(r"\*\*", "**") for line in text.split("\n") if line.strip()]
    return "\n\n".join("- " + line[3:] if line.startswith((r"\- ", r"\* ")) else line for line in lines)


def place_bar(share, label):
    """Where the paper sits between the lowest and highest rated submissions."""
    c = colors()
    return (
        f'<div style="margin:.6rem 0 .2rem"><b>{label}</b>'
        f'<div style="position:relative;height:8px;border-radius:4px;margin:.8rem 6px .5rem;background:{c["track"]}"'
        f' role="img" aria-label="{label}"><i style="position:absolute;left:{share}%;top:-4px;width:16px;height:16px;'
        f'margin-left:-8px;border-radius:50%;background:{c["accent"]};box-shadow:0 0 0 2px {c["surface"]}"></i></div>'
        '<div class="pr-muted" style="display:flex;justify-content:space-between">'
        "<span>Lowest rated</span><span>Highest rated</span></div></div>"
    )


def match_meter(share):
    c = colors()
    return (
        f'<div><b>{share:.0%}</b> <span class="pr-muted">match</span>'
        f'<div class="pr-meter" style="background:{c["track"]}" role="img" aria-label="{share:.0%} match">'
        f'<i style="width:{max(share, 0.02):.0%};background:{c["accent"]}"></i></div></div>'
    )


def _finish(chart, height):
    c = colors()
    return (
        chart.properties(height=height, background=c["surface"])
        .configure_view(strokeWidth=0)
        .configure_axis(labelColor=c["muted"], titleColor=c["muted"], gridColor=c["grid"], domainColor=c["grid"],
                        ticks=False, labelPadding=8, labelFontSize=13)
    )  # fmt: skip


_TIPS = [
    alt.Tooltip("Rate:Q", format=".1%", title="Acceptance rate"),
    alt.Tooltip("Submitted:Q", format=","),
    alt.Tooltip("Accepted:Q", format=","),
]


def rate_history(rows):
    """One column per year, with its value on top."""
    base = alt.Chart(alt.Data(values=rows)).encode(
        x=alt.X("Year:O", title=None, axis=alt.Axis(labelAngle=0)),
        y=alt.Y("Rate:Q", title=None, axis=None, scale=alt.Scale(domain=[0, max(r["Rate"] for r in rows) * 1.2])),
        tooltip=[alt.Tooltip("Year:O"), *_TIPS],
    )
    bars = base.mark_bar(size=24, cornerRadiusEnd=4, color=colors()["accent"])
    labels = base.mark_text(dy=-10, fontSize=13, color=colors()["muted"]).encode(text=alt.Text("Rate:Q", format=".0%"))
    return _finish(bars + labels, 220)


def rate_comparison(rows):
    """Latest rate of every venue that has one, lowest first."""
    base = alt.Chart(alt.Data(values=rows)).encode(
        y=alt.Y("Venue:N", title=None, sort=alt.EncodingSortField("Rate", order="ascending")),
        x=alt.X("Rate:Q", title=None, axis=None, scale=alt.Scale(domain=[0, max(r["Rate"] for r in rows) * 1.2])),
        tooltip=[alt.Tooltip("Venue:N"), alt.Tooltip("Year:O"), *_TIPS],
    )
    bars = base.mark_bar(size=16, cornerRadiusEnd=4, color=colors()["accent"])
    labels = base.mark_text(dx=6, align="left", fontSize=13, color=colors()["muted"]).encode(
        text=alt.Text("Rate:Q", format=".0%")
    )
    return _finish(bars + labels, 28 * len(rows))
