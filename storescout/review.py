"""The review screen: a human approves, edits or rejects each Draft. The AI's original stays in
`subject`/`body`; a changed version goes in `edited_subject`/`edited_body`, so both are kept.
This screen has no send button, and nothing in StoreScout sends anything.

Run it:  uv run streamlit run storescout/review.py
"""

from datetime import datetime

import streamlit as st

from storescout.draft import DraftStatus, open_drafts_db


def review(rowid: int, status: DraftStatus, subject: str | None = None, body: str | None = None) -> None:
    """Saves the human's version only if it differs from the AI's; the original is never changed."""
    with open_drafts_db() as db:
        original = db.execute("SELECT subject, body FROM drafts WHERE rowid = ?", (rowid,)).fetchone()
        if original is None:
            return  # Replaced by a re-run since the page loaded.
        if (subject, body) == (original["subject"], original["body"]):
            subject = body = None
        db.execute(
            """UPDATE drafts SET status = ?, edited_subject = ?, edited_body = ?, reviewed_at = ?
               WHERE rowid = ?""",
            (status, subject, body, datetime.now().isoformat(timespec="seconds"), rowid),
        )


st.title("StoreScout: review Drafts")
st.caption("Approve, edit or reject. Edits are kept only on Approve and are not re-checked. "
           "Nothing is sent from here.")

with open_drafts_db() as db:
    rows = db.execute("SELECT rowid, * FROM drafts ORDER BY created_at DESC").fetchall()

pending = [r for r in rows if r["status"] == "pending"]
st.subheader(f"Waiting for review ({len(pending)})")
for row in pending:
    with st.container(border=True):
        st.markdown(f"**{row['url']}**  \n{row['verdict_reason']}  \nFact used: {row['fact']}")
        subject = st.text_input("Subject", row["subject"], key=f"subject-{row['rowid']}")
        body = st.text_area("Email", row["body"], height=220, key=f"body-{row['rowid']}")
        approve, reject = st.columns(2)
        if approve.button("Approve (saves any edits)", key=f"approve-{row['rowid']}"):
            review(row["rowid"], "approved", subject, body)
            st.rerun()
        if reject.button("Reject", key=f"reject-{row['rowid']}"):
            review(row["rowid"], "rejected")
            st.rerun()

done = [r for r in rows if r["status"] != "pending"]
st.subheader(f"Reviewed or failed ({len(done)})")
for row in done:
    label = "approved, edited" if row["status"] == "approved" and row["edited_body"] else row["status"]
    with st.expander(f"{row['url']}: {label}"):
        if row["status"] == "failed":
            st.write(f"No Draft: {row['failure']}")
            continue
        st.text(f"Original\nSubject: {row['subject']}\n\n{row['body']}")
        if row["edited_body"]:
            st.text(f"Edited\nSubject: {row['edited_subject']}\n\n{row['edited_body']}")
