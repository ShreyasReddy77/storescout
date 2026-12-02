# Slice 8 - Make it look good

## What this slice builds

Same app, same data, same numbers. Only how it looks changes, so a founder gets it in 10 seconds.

| Part | Now | After |
|---|---|---|
| Theme | Streamlit's default grey and red | Own colours and font in `.streamlit/config.toml` |
| Store list | 101 plain buttons with only a name | **Store cards**: name, coloured Verdict badge, one-line reason, Open button |
| Answers | ✅ ❌ ❔ emoji | Coloured badges: **Yes** green, **No** red, **Can't tell** grey |
| Verdict | A plain heading | Coloured badge: **Contact** green, **Maybe** orange, **Skip** grey |
| Top of the page | Two lines of text | A row of 4 counts (Contact 40, Maybe 17, Skip 38, Not judged 6) |
| "How well it works" | Only a table | The headline number on top, then the table |
| Phone width | Never checked | Checked with real screenshots at phone and laptop width |

Why green Yes and red No is honest here: every Checklist question is written so **Yes is good for
the Seller** ("Is the Store *free of* a helpdesk tool?"). So green always means "pushes toward
Contact", even on the double-negative support line.

Why it is needed: the demo is the first thing a founder opens. Plain buttons and emoji look like a
homework project; the cards and colours make the Verdict and its reason readable at a glance.

## How data moves (unchanged, only the last box changes)

```mermaid
flowchart LR
    J[demo/run-*.json<br/>demo/comparison.json] --> D[demo_data.py<br/>checks the shape]
    D --> A[demo.py<br/>cards, badges, tabs]
    T[.streamlit/config.toml<br/>colours, font] --> A
    A --> S[screenshots at 390 px and 1280 px<br/>checked by Claude, shown to you]
```

## Options

| Choice | Option | Good | Bad | Chosen? |
|---|---|---|---|---|
| How to style | **Streamlit's own tools: theme file, `st.badge`, bordered containers** | Survives Streamlit updates; no HTML, so Store page text can never break the page | Less control over exact looks | **Yes** |
| | Custom HTML and CSS pasted into the page | Any look we want | Breaks when Streamlit renames its internals; Store text must be escaped by hand or it can inject HTML | No |
| | Leave Streamlit (React, Next.js) | Best looks | The spec says stay in Streamlit; weeks of work, nothing to do with AI | No |
| Colour of No | **Red, because Yes always helps the Seller** | One rule everywhere | Must stay true if a Checklist is ever written the other way | **Yes** |
| | Colour by "did this line help Contact" | Always right | Needs a new field per line; same result today | No |
| Phone width | **Rely on Streamlit stacking columns, check with screenshots** | No extra code | Must be re-checked when the layout changes | **Yes** |
| Tests | **No new tests (not one of the three seams); all existing tests must still pass** | Follows our rule | Looks are checked by eye, not by a test | **Yes** |

## Not in this slice

- **Redeploy**: the ticket lists it, but decision 36 moved deploying to the ship gate (slice 9),
  after the privacy review and making the repo public. I will tick it off there.
- No new features (no search box, no filters): the spec does not list them.

## Done when

Theme, Store cards and coloured Answers and Verdicts are in, screenshots at phone and laptop width
look right, every existing test passes, and the learning loop is done.
