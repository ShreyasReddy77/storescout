"""Spot checks: Shreyas reads one card per Store (the judge's answers and quotes) and marks agree or
disagree. Code computes the judge's agreement rate, reported next to the Verdict numbers. The 10
Stores are picked at random with a fixed seed, not by hand.

Run it:  uv run streamlit run storescout/spot_check.py
"""

import streamlit as st

from storescout.answer_key import SPOT_CHECKS, agreement_rate, open_key_db, save_spot_check, spot_check_urls

# Words to type in Chrome's Network filter (F12, Network, F5) to see a tool line for yourself.
CHECK_WORDS = {
    "on_shopify": "shopify",
    "no_support_tool": "gorgias, gladly, zendesk, kustomer, intercom",
    "has_reviews_app": "yotpo, okendo, judge.me, stamped, loox",
}


def shown_line(line_id: str, value: str) -> tuple[str, str]:
    """The line as the card shows it. `no_support_tool` asks "free of a support tool?", a double
    negative, so the card flips it to "has a support tool?". Display only: the stored answer and
    the Verdict rules are unchanged."""
    if line_id == "no_support_tool":
        return "has a support tool", {"Yes": "No", "No": "Yes"}.get(value, value)
    return line_id.replace("_", " "), value


st.title("StoreScout: spot-check the judge")
st.caption("Does the judge's Verdict look right? Read the card, open the Store if you want, then mark it.")

with open_key_db() as db:
    urls = spot_check_urls(db)
    stores = {r["url"]: r for r in db.execute("SELECT * FROM answer_key")}
    answers = {url: db.execute("SELECT * FROM answer_key_answers WHERE url = ?", (url,)).fetchall()
               for url in urls}
    marks = {r["url"]: bool(r["agree"]) for r in db.execute("SELECT url, agree FROM spot_checks")}

marked = [marks[url] for url in urls if url in marks]
rate = agreement_rate(marked)
left, right = st.columns(2)
left.metric("Marked", f"{len(marked)} of {len(urls)}")
right.metric("Judge agreement", f"{rate:.0%}" if rate is not None else "-")
if urls:
    st.progress(len(marked) / len(urls))
if not urls:
    st.warning("The 10 are picked once every Store is judged; run the judge step first.")
elif len(urls) < SPOT_CHECKS:
    st.warning(f"Only {len(urls)} Stores could be judged, so only {len(urls)} cards.")

with st.expander("How to check a tool yourself"):
    st.markdown("Open the Store in Chrome, press **F12**, click **Network**, press **F5**, then type "
                "the word under the line into the **Filter** box. Any rows means the tool is there. "
                "A chat bubble may be hidden on some pages, hours or countries, so trust the filter.")

for number, url in enumerate(urls, start=1):
    store = stores[url]
    if url not in marks:
        badge = ":gray[not marked yet]"
    elif marks[url]:
        badge = ":green[**✓ Agreed**]"
    else:
        badge = ":red[**✗ Disagreed**]"
    with st.container(border=True):
        st.markdown(f"**{number}. {store['name']}** ({store['category']})  ·  {badge}  \n{url}  \n"
                    f"**Judge's Verdict: {store['verdict']}**  \n{store['reason']}")
        for a in answers[url]:
            label, value = shown_line(a["line_id"], a["value"])
            flag = " :warning: Made-up claim: quote not on that page, counted as Can't tell" if a["quote_found"] == 0 else ""
            st.markdown(f"- **{label}? {value}**: {a['note']}{flag}")
            if a["quote"]:
                source = f" ({a['page_url']})" if a["page_url"] else " (script the browser recorded)"
                st.caption(f"\"{a['quote']}\"{source}")
            if a["line_id"] in CHECK_WORDS:
                st.caption(f"Check it: Network filter `{CHECK_WORDS[a['line_id']]}`")
        agree, disagree = st.columns(2)
        if agree.button("Agree", key=f"agree-{url}", use_container_width=True,
                        type="primary" if marks.get(url) is True else "secondary"):
            save_spot_check(url, True)
            st.rerun()
        if disagree.button("Disagree", key=f"disagree-{url}", use_container_width=True,
                           type="primary" if marks.get(url) is False else "secondary"):
            save_spot_check(url, False)
            st.rerun()
