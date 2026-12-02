"""The demo app: replays a saved run from the exported demo file. It makes no model calls, needs no
API keys and never opens the database; everything comes from demo/run-*.json (see export.py).

Run it:  uv run streamlit run storescout/demo.py
"""

import sys
import zlib
from html import escape
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))  # On the free host storescout is not installed, so find it here.

import streamlit as st  # noqa: E402

from storescout.demo_data import APPROACH_NAMES, Comparison, DemoLine, DemoRun, DemoStore  # noqa: E402

BadgeColor = Literal["green", "orange", "red", "gray"]
# Badge colour and icon, for each Verdict (and the Stores without one) and each Answer.
VERDICT_BADGES: dict[str, tuple[BadgeColor, str]] = {
    "Contact": ("green", ":material/check_circle:"),
    "Maybe": ("orange", ":material/help:"),
    "Skip": ("gray", ":material/block:"),
    "Not judged": ("gray", ":material/error:"),
}
# Every Checklist question is written so Yes helps the Seller, so a green Yes always pushes toward
# Contact and a red No away from it.
ANSWER_BADGES: dict[str, tuple[BadgeColor, str]] = {
    "Yes": ("green", ":material/check:"),
    "No": ("red", ":material/close:"),
    "Can't tell": ("gray", ":material/question_mark:"),
}
GROUPS = list(VERDICT_BADGES)  # The Store list's tabs, in this order.
CARDS_PER_ROW = 3  # Rows of 3 keep the order on a phone, where each row stacks into one column.
DRAFT_STATUS = {
    "pending": "waiting for a human to approve, edit or reject",
    "approved": "approved by a human",
    "rejected": "rejected by a human",
}


@st.cache_data
def load_runs() -> dict[str, DemoRun]:
    """Every exported run, by Seller name. One file per run."""
    runs = [DemoRun.model_validate_json(path.read_text(encoding="utf-8"))
            for path in sorted((ROOT / "demo").glob("run-*.json"))]
    return {run.seller: run for run in runs}


def escape_md(text: str) -> str:
    """Page text shown as Markdown: '$12 - $38' would otherwise turn into maths, '*' into italics."""
    for char in "\\`*_[]<>#|$~":
        text = text.replace(char, "\\" + char)
    return " ".join(text.split())


def page_link(url: str) -> str:
    return f"[{urlsplit(url).path or '/'}]({url})"


def short_reason(store: DemoStore) -> str:
    """The reason without its 'Contact: ' start, for when the Verdict is already shown."""
    return store.reason.removeprefix(f"{store.verdict}: ")


def group(store: DemoStore) -> str:
    return store.verdict or "Not judged"


def show_badge(label: str, badges: dict[str, tuple[BadgeColor, str]]) -> None:
    color, icon = badges[label]
    st.badge(label, color=color, icon=icon)


def badge_md(label: str, badges: dict[str, tuple[BadgeColor, str]]) -> str:
    """The same badge, for inside a line of Markdown."""
    color, icon = badges[label]
    return f":{color}-badge[{icon} {label}]"


def show_line(line: DemoLine) -> None:
    flags = [flag for flag, on in (("important", line.important),
                                   ("deal-breaker", line.deal_breaker)) if on]
    show_badge(line.value, ANSWER_BADGES)
    st.markdown(f"**{escape_md(line.question)}**" + (f"  \n*{', '.join(flags)}*" if flags else ""))
    st.caption(escape_md(line.note))
    for evidence in line.evidence:
        if evidence.from_source:
            st.code(evidence.quote, language="html", wrap_lines=True)
        else:
            st.markdown(f"> {escape_md(evidence.quote)}")
        st.markdown(f"Evidence from {page_link(evidence.url)}")


def show_trace(store: DemoStore) -> None:
    st.markdown("**1. Pages the AI reader read, in order**")
    pages = [f"1. {page_link(store.url)}: the home page, always read first"]
    for step in store.steps:
        if step.action == "open" and step.page_url:
            pages.append(f"1. {page_link(step.page_url)}: {escape_md(step.outcome)}")
        elif step.action != "finish":
            pages.append(f"1. *{step.action}*: {escape_md(step.outcome)}")
    st.markdown("\n".join(pages))

    st.markdown("**2. Evidence check on every quote the reader returned**")
    st.caption("A Store's own support email or phone number is shown as [email removed] or "
               "[phone removed]; the check ran on the full quote.")
    if not store.quotes:
        st.caption("The reader returned no quotes.")
    for quote in store.quotes:
        text = f"{quote.kind}: {escape_md(quote.quote)} ({page_link(quote.page_url)})"
        if quote.kept:
            st.markdown(f":green-badge[:material/check: Found on its page, kept] {text}")
        else:
            st.markdown(f":red-badge[:material/close: Made-up claim, dropped] ~~{text}~~")

    st.markdown("**3. How the Verdict was reached**")
    st.caption("Code decides, not the AI: a Deal-breaker No gives Skip; every important line Yes "
               "gives Contact; anything else is Maybe.")
    if store.verdict == "Skip":
        deciding = [line for line in store.lines if line.deal_breaker and line.value == "No"]
    elif store.verdict == "Maybe":
        deciding = [line for line in store.lines if line.important and line.value != "Yes"]
    else:
        deciding = [line for line in store.lines if line.important]
    for line in deciding:
        st.markdown(f"- {badge_md(line.value, ANSWER_BADGES)} {escape_md(line.label)}")
    st.markdown(f"**{store.verdict}:** {escape_md(short_reason(store))}")


