# Models

Both are free tiers. Spend is zero. Every call goes through `storescout/llm.py`, which pins these
exact model names (not "-latest" aliases, so a run can be repeated with the same model).

| Role | Model | Provider | Free limits | Where checked |
|---|---|---|---|---|
| Main worker, the "small" model | `gemini-3.5-flash-lite` | Google AI Studio | 15 requests/min, 250,000 tokens/min, 500 requests/day | AI Studio dashboard (Rate limits page, free tier), checked by Shreyas 26 Nov 2026 |
| "Large" model and the judge, only on the 50 Answer-key Stores | `openai/gpt-oss-120b` | GroqCloud | 1,000 requests/day and 8,000 tokens/min (from Groq's response headers); about 200,000 tokens/day (Groq limits page) | Headers read 26 Nov 2026; daily token cap from plan research 25 Nov 2026 |

## Notes

- **Why the newest Flash-Lite:** on 26 Nov 2026 the Gemini model list offered `gemini-2.5-flash-lite`,
  `gemini-3.1-flash-lite` and `gemini-3.5-flash-lite`. The newest stable (non-preview) one was chosen.
- **500 requests/day on Gemini** caps a full 100-Store run at about 5 AI calls per Store per day.
- **8,000 tokens/min on Groq** is the tightest limit: one Store's pages can be several thousand tokens,
  so judge runs must go slowly. The gateway's retry (2s, 4s, 8s, 16s) handles short bursts; long runs
  need a delay between Stores.
- `gpt-oss-120b` is a reasoning model: it spends output tokens "thinking" before it answers. A
  one-word reply used 43 output tokens. Count that when estimating the daily token budget.
- First real calls (26 Nov 2026): Gemini 2.6 s, Groq 0.5 s, cached repeats under 3 ms. Cost $0.
- If free limits block the final measured run, the one-time budget (a small sum) is for credits
  only, and only after asking Shreyas. Paid prices then go in `PRICES_USD_PER_MILLION` in `llm.py`.
