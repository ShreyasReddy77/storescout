"""The demo app: replays a saved run from the exported demo file. It makes no model calls, needs no
API keys and never opens the database; everything comes from demo/run-*.json (see export.py).

Run it:  uv run streamlit run storescout/demo.py
"""

import sys
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))  # On the free host storescout is not installed, so find it here.

import streamlit as st  # noqa: E402

from storescout.demo_data import APPROACH_NAMES, Comparison, DemoLine, DemoRun, DemoStore  # noqa: E402

GROUPS = ["Contact", "Maybe", "Skip", "Not judged"]
ICONS = {"Yes": "✅", "No": "❌", "Can't tell": "❔"}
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


def show_line(line: DemoLine) -> None:
    flags = [flag for flag, on in (("important", line.important),
                                   ("deal-breaker", line.deal_breaker)) if on]
    st.markdown(f"{ICONS[line.value]} **{line.value}**: {escape_md(line.question)}"
                + (f"  \n*{', '.join(flags)}*" if flags else ""))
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
            st.markdown(f"✅ Found on its page, kept. {text}")
        else:
            st.markdown(f"❌ Made-up claim, not on its page, dropped. ~~{text}~~")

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
        st.markdown(f"- {ICONS[line.value]} {line.label} ({line.value})")
    st.markdown(f"**{store.verdict}:** {escape_md(short_reason(store))}")


def show_store(store: DemoStore) -> None:
    st.subheader(store.name)
    st.markdown(f"{store.url} · {store.category}")
    if store.verdict is None:
        st.warning(f"Not judged: {store.not_judged}")
        return
    st.markdown(f"### {store.verdict}\n{escape_md(short_reason(store))}")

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
            st.warning(f"No Draft: it failed the checks twice. {store.draft.failure}")
        else:
            st.caption(f"The AI's original, {DRAFT_STATUS[store.draft.status]}. Nothing is sent.")
            st.text(f"Subject: {store.draft.subject}\n\n{store.draft.body}")
            st.caption(f"Checked fact it uses: {store.draft.fact}")
    with trace:
        show_trace(store)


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


st.set_page_config(page_title="StoreScout demo", layout="wide")
st.title("StoreScout")
st.caption("Which online Stores to contact, which to skip and why, with Evidence from each Store's "
           "own pages. A replay of one saved run: no live AI calls, and nothing is ever sent.")

if st.sidebar.radio("Page", ["Stores", "How well it works"]) == "How well it works":
    show_comparison()
    st.stop()

runs = load_runs()
if not runs:
    st.error("No demo file found. Export one: uv run python -m storescout.export <run id>")
    st.stop()
run = runs[st.selectbox("Seller", list(runs))]
st.markdown(f"**{run.seller}**: {run.product}  \nRun {run.run_id}, {len(run.stores)} Stores.")

stores = {store.url: store for store in run.stores}
left, right = st.columns([2, 3], gap="large")
with left:
    tabs = st.tabs([f"{name} ({sum(group(s) == name for s in run.stores)})" for name in GROUPS])
    for name, tab in zip(GROUPS, tabs):
        with tab:
            for store in run.stores:
                if group(store) == name and st.button(store.name, key=store.url,
                                                       use_container_width=True):
                    st.session_state["open"] = store.url
with right:
    opened = stores.get(st.session_state.get("open", ""))
    if opened is None:
        st.info("Open a Store from the list to see its Checklist, Evidence, Draft and trace.")
    else:
        show_store(opened)
