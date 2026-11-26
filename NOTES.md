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
