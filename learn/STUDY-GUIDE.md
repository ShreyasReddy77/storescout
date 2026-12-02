# StoreScout study guide (one page)

## 30-second pitch

"Startups that sell tools to online stores waste time on Stores that already have their tool or
don't need it. StoreScout reads each Store's own pages and says Contact, Maybe or Skip, with a
quote for every reason, plus a short email draft a human approves. I measured it: against a
50-Store Answer key it got 36 Verdicts right, where the same free AI working alone got 25. On a
bigger model it lost, because of a free-tier request limit, and I published that too."

## The problem

A Seller (say, an AI support tool for Shopify stores) wants Stores that are on Shopify, have no
helpdesk or chat tool yet, sell physical goods and get a lot of support questions. Checking that
by hand means opening several pages per Store. Asking an AI is fast but it invents things: in the comparison,
plain AI kept 24 claims that were not on the page.

## The architecture

```mermaid
flowchart LR
    S[Store pages<br/>fetch.py] --> T[Tech Signals by code<br/>signals.py]
    S --> R[AI reader loop<br/>reader.py]
    R --> C[Evidence check by code]
    T --> V[Checklist + Verdict<br/>judge.py]
    C --> V
    V --> D[Draft + checks<br/>draft.py]
    D --> H[Human review<br/>review.py]
    R & D --> G[AI gateway llm.py<br/>cache, retry, log]
```

## The five most important decisions

| # | Decision | One-line reason |
|---|---|---|
| 1 | Code finds tools and checks facts; AI only reads and writes | A checkable fact should never be a guess |
| 20 | Every AI quote must be on the page it names, checked by code | Turns trust into a yes/no test |
| 18 | Hand-written agent loop, plain JSON, at most 4 calls a Store | I can explain every line; the cap fits the free quota |
| 31 / 40 | Separate Answer key (headless browser + bigger model), frozen before scoring | The system doesn't mark its own exam |
| 46 | Marking is plain counting, no AI, tested | Repeatable, free, anyone can recount |

## The real numbers

| | |
|---|---|
| StoreScout full, Gemini Flash-Lite | **36 of 50** correct, 0 Made-up claims kept |
| AI does everything, same model | 25 of 50, 24 Made-up claims kept |
| StoreScout full, Groq gpt-oss-120b | 22 of 50 (19 not judged: 8k-token cap); 22 of 31 on Same Stores |
| AI does everything, Groq | 30 of 50; 20 of 31 on Same Stores |
| Judge vs my spot checks | 8 of 10 agree |
| Full run | 101 Stores, 95 judged, Contact 40 / Maybe 17 / Skip 38, 39 Drafts, 250 calls, $0 |

## Three things that did not work

1. **Late-loading chat tools.** A plain download misses tools a script adds after the page loads,
   so StoreScout said Contact to 3 Stores that already pay for a helpdesk (4 wrong Verdicts in all).
2. **Groq's 8,000-token cap.** The reader keeps every page in one conversation, so 19 Stores were
   refused. Fix: trim page text per request. Not done, to keep the measured run unchanged.
3. **A menu label read as Evidence.** The first real run gave Contact on the quote "Store Locator".
   Fixed in the prompt (open the FAQ first; a menu label is not a sign), decision 23.

## Ten most likely questions

From `INTERVIEW.md`: 1 (pitch), 2 (why build it), 3 (one Store end to end), 4 (AI vs code split),
5 (made-up quotes), 7 (Answer key), 8 (losing on Groq), 10 (judge is the same model), 12 (most
expensive mistake), 14 ($0 and rate limits).
