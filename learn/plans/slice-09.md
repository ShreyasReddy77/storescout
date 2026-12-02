# Slice 9 - Ship gate

## What this slice builds

No new features. It turns the finished work into something a founder can judge in one minute,
and gets you ready to explain it.

| Part | What it is | Who does it |
|---|---|---|
| `README.md` | One sentence + one real number (36 of 50), the comparison table, a demo screenshot, "Design decisions", "Where it fails" | Claude |
| Launch video | About 20 s, made with `/brag-slim` from the real app and real numbers (decision 51) | **You install the plugin**, Claude makes it, **you approve** |
| `INTERVIEW.md` | 15 likely questions, no answers | Claude writes, **you answer in a `drill`** |
| `learn/STUDY-GUIDE.md` | One page: pitch, problem, diagram, top 5 decisions, real numbers, 3 failures, 10 questions | Claude |
| Privacy review | Go through `CLAUDE.md`, `learn/`, `demo/run-2026-11-28.json` together; you pick what stays public | **You decide** |
| Go live | Make the repo public, create a Streamlit Community Cloud account, deploy the demo | **You click**, Claude guides |

Why it is needed: today the README says "Work in progress". A founder who opens the repo sees
nothing. The numbers, the honest failures and the demo are the proof of work; this slice puts
them on the front page.

## How it flows

```mermaid
flowchart LR
    C[demo/comparison.json<br/>WHERE-IT-FAILS.md<br/>learn/DECISIONS.md] --> R[README.md]
    A[demo app] --> S[screenshot] --> R
    R --> P{privacy review<br/>you decide}
    P --> G[repo public] --> D[demo on Streamlit<br/>Community Cloud]
    D --> V[/brag launch video<br/>you approve]
```

## Options

| Choice | Option | Good | Bad | Chosen? |
|---|---|---|---|---|
| Headline number | **"36 of 50 Verdicts match the Answer key" (Flash-Lite, StoreScout full)** | Real, the best-measured row, every Store judged | Needs the next line to say Groq full lost on all 50 (22 vs 30) | **Yes** |
| | "+11 Stores over AI-only" | Shows the gain | Less clear on its own | No (goes in the table) |
| Demo picture | **Screenshot taken by code from the real app** | Repeatable, no tool to install | Doesn't move | **Yes** |
| | GIF | Moves | Needs a screen recorder; the /brag video covers motion | No |
| README length | **Short: table + 5 top decisions + 3 failures, links to the full files** | Read in 2 minutes | Detail is one click away | **Yes** |
| | Everything inline | One place | Nobody scrolls 600 lines | No |
| `CLAUDE.md` and `learn/` | **You decide in the review**; my suggestion: keep `learn/` (shows how you learned), trim the budget and background lines from `CLAUDE.md` | Honest, shows the process | Some personal detail public | Your call |
| Google Fonts | Keep (visitors' browsers ask Google for the font) or drop to the system font | Keep: looks as built. Drop: no third party sees visitors | | Your call |

## Not in this slice

- No new features, no code changes except what the privacy review asks for.
- I do not make the repo public, create accounts, install plugins, or post. Those are yours.

## Done when

README, the launch video, INTERVIEW.md and STUDY-GUIDE.md are written with real numbers only; the privacy
review is done and you have made the repo public and deployed the demo; walkthrough and quiz done;
Friday post topic suggested; ticket #11 closed.
