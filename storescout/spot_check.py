"""Spot checks: Shreyas reads one card per Store (the judge's answers and quotes) and marks agree or
disagree, no browsing. Code computes the judge's agreement rate, reported next to the Verdict
numbers. The 10 Stores are picked at random with a fixed seed, not by hand.

Run it:  uv run streamlit run storescout/spot_check.py
"""

import streamlit as st

from storescout.answer_key import SPOT_CHECKS, agreement_rate, open_key_db, save_spot_check, spot_check_urls

st.title("StoreScout: spot-check the judge")
st.caption("Does the judge's Verdict look right from what it quotes? Judge the judge, not the Store.")

with open_key_db() as db:
    urls = spot_check_urls(db)
    stores = {r["url"]: r for r in db.execute("SELECT * FROM answer_key")}
    answers = {url: db.execute("SELECT * FROM answer_key_answers WHERE url = ?", (url,)).fetchall()
               for url in urls}
    marks = {r["url"]: bool(r["agree"]) for r in db.execute("SELECT url, agree FROM spot_checks")}

marked = [marks[url] for url in urls if url in marks]
rate = agreement_rate(marked)
st.metric("Judge agreement", f"{rate:.0%}" if rate is not None else "-",
          f"{len(marked)} of {len(urls)} marked", delta_color="off")
if not urls:
    st.warning("The 10 are picked once every Store is judged; run the judge step first.")
elif len(urls) < SPOT_CHECKS:
    st.warning(f"Only {len(urls)} Stores could be judged, so only {len(urls)} cards.")

for number, url in enumerate(urls, start=1):
    store = stores[url]
    status = "not marked" if url not in marks else ("agree" if marks[url] else "disagree")
    with st.container(border=True):
        st.markdown(f"**{number}. {store['name']}** ({store['category']})  \n{url}  \n"
                    f"**Judge's Verdict: {store['verdict']}** ({status})  \n{store['reason']}")
        for a in answers[url]:
            flag = " :warning: Made-up claim: quote not on that page, counted as Can't tell" if a["quote_found"] == 0 else ""
            st.markdown(f"- **[{a['value']}]** `{a['line_id']}`: {a['note']}{flag}")
            if a["quote"]:
                source = f" ({a['page_url']})" if a["page_url"] else " (script the browser recorded)"
                st.caption(f"\"{a['quote']}\"{source}")
        agree, disagree = st.columns(2)
        if agree.button("Agree", key=f"agree-{url}"):
            save_spot_check(url, True)
            st.rerun()
        if disagree.button("Disagree", key=f"disagree-{url}"):
            save_spot_check(url, False)
            st.rerun()
