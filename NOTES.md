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
