# Notes

Running log of what was tried and what did not work.

- 25 Nov 2026: Project reshaped from a personal job-search agent into StoreScout (store prospecting
  for Sellers of Shopify tools). Headline changed from features to a measured comparison of approaches.
- 26 Nov 2026: Slice 0. Gemini's model list had moved past 2.5: picked `gemini-3.5-flash-lite`
  (newest stable Flash-Lite). Groq's headers show 8,000 tokens/min, tighter than expected; judge
  runs will need a delay between Stores. The openai client's own retries are turned off
  (`max_retries=0`) so all retrying happens in our gateway and shows in the log.
