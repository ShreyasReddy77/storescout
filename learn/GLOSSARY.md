# Technical glossary

Technical words in plain English, each with an example from StoreScout. (Business words live in
`GLOSSARY.md` at the root.)

| Term | Plain English | Example in StoreScout |
|---|---|---|
| **AI gateway** | The one door every AI call goes through | `storescout/llm.py`: the receptionist with a notebook and a diary |
| **Cache** | Saved answers, so a repeated question isn't asked again | `llm_cache` table, the notebook. A repeat call took 0.9 ms instead of 2,577 ms |
| **Cache key** | The title of a notebook page, used to find a saved answer | Built from which AI + the question + settings. Leaving out "which AI" made Groq get Gemini's answers |
| **Hash (SHA-256)** | Turns any text into a fixed-length fingerprint; same text, same fingerprint | `cache_key()` hashes the request so the page title is short and exact |
| **Rate limit** | A provider's cap on how fast or how much you can ask | Groq: 1,000 requests/day, 8,000 tokens/min. Going over returns error 429 "too many requests" |
| **Backoff** | Waiting longer after each failed try | 2 s, 4 s, 8 s, 16 s, then give up after 5 tries |
| **Retry** | Trying the same call again after a failure | Only on rate limits; counted in the `attempts` column |
| **Token** | A small piece of a word; AI usage and limits are counted in tokens | "Reply with the single word: ready" was 8 input tokens to Gemini |
| **Latency** | How long the caller waited for an answer | `latency_ms` in `llm_calls`; includes any backoff waits |
| **Reasoning model** | A model that "thinks" (spends hidden output tokens) before answering | `gpt-oss-120b` used 43 output tokens to say "ready" |
| **Fake provider** | A pretend AI used in tests so they cost nothing and never touch the internet | `FakeProvider` in `tests/test_llm.py` always answers "Hello!" |
| **Seam** | The outside edge of a part, where tests check it without looking inside | Tests call `Gateway.complete()` and read `call_log()`; they don't poke at internals |
| **OpenAI-compatible API** | Different providers accepting the same request format | Gemini and Groq both work with the `openai` client; only `base_url` changes |
| **`.env` file** | A local file holding secret keys, never committed to git | `GEMINI_API_KEY`, `GROQ_API_KEY` |
| **robots.txt** | A sign on a website's door saying which bots may read which pages | One per **address**: allbirds.com and www.allbirds.com each have their own, so we read both |
| **Redirect** | A website saying "not here, go to this address instead" | allbirds.com sends us to www.allbirds.com |
| **User agent** | The name a program gives when it asks for a page | `StoreScout/0.1 (research project; +github link)`: honest, not pretending to be a browser |
| **Page source (raw HTML)** | The full text a browser downloads, including hidden script lines | allbirds: 873,775 characters; where clues like `cdn.shopify.com` live |
| **Clean text** | Only the words a shopper sees; scripts and tags removed | allbirds: 93,690 characters (about 9x smaller); what the AI reader will use |
| **Fingerprint** | A clue text that proves a Store uses a tool | `gorgias.chat` means Gorgias; listed in `fingerprints.yaml` |
| **YAML** | A plain-text settings file that people can read and edit | `sellers/ai_support.yaml` holds the Checklist |
| **Mock transport (fake web server)** | A pretend internet for tests, serving saved pages | `httpx.MockTransport` in `tests/test_judge.py` |
| **Batch run** | Doing the same job for every item in a list, one after another | `batch.py` judges all 101 Stores in `stores.csv` |
| **`run_id`** | A label stamped on every row of one run, so runs never mix | The start time, e.g. `2026-11-27T10:07:54`; the database holds 4 runs of the same 101 Stores |
| **Commit** | Telling the database "save this for real now"; anything not committed is thrown away on a crash | `db.commit()` after every Store, so a crash at Store 60 keeps 59 |
| **Validation** | Checking data has the right shape before using it | pydantic rejected `category: snacks` because only six categories are allowed |
| **HTTP status code** | A website's three-digit reply to a request | 429 = "too many requests" (Bombas), 403 = "forbidden" (Manscaped and 3 others) |
| **Agent loop** | A loop where the AI picks the next action, code does it and shows the result, until the AI says it is done | `read_store()`: the model says "open the FAQ", code fetches it, the model reads it, then says "finish" |
| **JSON** | A plain-text format for labelled data that code can read | `{"action": "open", "url": "https://www.graza.co/pages/faqs"}` |
| **Tool calling** | A built-in provider feature where the model asks your code to run a named function | Not used: it would mean rewriting `llm.py` and its cache (decision 18) |
| **Step limit** | The most turns the agent gets before it must stop | 3 extra pages, at most 4 model calls per Store, so 100 Stores fit in Gemini's 500 a day |
| **Prompt** | The instructions and text sent to the model | `INSTRUCTIONS` in `reader.py`; adding "open the FAQ first" made graza.co's reader open `/pages/faqs` |
| **Normalise (whitespace)** | Tidying text the same way on both sides before comparing | `normalise()` turns "oil   in" and a line break into single spaces, so a real quote is not wrongly dropped |
| **Fake model** | A pretend AI that gives scripted replies, so tests cost nothing | `FakeModel` in `tests/test_reader.py`: "open the FAQ", then "finish with these 3 notes" |
| **Facts list** | A numbered list of checked facts handed to the model, which must say which one it used | graza.co's fact 4: "support_load: non-returnable perishable food products..." |
| **Key words** | The words of a fact that must show up in the email (4+ letters, filler removed); at least half must appear | Fact 4 has 7; the real Draft has 6 (not "managed"), so it passes; 3 would fail |
| **Whole-word match** | Finding a word only when it stands alone, not inside another word | "oil" is not found inside "toilet" (`mentions()` in `draft.py`) |
| **Retry with feedback** | Asking the model again and telling it exactly what was wrong | "It is 120 words...; it must be under 90 words. Try again." At most 2 calls |
| **Streamlit** | A Python library that turns a script into a web page with buttons and text boxes | `review.py`: Approve, Edit, Reject; `uv run streamlit run storescout/review.py` |
| **Package (installable)** | A folder of code Python can import from anywhere once installed | `uv sync` installs storescout into `.venv`, so Streamlit can import it |
| **Search path** | The list of folders Python looks in for `import` | Streamlit starts in `storescout/`, so without the package `import storescout` failed |
| **Headless browser** | A real Chrome that code drives, with no window on screen | `run_tools()` opens each Answer-key Store and records every script it loads: 122 for Lunchskins |
| **Network tab** | The part of Chrome's tools (F12) that lists everything a page downloads | Filter `gorgias` on tarte.com shows Gorgias even though no chat bubble appears |
| **Answer key / judge** | The correct-answers sheet, built by a separate, bigger model so StoreScout can't mark its own exam | Groq `gpt-oss-120b`: Contact 6, Maybe 17, Skip 27 on 50 Stores |
| **Spot check** | A human checking a few of the judge's answers by hand | 10 cards; the judge agreed with me on 8 |
| **Fixed seed** | A starting number for "random" so the same random pick comes out every time | `pick_stores()` picks the same 50 on every run, so nobody can say they were hand-picked |
| **run_id / resume** | A label for one run; re-running with it carries on where it stopped | `--run-id 2026-11-28T11:11:02` re-judged only the 4 Stores with no result |
| **503 (server busy)** | The model provider's "overloaded, try later" reply | 4 Stores (Soko Glam, Cecred, Chamberlain Coffee, OtterBox) on the first pass; fine on the re-run |
| **Double negative** | A question where "No" means "yes, it has one" | "Free of a support tool? No" = it has one; the spot-check screen now asks "has a support tool?" |
| **Export** | Copying chosen data out of the private database into a file meant to be shared | `uv run python -m storescout.export 2026-11-28T11:11:02` writes `demo/run-2026-11-28.json` |
| **Redact (black out)** | Replacing private text with a marker before sharing | "email [email removed] within 30 days" in Lunchskins' quote (19 places in the run) |
| **Regular expression (regex)** | A pattern that finds text of a certain shape | `PHONE` in `export.py` finds 877-404-6763 but not `?v=1732801234` (no dashes) |
| **Replay** | Showing saved results again instead of computing them live | `demo.py` shows the 28 Nov run; no AI call, no API key |
| **Session state** | Streamlit's memory between clicks (each click re-runs the whole script) | `st.session_state["open"]` remembers which Store you opened |
| **AppTest** | Streamlit's way to run a page from code and click its buttons, no browser | Used once to open all 101 Stores and check none crashed |
| **Approach (a "student")** | One way of doing the job, sat on the same 50-shop exam | A: AI does everything; B: StoreScout full (all parts on); C: StoreScout without the proof check |
| **Run vs score** | Run = students answer and answers are saved; score = marking, which only reads saved answers | Breaking C's function and running score still showed 34: the old sheets were re-marked |
| **Exact-match false alarm** | A true quote thrown away because one character differs | Bruvi: "Bruvi expertly brews..." vs the page's "Bruvi® expertly brews..." |
| **Rescued call** | A Groq reply taken from the end of its reasoning because the answer field was blank | `from_reasoning = 1` in `llm_calls`; counted per shop in `comparison_results.rescued_calls` |
| **Theme file** | A settings file that sets an app's colours and fonts without code | `.streamlit/config.toml`: teal `#0f766e`, Inter font |
| **Badge** | A small coloured label | Contact green, Maybe orange, Skip grey; Yes green, No red |
| **Pop-up (dialog)** | A box drawn on top of the page | Open on a card shows the Store in `st.dialog`, right where you are on a phone |
| **SVG** | A picture written as text (shapes and colours), so code can draw it | `storescout/assets/logo.svg`; `avatar()` draws each letter circle |
| **CSS** | Rules for how a web page looks | `CARD_STYLE`: coloured stripe, hover lift, 0.3 s fade-in |
| **crc32 vs hash()** | Both turn text into a number; crc32 gives the same number every time, Python's `hash()` changes each time the program starts | `avatar()` uses crc32, so Graza keeps its colour after a restart |
| **Silent failure** | A break that shows no error and just gives a wrong screen | Renaming "Contact" in `VERDICT_BADGES`: no error, the 40 Contact Stores vanish, tests pass |
| **README** | The front page of a GitHub repo; often the only file a founder reads | Opens with 36 of 50, then the comparison table, then the screenshot |
| **Git history** | Every commit ever made, kept in the repo; deleting a file only hides it from the newest one | If `learn/` is deleted before going public, old commits still show it unless history is rewritten |
| **Cherry-picking** | Showing only the numbers that look good | Showing Groq's Same Stores 22 of 31 without the 22 of 50 would hide 19 failures |
