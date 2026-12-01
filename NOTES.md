# Notes

Running log of what was tried and what did not work.

- 25 Nov 2026: Project reshaped from a personal job-search agent into StoreScout (store prospecting
  for Sellers of Shopify tools). Headline changed from features to a measured comparison of approaches.
- 26 Nov 2026: Slice 0. Gemini's model list had moved past 2.5: picked `gemini-3.5-flash-lite`
  (newest stable Flash-Lite). Groq's headers show 8,000 tokens/min, tighter than expected; judge
  runs will need a delay between Stores. The openai client's own retries are turned off
  (`max_retries=0`) so all retrying happens in our gateway and shows in the log.
- 26 Nov 2026: Slice 1. Code review found that following redirects automatically skipped the
  robots.txt check on the host we were redirected to (allbirds.com redirects to www.allbirds.com).
  Redirects are now followed by hand, checking robots.txt at every hop; a test guards it.
  robots.txt is now saved on disk too, so a fully cached re-run makes zero requests. Five reviews
  fingerprints were bare domains that would also match ordinary links; tightened, but the new
  patterns are not yet checked against real Stores (slice 2).
- 26 Nov 2026: Slice 2. First batch run over `stores.csv` (101 entries, run `2026-11-26T14:04:38`):
  95 judged (Maybe 57, Skip 38, Contact 0 because the reading lines are still Can't tell),
  0 blocked by robots.txt, 6 fetch failures: 5 bot shields refusing our honest user agent
  (403 on Rebecca Minkoff, Manscaped, Billie, United By Blue; 429 on Bombas, on the very first
  request) and 1 dead domain (the-outrage.com). All 5 Non-shops came out Skip. 89 of 95 judged
  Stores run on Shopify. A re-run made zero requests (checked with a fetcher whose network
  raises an error) but still took about 2 minutes: the case-insensitive search of 24 tools'
  clues over pages of up to ~1 MB is the slow part (~0.25 s per Store). Failures are now saved
  on disk like pages, so a re-run does not knock on a site that refused us; delete its folder in
  `data/pages/` to retry.
- 26 Nov 2026: Slice 2 reviews-clue check (the tightened clues from slice 1). Okendo's
  `cdn-static.okendo.io` also matches Okendo's *referrals* script, so Bruvi is counted as having a
  reviews app on referrals alone (Soko Glam and Then I Met You also have Yotpo, so no change for
  them). Yotpo matched only a `dns-prefetch` hint (not a loaded script) on Rare Beauty and Velvet
  Caviar, and Pipcorn's Yotpo loader has an empty id. To decide with Shreyas in the walkthrough.
- 27 Nov 2026: Correction to the entry above. After narrowing Okendo's clue to `okendo-reviews` /
  `okendo.io/reviews-widget`, a re-run changed **no** Answers: Bruvi, Soko Glam and Then I Met You
  all load Okendo's reviews widget too. The referrals script was only the *first* match, so it was
  what the Evidence showed. Mistake: I judged from the snippet, which shows one match, instead of
  searching the whole saved page. The narrower clue stays: the Evidence now quotes the reviews
  widget, and a Store with referrals only would no longer count (a test guards it).
- 27 Nov 2026: Slice 3, first real AI reader run (graza.co, Gemini Flash-Lite, 1 model call):
  Contact, 3 Read Signals kept, 0 Made-up claims dropped. But the reader finished on the home
  page without opening the FAQ (`/pages/faqs` was in the link list it was shown, 22 links in all),
  and its only support-load sign was the quote "Store Locator". The quote is really on the page,
  so the Evidence check keeps it: the check proves a quote exists, not that it means what the
  model says. One weak quote is enough to answer heavy support load Yes. For "Where it fails";
  to decide with Shreyas whether to change the prompt (e.g. "open the FAQ or returns page first").
- 27 Nov 2026: Prompt change after the run above (Shreyas chose "fix now"): the reader is told to
  open the FAQ, help, shipping or returns page before finishing, and that a menu or link label
  alone ("FAQ", "Store Locator") is not a support-load sign. Re-run on graza.co (2 model calls):
  it opened `/pages/faqs`, and its support-load quote is now a real policy ("we are not able to
  accept returns whereas Graza is a perishable food product"). Still Contact, 0 Made-up. Open
  doubt: a no-returns policy may mean *less* support work, not more; the model counted it as load.
  Also: its price_range quote is a 300-character run of product cards spread over many lines; the
  whitespace-collapsing check passes it, which is right, but it is not a tidy quote.
- 28 Nov 2026: Slice 4, first real Drafts (Gemini Flash-Lite). Judged 4 Stores with
  `--read --draft`: graza.co, beardbrand.com and puravidabracelets.com were Contact and each got a
  Draft that passed every check on the first try; tattly.com was Maybe (support load Can't tell),
  so no Draft and no Draft call. Today's log: 15 Gemini calls (10 new, 5 cache hits), 37,400 input
  and 1,554 output tokens, $0. Weak spots seen: the graza Draft calls the Seller's product "our
  Shopify AI tool" (passes, since Shopify is a found fact); the Pura Vida Draft builds its whole
  pitch on "free shipping over $50", a thin sign of support load.
- 28 Nov 2026: Known gaps in the Draft checks (code review), for "Where it fails": (1) "no
  personal names" is only a prompt rule for the subject and three lines; code adds the greeting and
  sign-off, but "Sarah, loved your FAQ" would pass. (2) The facts list includes the platform, so a
  Draft whose only fact is "your Shopify store" passes; it is checked, but not Store-specific.
  (3) Human edits on the review screen are saved as typed and never re-checked. (4) Tool names that
  are everyday words (Gladly, Drift, Stamped) are only caught with a capital letter.
- 28 Nov 2026: `uv run streamlit run storescout/review.py` failed with "No module named
  'storescout'". Streamlit puts the script's own folder (`storescout/`) on Python's search path,
  not the project folder, so `from storescout.draft import ...` found nothing. `python -m` and
  pytest worked because they start from the project folder. Fix: a `[build-system]` (hatchling) in
  `pyproject.toml`, so `uv sync` installs storescout into `.venv` and it imports from anywhere.
- 28 Nov 2026: Re-running `--draft` on a Store whose Draft was rejected brings back the same Draft
  word for word (cache hit, $0) as a new pending row; the rejected row is kept. Nothing tells the
  model "this was rejected", so a reject does not lead to a better Draft. Gap for "Where it fails".
- 28 Nov 2026: Slice 5 build. Caveats for slice 7 and "Where it fails" (from code review):
  (1) The Verdict Answer key uses StoreScout's own `decide()` rules, so a mistake in those rules
  would be wrong in the key and in StoreScout alike; the comparison cannot catch it. (2) The tool
  lines on the Answer key (Shopify, support tool, reviews app) come from the headless browser plus
  `fingerprints.yaml`, so a tool missing from that file is missed by both sides. (3) The spot-check
  cards show tool lines answered by code next to the judge's reading lines, so "judge agreement"
  partly measures the fingerprint file too; label it that way. (4) A judge quote that is not on its
  page is a Made-up claim and counts as Can't tell, as for the reader. (5) Left as is: the
  open-the-database helper now exists three times (batch, draft, answer_key) and parse-the-JSON-
  reply three times (reader, draft, answer_key); small enough to leave, worth one shared helper if
  a fourth appears.
- 28 Nov 2026: Full run `2026-11-28T11:11:02` (Gemini Flash-Lite, 101 Stores, about 15 minutes,
  under the 500/day limit). First pass: 91 judged; 10 not judged. Of those, 4 were Gemini `503`
  (server overloaded): `llm.py` retries only on rate limits, so they were saved as failures and a
  re-run skipped them; the log also called them "fetch failed". Fixed the label in `batch.py`
  ("model failed"); did not add 503 retries (not in the spec). Deleted the 4 rows and re-ran with
  `--run-id`: all 4 judged. Final: 95 of 101 judged, Contact 40, Maybe 17, Skip 38; 6 not judged
  (Bombas 429; Rebecca Minkoff, Manscaped, Billie, United By Blue 403; The Outrage DNS gone);
  0 blocked by robots.txt; 230 Read Signals kept, 16 Made-up claims dropped; 5 of 5 non-shops
  Skip; 250 Gemini calls (17 cached), 2.6 calls and 9,334 tokens per judged Store, 7.9 s per
  Store, $0. A 429 is treated as permanent (saved `.error` file); a later retry needs its
  `data/pages/<host>/` folder deleted. Gaps for "Where it fails".
- 28 Nov 2026: Answer key built. Headless browser: 50 of 50 opened. Groq judge (`gpt-oss-120b`):
  first run killed at Store 42 by Claude Code for low memory on the PC (not a judge error);
  re-run carried on from Store 43 as designed. Judge: Contact 6, Maybe 17, Skip 27; 13 Made-up
  claims caught; 54 Groq calls (3 cached), 162,258 input + 27,091 output tokens, $0.
  First look (slice 7 measures it properly): StoreScout (Flash-Lite) matches the key on 36 of 50;
  it says Contact on 17 of the 50 where the key says Contact on 6 (9 of its Contacts are Maybe in
  the key, 3 are Skip). Key Skips: StoreScout called 23 Skip, 3 Contact, 1 Maybe.
  The browser also sees support tools the plain download misses (Zendesk, Kustomer, Intercom).
- 28 Nov 2026: Spot checks, first pass: 6 of 10 agree. The card's `no_support_tool` line is a
  double negative ("free of a support tool? No" = has one) and was misread on evo. Screen now
  shows "has a support tool? Yes (Gladly)" (display only), the clicked mark, a progress bar and a
  Network-filter word per tool line. Judge weakness: on 2 of 10 cards (Health-Ade, Tarte) it gave
  no answer on the reading lines, so they became Can't tell.
- 28 Nov 2026: Spot checks final: **judge agreement 8 of 10 (80%)**. After the screen fix he
  re-checked Tarte (found Gorgias in Chrome's Network tab) and evo (has Gladly, so Skip is right)
  and changed both to agree. The 2 disagrees (Health-Ade, Kylie Cosmetics) are real judge misses
  on the reading lines (no answer, or Can't tell despite an FAQ page). Report as "the judge agreed
  with a human on 8 of 10 spot checks", next to the Verdict numbers. 10 is a small sample; say so.
- 28 Nov 2026: Answer-key gap found in the walkthrough: `tools_from_scripts` only looks at script
  addresses the browser recorded, not at the page's HTML. Lunchskins: StoreScout found Judge.me in
  the page source, the key says "no reviews app". Tools that sit inline in the page (no script
  address with their name) are missed by the key. Only `has_reviews_app` is affected so far, which
  is not an important line, so Verdicts are unchanged; count such lines in slice 7.
- 29 Nov 2026: Slice 7 build, first comparison run. Flash-Lite done for all 3 Approaches; Groq
  running in daily batches. StoreScout (full) on Flash-Lite replayed the 28 Nov run from the cache
  (102 calls, all cached, 0 Verdicts differed). First try at Groq: every call failed with
  `APIConnectionError` (a network drop on our side, a test call a minute later worked) and the run
  saved 50 + 50 "not judged" rows. Fixed: a lost connection now stops the run like a rate limit,
  nothing is saved for that Store; deleted the 150 rows and re-ran.
- 29 Nov 2026: Flash-Lite results (50 key Stores): AI does everything 25 correct, without the
  check 34, full 36. The check changed 2 Verdicts (Bruvi, Poly & Bark: Contact without it, Maybe
  with it, Maybe in the key). Biggest gap for full: 9 Stores StoreScout calls Contact where the
  key says Maybe; on 6 of them the judge gave no answer on support load at all, and on 3 its
  support-load quote failed the check. So part of the "error" is the key's, not StoreScout's. Tool
  lines: full 12 of 150 differ from the key: 5 support tools that load after the page (the plain
  download cannot see them; 3 of those become Skip-to-Contact errors) and 6 reviews apps written
  into the page that the key's script list misses (the Lunchskins gap, now counted). AI does
  everything: 43 of 150 tool lines wrong, mostly Can't tell on the reviews app and missed support
  tools; 24 of its 185 claims Made-up, 15 of them a Yes with no quote at all. StoreScout's 7 Made-up
  claims are mostly price quotes that join product-card text with "..." or change characters.
- 29 Nov 2026: Code review fixes. A tool quote that is part of a script address now passes the
  check for AI does everything (it was whole addresses only); its 59 saved rows were deleted and
  replayed from the cache ($0). The replay lost their measured times (a cached call is never
  timed), so the 59 times were put back from the call log (`llm_calls.latency_ms`, matched on the
  exact input and output tokens, each match unique). For this Approach the time is one model call;
  its pages were already on disk.
- 30 Nov 2026: Walkthrough trace on Bruvi (Flash-Lite) found a strict-check false alarm. The reader
  quoted "Bruvi expertly brews 7 different beverages..." but the page says "Bruvi® expertly
  brews...", so the Evidence check called it Made-up and full gave Maybe (sells physical goods
  Can't tell). The key also says Maybe, so full is counted correct, but for a shaky reason: Bruvi
  does sell brewers. Without the check gave Contact. AI does everything also failed the check
  there, by dropping one "$" ("Orders 50.01 - $199" for "Orders $50.01 - $199"). For WHERE-IT-FAILS:
  word-for-word matching catches invented quotes but also drops true ones with a missing symbol.
- 1 Dec 2026: Groq StoreScout run went from 5 to 25 of 50 (stopped at the daily limit on Poly &
  Bark, 194,777 of 200,000). New problem: 8 of the 25 are "not judged" with Groq error 413
  "Request too large ... tokens per minute (TPM): Limit 8000". The reader's conversation grows
  with every page it opens; on bigger Stores one request passes 8,000 tokens, which Groq's free
  tier refuses outright (not a wait-and-retry limit). Stores hit: Case-Mate, CÉCRED, Flipper,
  Goodr, Made In, McGee & Co., MVMT, Nickey Kehoe. Re-running will not fix them. So far Groq full
  is 13 of 50 correct (25 run) only because these count as wrong. Rescued (empty-answer) calls on
  Groq StoreScout: 31 of 64. Decision for Shreyas before more runs.
