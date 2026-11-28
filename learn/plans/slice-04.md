# Slice 4 - Drafts and review screen

## What this slice builds

A Store with Verdict **Contact** gets a short **Draft**: a first email from the Seller's rep to the
Store's team. The AI writes it; **code checks it** (under 90 words, mentions at least one checked
Signal) before anyone sees it. A small Streamlit page then shows each Draft so a human can approve,
edit or reject it. Both the AI's version and the edited version are saved. **Nothing is sent.**

`uv run python -m storescout.judge https://graza.co --read --draft`
`uv run streamlit run storescout/review.py`

| File | Job |
|---|---|
| `storescout/draft.py` (new) | Prompt, `Draft` shape, the two checks, one retry, save to `drafts` table |
| `storescout/judge.py` | `--draft` flag: after a Contact Verdict, ask for a Draft and save it |
| `storescout/review.py` (new) | Streamlit review page: approve / edit / reject |
| `tests/test_draft.py` | 3 tests with a fake model (no network) |
| `pyproject.toml` | Add `streamlit` (free) |

## How data moves

```mermaid
flowchart LR
    J[judge: Verdict] -- Contact only --> P[Facts list: tool names + kept Read Signals]
    P --> M[Model writes subject + 3 lines]
    M --> C{Code: under 90 words? mentions a fact?}
    C -- pass --> D[(drafts: original)]
    C -- fail, once --> M
    C -- fail twice --> X[No Draft, reason saved]
    D --> R[Review page] --> H[Human: approve / edit / reject]
    H --> D2[(drafts: status + edited text)]
```

## How "uses a checked Signal" is checked

The model is given a numbered **facts list** built only from checked things: tools found by code
("uses Judge.me reviews") and kept Read Signals ("sells olive oil", "no returns, perishable food").
It must reply with the fact it used. Code checks that fact is on the list **and** that its key words
appear in the Draft. A Draft about something not on the list is rejected, the same idea as the
Evidence check in slice 3.

## Options

| Choice | Option | Good | Bad | Chosen? |
|---|---|---|---|---|
| Greeting and sign-off | **Code adds "Hi {Store} team," and "The {Seller} team"** | No personal name can get into them; fewer words for the AI | Reads a bit plain | **Yes** |
| | AI writes the whole email | Warmer | Might invent "Hi Sarah" | No |
| A Draft fails a check | **Retry once, telling the model what failed; then no Draft** | Usually fixes "too long"; at most 2 calls per Contact Store | One extra call sometimes | **Yes** |
| | Reject at once | Simplest | Many Contact Stores may end with no Draft | No |
| Which Stores get Drafts now | **Only Stores you judge with `--read --draft` (3-5 real ones)** | Batch stays code-only until slice 5 (quota); enough to test the screen | No full list of Drafts yet | **Yes** |
| | Add the reader to the batch now | All Drafts at once | That is slice 5's job; ~500 calls | No |
| Where review results live | **`drafts` table in the same SQLite file** | One query joins Draft, Verdict and cost | None worth noting | **Yes** |
| Review screen | **Streamlit (code rule)** | Python only, ~60 lines | Basic look (slice 8 polishes) | **Yes** |

## Tests (fake model, saved pages)

1. A Draft over 90 words is rejected (after its one retry).
2. A Draft that uses no fact from the list is rejected.
3. A Maybe or Skip Store gets no Draft, and the model is never called.

Then 3-5 real Stores end to end with Gemini, and you review their Drafts on the screen.