def show_store(store: DemoStore) -> None:
    """The opened Store, inside a pop-up window (st.dialog), so on a phone it opens where you are
    instead of below the whole list."""
    st.markdown(f"{store.url} · {store.category}")
    show_badge(group(store), VERDICT_BADGES)
    if store.verdict is None:
        st.warning(f"Not judged: {escape_md(store.not_judged or '')}")
        return
    st.markdown(escape_md(short_reason(store)))

    checklist, draft, trace = st.tabs(["Checklist", "Draft", "Trace"])
    with checklist:
        for line in store.lines:
            with st.container(border=True):
                show_line(line)
    with draft:
        if store.verdict != "Contact":
            st.caption("Only Contact Stores get a Draft.")
        elif store.draft is None:
            st.caption("No Draft was saved for this Store.")
        elif store.draft.status == "failed":
            st.warning(f"No Draft: it failed the checks twice. {escape_md(store.draft.failure or '')}")
        else:
            st.caption(f"The AI's original, {DRAFT_STATUS[store.draft.status]}. Nothing is sent.")
            st.text(f"Subject: {store.draft.subject}\n\n{store.draft.body}")
            st.caption(f"Checked fact it uses: {store.draft.fact}")
    with trace:
        show_trace(store)


def show_headline(result: Comparison) -> None:
    """Correct Verdicts, StoreScout (full) against AI does everything, one box per model. A loss
    shows as a loss: the arrow turns red when StoreScout is behind."""
    rows = {(row.approach, row.model): row for row in result.rows}
    models = list(dict.fromkeys(row.model for row in result.rows))
    st.markdown("**Correct Verdicts: StoreScout (full), against AI does everything on the same model**")
    with st.container(horizontal=True):
        for number, model in enumerate(models):
            full, ai = rows.get(("full", model)), rows.get(("ai-only", model))
            if full is None or ai is None:
                continue
            gap = full.correct - ai.correct
            with st.container(width=320):
                with st.container(border=True, key=f"headline-{number}"):
                    st.metric(model, f"{full.correct} of {full.stores} right",
                              delta=f"{gap:+d} vs AI does everything ({ai.correct} of {ai.stores})",
                              delta_color="normal" if gap else "off")  # A tie: no green arrow.
                st.caption(f"On the {full.same_stores} Stores every Approach on this model "
                           f"judged: {full.same_stores_correct} against {ai.same_stores_correct}. "
                           f"Made-up claims used: {full.made_up_kept} against {ai.made_up_kept}.")


def show_comparison() -> None:
    """The comparison table from demo/comparison.json (written by compare.py)."""
    st.header("How well it works")
    path = ROOT / "demo" / "comparison.json"
    if not path.exists():
        st.info("No comparison yet. Score one: uv run python -m storescout.compare score")
        return
    result = Comparison.model_validate_json(path.read_text(encoding="utf-8"))
    first = result.rows[0] if result.rows else None
    st.markdown(f"Three Approaches on two free models, marked against an Answer key of "
                f"{first.stores if first else 0} Stores. Scored {result.scored_at}.")
    show_headline(result)
    st.dataframe(
        [{
            "Approach": APPROACH_NAMES[row.approach],
            "Model": row.model,
            "Correct Verdicts": f"{row.correct} of {row.stores}"
                                + (f" ({row.done} run so far)" if row.done < row.stores else ""),
            "Same Stores": f"{row.same_stores_correct} of {row.same_stores}",
            "Not judged": row.done - row.judged,
            "Made-up claims (kept)": f"{row.made_up} of {row.claims} ({row.made_up_kept})",
            "Wrong tool lines": f"{row.wrong_tool_lines} of {row.tool_lines}",
            "Non-shops Skip": f"{row.non_shops_skip} of {row.non_shops}",
            "Tokens / Store": round(row.tokens_per_store),
            "Cost / Store": f"${row.cost_per_store:.4f}",
            "Time / Store": f"{row.seconds_per_store:.1f} s" if row.seconds_per_store is not None else "-",
        } for row in result.rows],
        hide_index=True,
    )
    st.markdown(f"The judge agreed with a human on **{result.judge_agreed} of {result.spot_checks}** "
                "spot checks, a small sample too.")
    for note in result.notes:
        st.caption(note)
    st.markdown("The Answer key itself is published: `demo/answer-key.csv`.")


AVATAR_COLORS = ["#0f766e", "#2563eb", "#7c3aed", "#c2410c", "#be185d", "#4d7c0f"]


def avatar(name: str) -> str:
    """A circle with the Store's first letter, drawn here (no real logo is fetched). crc32, not
    hash(), so a Store keeps its colour from one run of the app to the next."""
    color = AVATAR_COLORS[zlib.crc32(name.encode()) % len(AVATAR_COLORS)]
    letter = escape(name.strip()[:1].upper() or "?")
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 40 40">'
            f'<circle cx="20" cy="20" r="20" fill="{color}"/>'
            f'<text x="20" y="26.5" text-anchor="middle" font-family="Inter, Segoe UI, Arial, '
            f'sans-serif" font-size="18" font-weight="700" fill="#fff">{letter}</text></svg>')


# Stripe and tint for each Verdict's cards and count box, the same colours as the badges.
VERDICT_COLORS = {
    "Contact": ("#16a34a", "#f0fdf4"),
    "Maybe": ("#ea580c", "#fff7ed"),
    "Skip": ("#64748b", "#f8fafc"),
    "Not judged": ("#cbd5e1", "#f8fafc"),
}


def slug(name: str) -> str:
    """'Not judged' -> 'not-judged', for a container key."""
    return name.lower().replace(" ", "-")


# White cards with a stripe in their Verdict's colour, tinted count boxes, Store names in the
# heading font, a gentle lift when the pointer is on a card and a short fade-in when a tab opens.
# It hooks onto the st-key-* class Streamlit gives a container with a key, not Streamlit's internal
# names; if that ever changes the look is lost and the app still works. No Store text goes in here.
CARD_STYLE = "<style>" + "".join(
    f'[class*="st-key-card-{slug(name)}-"] {{ border-left: 4px solid {stripe} !important; }}'
    f'.st-key-count-{slug(name)} {{ border-left: 4px solid {stripe} !important;'
    f' background: {tint}; }}'
    for name, (stripe, tint) in VERDICT_COLORS.items()) + """
[class*="st-key-headline-"] { background: #ffffff; }
[class*="st-key-card-"] { background: #ffffff; transition: transform .15s ease, box-shadow .15s ease;
                          animation: card-in .3s ease backwards; }
[class*="st-key-name-"] p { font-family: "Plus Jakarta Sans", Inter, sans-serif; font-weight: 700;
                            font-size: 1.05rem; }
[class*="st-key-card-"]:hover { transform: translateY(-2px);
                                box-shadow: 0 6px 18px rgba(15, 23, 42, .08); }
@keyframes card-in { from { opacity: 0; transform: translateY(4px); } }
@media (prefers-reduced-motion: reduce) {
  [class*="st-key-card-"] { animation: none; transition: none; }
}
</style>"""


def show_card(store: DemoStore) -> None:
    """One Store in the list: letter circle and name, Verdict, the reason in one line, and Open."""
    with st.container(border=True, height="stretch", key=f"card-{slug(group(store))}-{store.url}"):
        with st.container(horizontal=True, vertical_alignment="center", key=f"name-{store.url}"):
            st.image(avatar(store.name), width=36)
            st.markdown(escape_md(store.name))
        show_badge(group(store), VERDICT_BADGES)
        if store.verdict is None:
            st.caption(escape_md(next(iter((store.not_judged or "").splitlines()), "")))
        else:
            st.caption(escape_md(short_reason(store)))
        if st.button("Open", key=store.url, icon=":material/open_in_full:"):
            st.dialog(store.name, width="large")(show_store)(store)


LOGOS = ROOT / "storescout" / "assets"
st.set_page_config(page_title="StoreScout demo", page_icon=LOGOS / "logo-mark.svg", layout="wide")
st.html(CARD_STYLE)
st.image(LOGOS / "logo.svg", width=300)  # The name, drawn as a logo, in place of a title.
st.caption("Which online Stores to contact, which to skip and why, with Evidence from each Store's "
           "own pages. A replay of one saved run: no live AI calls, and nothing is ever sent.")

# The page switch sits on the page, not in the sidebar, which a phone hides behind a button.
if st.radio("Page", ["Stores", "How well it works"], horizontal=True,
            label_visibility="collapsed") == "How well it works":
    show_comparison()
    st.stop()

runs = load_runs()
if not runs:
    st.error("No demo file found. Export one: uv run python -m storescout.export <run id>")
    st.stop()
run = runs[st.selectbox("Seller", list(runs))]
st.markdown(f"**{run.seller}**: {run.product}  \nRun {run.run_id}, {len(run.stores)} Stores.")

counts = {name: sum(group(store) == name for store in run.stores) for name in GROUPS}
with st.container(horizontal=True):
    for name in GROUPS:
        with st.container(border=True, width=150, key=f"count-{slug(name)}"):
            st.metric(name, counts[name])

st.caption("Open a Store to see its Checklist, Evidence, Draft and trace.")
for name, tab in zip(GROUPS, st.tabs([f"{name} ({counts[name]})" for name in GROUPS])):
    with tab:
        in_group = [store for store in run.stores if group(store) == name]
        for start in range(0, len(in_group), CARDS_PER_ROW):
            for column, store in zip(st.columns(CARDS_PER_ROW),
                                     in_group[start:start + CARDS_PER_ROW]):
                with column:
                    show_card(store)
