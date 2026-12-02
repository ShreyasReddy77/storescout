# Decisions

## 1. Code finds tech facts; the AI only reads and writes (25 Nov 2026)

**Question:** Which parts of judging a Store should the AI do, and which should plain code do?

| Option | Good | Bad | Chosen? |
|---|---|---|---|
| AI does everything (reads the page, says which tools are installed, scores) | Least code to write | Can invent a chat widget that isn't there; costs tokens on every check; hard to test | No |
| Code does everything (patterns and keyword rules) | Free, exact, testable | Can't understand what a store sells or how messy its returns policy is | No |
| **Split: code finds Tech Signals and applies the Checklist; AI finds Read Signals (each with a quote that code checks) and writes reasons and emails** | Checkable facts are always right; the AI is used only where it's needed; every AI claim is verified | Two systems to build; the fingerprint list needs updating when tools change their scripts | **Yes** |

**What was given up:** a simpler single-AI design, and coverage of tools that aren't in the
fingerprint list.

**How I'd say it in an interview:** "I used the model only for reading and writing. Anything that
could be checked was checked by code, so the facts in a lead are either matched in the page source
or quoted from the page."

## 2. Proof-of-work demo instead of a sales campaign (25 Nov 2026)

**Question:** Should the project prove itself by pitching founders with lead lists, or by a public
demo?

| Option | Good | Bad | Chosen? |
|---|---|---|---|
| Use it for my own job search and send founders lead lists | Real reply numbers | Time spent finding and pitching founders; reply numbers would be small | No |
| **Hosted app replaying saved runs, plus a video of a live run** | Anyone can click it in 10 seconds; costs nothing to serve; can't be abused | No "real users" claim; numbers are accuracy, time and cost, not replies | **Yes** |
| Hosted app with live runs | Most impressive | Burns free-tier quota; open to abuse | No |

**How I'd say it in an interview:** "I measured it the way a sales team would judge it: how often it's
right, how long it takes, what it costs per store."

## 3. The measured comparison is the headline, not the features (25 Nov 2026)

**Question:** Similar tools already exist (Store Leads, BuiltWith, Clay). What makes this worth
building?

| Option | Good | Bad | Chosen? |
|---|---|---|---|
| Pivot to a "never done before" idea | Sounds novel | Loses 2 days; novelty without measurement still doesn't impress | No |
| Keep features as the headline, plus a second Seller | Simple | Looks like every other agent demo | No |
| **Headline = comparison of 3 approaches on 2 models against an Answer key, plus "Where it fails"** | Shows evaluation, reliability and cost judgement, which small AI teams struggle with most | Needs an Answer key; results may not flatter the design | **Yes** |

**What was given up:** the second Seller (reviews app).

**How I'd say it in an interview:** "The idea isn't new. What's new is that I measured how often each
approach invents facts, and picked the design from the numbers."

## 4. Free models: Gemini 3.5 Flash-Lite as the worker, Groq gpt-oss-120b as the large model and judge (26 Nov 2026)

**Question:** Which models, given spend must be zero?

| Option | Good | Bad | Chosen? |
|---|---|---|---|
| **Gemini 3.5 Flash-Lite (free)** | Newest stable Flash-Lite; about 500 requests/day | Smaller model | **Yes: main worker** |
| **Groq `openai/gpt-oss-120b` (free)** | Large and fast (0.5 s first call) | 1,000 requests/day, only 8,000 tokens/min | **Yes: large model and judge, 50 Answer-key Stores only** |
| Gemini Flash (free) | Stronger | About 20 requests/day | No |
| OpenRouter free models | Many choices | 50 requests/day; models vanish | No |

**What was given up:** the strongest models. Exact model names are pinned (no "-latest") so runs
can be repeated.

**How I'd say it in an interview:** "I used a small free model for the bulk work and a larger free
model only where quality mattered most, and I pinned exact model versions so my results are
repeatable."

## 5. One SQLite file for the cache and the call log (26 Nov 2026)

| Option | Good | Bad | Chosen? |
|---|---|---|---|
| **SQLite: `llm_cache` (answers) + `llm_calls` (one row per call)** | One file; totals are one SQL query | A little more code | **Yes** |
| A JSON file per answer | Very simple | Thousands of files; totals need a script | No |

**How I'd say it in an interview:** "Every call writes a log row, so cost and latency in the README
are a SQL query over real calls, not estimates."

## 6. One `openai` client for both providers (26 Nov 2026)

| Option | Good | Bad | Chosen? |
|---|---|---|---|
| **`openai` client with a different `base_url` per provider** | One code path; swapping models is a name change | Only features both providers support | **Yes** |
| Each provider's own package | Every provider feature | Two code paths to test and explain | No |

**How I'd say it in an interview:** "Both providers speak the OpenAI format, so one client covers
both and comparing models is a one-word change."

## 7. Our gateway does all retrying; the library's own retries are off (26 Nov 2026)

| Option | Good | Bad | Chosen? |
|---|---|---|---|
| **`max_retries=0` in the client; gateway waits 2, 4, 8, 16 s, gives up after 5 tries** | Every retry is ours, counted in `attempts`, testable with a fake sleep | We wrote the loop ourselves | **Yes** |
| Let the `openai` library retry | No code | Hidden retries the log can't see | No |

**How I'd say it in an interview:** "I wanted every retry visible in my logs, so the retry loop is
mine and tested, not hidden inside a library."

## 8. Never cache an empty answer (26 Nov 2026, from code review)

**Question:** `gpt-oss-120b` is a reasoning model; it can spend all its tokens thinking and return
no text. What then?

| Option | Good | Bad | Chosen? |
|---|---|---|---|
| Cache whatever comes back | Simple | An empty answer is reused forever, silently spoiling every re-run | No |
| **Raise `EmptyReply`, log it, don't cache** | The failure is visible and the next run tries again | Callers must handle one more error | **Yes** |

**How I'd say it in an interview:** "A cache makes mistakes permanent, so I only cache answers that
are actually usable."

## 9. Fetch with `httpx` and read the raw source, not a hidden browser (26 Nov 2026)

| Option | Good | Bad | Chosen? |
|---|---|---|---|
| **`httpx` (plain download of the page)** | Small, fast, easy timeouts; tool scripts on Shopify Stores are mostly in the raw source | Misses tools that load only after other scripts run | **Yes** |
| Headless browser (Playwright) | Sees everything a real browser sees | Heavy and slow; a big install for 100 Stores | No (revisit if slice 2 shows misses) |
| Python's built-in `urllib` | No package | Clumsy errors and redirects | No |

**How I'd say it in an interview:** "Most store tools leave a script tag in the raw HTML, so a plain
download finds them fast; I'd only add a real browser if the measured misses justified it."

## 10. Follow redirects by hand and check robots.txt at every hop (26 Nov 2026, from code review)

| Option | Good | Bad | Chosen? |
|---|---|---|---|
| Let `httpx` follow redirects automatically | No code | Only the first address's robots.txt is checked; allbirds.com -> www.allbirds.com would skip the second | No |
| **Follow each redirect ourselves, check robots.txt for every address** | Never reads a page a Store asked bots not to read; a test guards it | About ten more lines | **Yes** |

**How I'd say it in an interview:** "Code review caught that an automatic redirect skipped the
robots check on the new address, so the scraper could have been rude without anyone noticing. Now
every hop is checked, and a test proves it."

## 11. Save pages and robots.txt on disk as files (26 Nov 2026)

| Option | Good | Bad | Chosen? |
|---|---|---|---|
| **Files in `data/pages/<address>/` (`.html` raw source, `.txt` visible words, `.url` real address, `robots.txt`)** | Easy to open and inspect; a re-run makes zero requests (measured: 0 for allbirds) | Many small files; a Store that blocks us later isn't noticed until the saved copy is deleted | **Yes** |
| SQLite (like the AI cache) | One file | Hard to eyeball a page | No |
| Re-download robots.txt every run | Notices new blocks at once | Re-runs cost requests and crash offline | No |

**How I'd say it in an interview:** "Every page is fetched once and saved, so experiments re-run for
free and offline."

## 12. Tool clues and the Seller's Checklist live in YAML files (26 Nov 2026)

| Option | Good | Bad | Chosen? |
|---|---|---|---|
| **`fingerprints.yaml` (24 tools) and `sellers/ai_support.yaml`** | Adding a tool or a Seller is editing a list, not code; the Seller file is checked for typos when it loads | Needs `pyyaml` | **Yes** |
| Python dicts in code | No package | Every change is a code change | No |

**How I'd say it in an interview:** "The Seller's rules are data, so a second Seller is a new file,
and a typo in it fails loudly at load time instead of silently changing every Verdict."

## 13. "Not found" answers No, and the Verdict rule is fixed code (26 Nov 2026)

| Option | Good | Bad | Chosen? |
|---|---|---|---|
| **Clue not found -> No; a Deal-breaker No -> Skip; all important Yes -> Contact; else Maybe** | Same input, same Verdict; easy to explain | A broken clue silently turns good Stores into Skip (shown in the break exercise); tests must check the reason, not only the Verdict | **Yes** |
| Clue not found -> Can't tell | Never wrongly says No | Non-Shopify Stores would never be Skip | No |
| A weighted score | Fine-grained | Hard to explain why a Store got 63 | No |

**How I'd say it in an interview:** "A Checklist with Deal-breakers instead of a score: every Verdict
can be explained line by line, with Evidence."

## 14. The Store list is a CSV, checked in full before the run starts (27 Nov 2026)

| Option | Good | Bad | Chosen? |
|---|---|---|---|
| **CSV, every row checked by pydantic first** | Opens in Excel; a typo (`snacks`) stops the run before anything is saved | One bad row blocks the whole run until fixed | **Yes** |
| YAML list | Comments allowed | Clumsy for 101 table rows | No |
| Check each row as the loop reaches it | Good rows still run | A typo at row 79 leaves a half-finished run that looks real | No |

**How I'd say it in an interview:** "Bad input is caught at the door, so a typo can never leave a
half-finished run that looks like real results."

## 15. Judge one Store at a time and commit after each (27 Nov 2026)

| Option | Good | Bad | Chosen? |
|---|---|---|---|
| **One at a time, `db.commit()` after every Store** | Simple, polite; a crash at Store 60 keeps 59 | First run is slow (2 s delay per request) | **Yes** |
| Several at once (threads) | Faster | Harder to explain and debug; speed doesn't matter for a one-off run | No |
| Commit once at the end | Slightly less code | A crash at Store 60 keeps 0 | No |

**How I'd say it in an interview:** "Each Store is saved the moment it's judged, so a crash loses at
most one Store, and a re-run reads every page from disk for free."

## 16. Results in three SQLite tables, stamped with a `run_id` (27 Nov 2026)

| Option | Good | Bad | Chosen? |
|---|---|---|---|
| **`store_results`, `signals`, `answers`, each row stamped with `run_id`** | One SQL query per number; runs never mix; slice 7 compares Approaches with a `GROUP BY` | About 30 lines of table code | **Yes** |
| A CSV of results | Simplest | One Store has many Signals and Answers, so a flat file repeats or crams them; no joins | No |
| One table with the whole result as JSON text | Less code | Can't count tools or Verdicts without unpacking JSON | No |

**How I'd say it in an interview:** "Every number in the README is a SQL query over stamped runs, so I
can show the before and after of any fix."

## 17. A failed Store is saved with its reason, and the run carries on (27 Nov 2026)

| Option | Good | Bad | Chosen? |
|---|---|---|---|
| **Save the error (database row + `.error` file on disk), keep going, never retry automatically** | 6 failures are counted ("95 of 101"), not hidden; we don't knock again on a site that said "too many requests" | To retry, delete the Store's folder in `data/pages/` by hand | **Yes** |
| Skip failures silently | Less code | Summary says "95 of 95"; looks better than it was | No |
| Retry on every run | Might recover a site | Rude to Bombas (429), wastes time on dead sites | No |

**How I'd say it in an interview:** "Failures are part of the result: 6 of 101 Stores couldn't be
read, and the report says which and why."

## 18. The reader asks for pages in plain JSON text, not built-in tool calling (27 Nov 2026)

| Option | Good | Bad | Chosen? |
|---|---|---|---|
| **JSON reply: `{"action": "open", "url": ...}` or `{"action": "finish", "signals": [...]}`** | Same on Gemini and Groq; `llm.py` unchanged, so every step is cached like any message | We parse the JSON ourselves; a garbled reply wastes one step | **Yes** |
| Providers' built-in tool calling | Made for this | `llm.py` and its cache must change; the two providers differ in small ways | No |

**How I'd say it in an interview:** "The agent loop is about 30 hand-written lines: the model replies
open or finish in JSON, so it runs through my one cached gateway and a re-run costs nothing."

## 19. At most 3 extra pages, 4 model calls per Store (27 Nov 2026)

| Option | Good | Bad | Chosen? |
|---|---|---|---|
| **3 extra pages; the 4th call may only finish** | 100 Stores x 4 = 400 calls, inside Gemini's 500 a day | Might miss a deep page | **Yes** |
| 10 extra pages | Reads more | Up to 1,100 calls, over the daily limit | No |
| Home page only | Cheapest | Support load lives on the FAQ and returns pages | No |

**How I'd say it in an interview:** "The step limit comes from the free quota: four calls a Store
keeps a 100-Store run inside 500 requests a day."

## 20. The Evidence check: squash whitespace, ignore case, then exact match (27 Nov 2026)

| Option | Good | Bad | Chosen? |
|---|---|---|---|
| **Collapse spaces and line breaks, ignore upper/lower case, then the quote must appear in the text of the page it names** | Strict and explainable; a real quote split over two lines still passes | One word changed means dropped, even if "true" | **Yes** |
| Exact match, nothing tidied | Simplest | Drops real quotes: in the break-it test all 3 quotes were dropped | No |
| Fuzzy match (close enough) | Forgives small slips | Hard to explain where "close enough" ends; lets near-made-up quotes in | No |

**How I'd say it in an interview:** "The AI must quote; code checks the quote is really on that page
and drops it otherwise, so a made-up claim can't reach a Verdict, and I count them per Store."
What it can't do: prove the quote means what the model says ("Store Locator", see NOTES.md).

## 21. "Sells physical goods" is a Deal-breaker; nothing found is Can't tell (27 Nov 2026)

| Option | Good | Bad | Chosen? |
|---|---|---|---|
| **A No (sells only software or services) gives Skip, reason "Not a shop"; no kept quote gives Can't tell** | Non-shops get Skip with a reason; a made-up or missing quote can't kill a real shop | Changes the Seller file | **Yes (Shreyas, A1)** |
| Keep it important only | No change | A software company could end up Maybe | No |

**How I'd say it in an interview:** "Missing is not the same as absent: if the reader finds nothing,
the line says Can't tell, so the Store stays Maybe for a human instead of being skipped."

## 22. The one-line reason is built by code (27 Nov 2026)

| Option | Good | Bad | Chosen? |
|---|---|---|---|
| **Code joins the deciding lines: "Skip: Not a shop: sells ...", "Maybe: heavy support load (Can't tell)."** | Free; can't make anything up | Plain wording | **Yes (Shreyas, B1)** |
| The AI writes it | Reads nicely | One more call per Store; could state something the Answers don't | No |

**How I'd say it in an interview:** "The reason is assembled from the Answers, so it can never say
something the Evidence doesn't."

## 23. Prompt fix: open the FAQ first; a menu label is not a sign (27 Nov 2026)

| Option | Good | Bad | Chosen? |
|---|---|---|---|
| **Change the prompt now** | graza.co re-run opened `/pages/faqs` and quoted a real returns policy instead of "Store Locator" | Tested on one Store only; slice 7 measures it properly | **Yes (Shreyas)** |
| Leave it for slice 7 | A cleaner before and after | Known-weak Evidence behind a Contact | No |

**How I'd say it in an interview:** "My first real run gave Contact on the quote 'Store Locator', a
menu link. The check passed because the text was real, so I changed the prompt, and the next run
quoted the returns policy."

## 24. Code adds the greeting and sign-off to every Draft (28 Nov 2026)

| Option | Good | Bad | Chosen? |
|---|---|---|---|
| **Code adds "Hi {Store} team," and "The {Seller} team"; the AI writes the subject and 3 lines** | No personal name can get into them; fewer words for the AI | Reads a bit plain | **Yes** |
| AI writes the whole email | Warmer | Might invent "Hi Sarah" | No |

**How I'd say it in an interview:** "The greeting and sign-off are filled in by code, so the AI
never gets a chance to invent a person's name there."

## 25. A Draft must name a fact from a numbered list built by code (28 Nov 2026)

| Option | Good | Bad | Chosen? |
|---|---|---|---|
| **Code builds a numbered facts list (found tools, kept Read Signals); the AI names the number it used; code checks at least half that fact's key words are in the email, as whole words, and that no tool code did not find is named** | Every fact in an email is checked; "fact 4" is testable | Half is a rough bar; a vague fact (platform) still passes | **Yes** |
| Let the AI write about anything on the Store's pages | Richer emails | Invented facts ("your Gorgias setup") reach a human; nothing to check | No |
| Require every key word | Stricter | Rejected the real graza.co Draft for leaving out "managed" (break test) | No |

**How I'd say it in an interview:** "A false fact in a cold email is the fastest way to lose a
lead, because the reader knows the truth. So the model must say which checked fact it used, and
code confirms it's really in the email before a human sees it."

## 26. A failed Draft gets one retry with the reason, then no Draft (28 Nov 2026)

| Option | Good | Bad | Chosen? |
|---|---|---|---|
| **Retry once, telling the model what failed; then status `failed` with the reason saved** | Usually fixes "too long"; at most 2 calls per Contact Store | One extra call sometimes | **Yes** |
| Reject at once | Simplest | Many Contact Stores end with no Draft | No |

**How I'd say it in an interview:** "The model gets one second chance with the exact reason it
failed; after that the Store is marked 'no Draft' with the reason, so nothing half-checked
reaches a human and calls stay capped at two."

## 27. Review results live next to the Draft; both versions kept (28 Nov 2026)

| Option | Good | Bad | Chosen? |
|---|---|---|---|
| **`drafts` table in the same SQLite file; the AI's subject/body never change, human edits go in `edited_subject`/`edited_body`** | One file; I can count how often humans fixed a Draft | Edits are not re-checked (known gap) | **Yes** |
| Overwrite the Draft with the edit | Simpler | Loses what the AI wrote, so no before and after | No |

**How I'd say it in an interview:** "I keep the AI's version and the human's side by side, so I
can measure how often people had to fix a Draft."

## 28. Drafts only for Stores judged with `--read --draft` for now (28 Nov 2026)

| Option | Good | Bad | Chosen? |
|---|---|---|---|
| **3-5 real Stores by hand** | Batch stays code only until slice 5 (quota) | No full list of Drafts yet | **Yes** |
| Add the reader and Drafts to the batch now | All at once | That is slice 5's job; about 500 calls | No |

**How I'd say it in an interview:** "I proved the Draft step on four real Stores before putting it
in the batch, because the free tier is 500 calls a day."

## 29. StoreScout is installed as a package (28 Nov 2026)

| Option | Good | Bad | Chosen? |
|---|---|---|---|
| **A `[build-system]` in `pyproject.toml`, so `uv sync` installs storescout into `.venv`** | Imports work from any script, including Streamlit | One new build tool (hatchling, free) | **Yes** |
| Add the project folder to the search path inside `review.py` | No new tool | A hack every new script must copy | No |

**How I'd say it in an interview:** "Streamlit runs a script from its own folder, so it couldn't
import my code; making the project an installable package is the standard fix."

## 30. A daily limit stops the whole run; the next run carries on (28 Nov 2026)

| Option | Good | Bad | Chosen? |
|---|---|---|---|
| **Stop on the daily limit, save nothing for the cut-off Store; re-run with the same `--run-id` skips Stores already saved** | No Store wrongly marked failed; cached calls cost $0 | A run can span 1-2 days | **Yes** |
| Carry on and save each as failed (decision 17) | No new code | Dozens of fake failures in a row | No |

**How I'd say it in an interview:** "Each Store is saved the moment it's judged, so a run that hits
the free daily limit just stops and carries on tomorrow, paying nothing twice."

## 31. The Answer key: 50 Stores picked by code, judged by a separate, bigger model (28 Nov 2026)

| Option | Good | Bad | Chosen? |
|---|---|---|---|
| **All 5 Non-shops + shops one category at a time, random order with a fixed seed** | Fair, repeatable, not hand-picked to flatter | May include dull Stores | **Yes** |
| I pick 50 "interesting" Stores | Richer examples | Looks cherry-picked | No |
| **Judge: Groq `gpt-oss-120b`, never sees StoreScout's answers** | A different, stronger marker can disagree | Not perfect itself (8 of 10 spot checks) | **Yes** |
| StoreScout's own results as the key | Free | A student marking its own exam: always 100% | No |

**How I'd say it in an interview:** "I didn't let the system mark its own exam: a bigger model built
the answer sheet on its own, and I checked 10 of its answers by hand."

## 32. Answer-key tools come from a real headless browser (28 Nov 2026)

| Option | Good | Bad | Chosen? |
|---|---|---|---|
| **Playwright + Chromium: record every script the page loads, run `fingerprints.yaml` over them** | Sees tools added after the page opens (Zendesk, Kustomer, Intercom the plain download missed) | ~1 Store a minute; only script addresses, so inline tools are missed (Judge.me on Lunchskins) | **Yes** |
| The same plain download as StoreScout | Fast | Same blind spots on both sides, so the comparison hides them | No |

**How I'd say it in an interview:** "The answer key uses a real browser, so it catches chat widgets
that only load after the page runs; that showed my fast plain download misses some."

## 33. The judge reads pages picked by code, and its quotes are checked too (28 Nov 2026)

| Option | Good | Bad | Chosen? |
|---|---|---|---|
| **Home + up to 2 FAQ/returns/shipping pages picked from link names; 12,000 characters shared equally; every quote checked, a Made-up one counts as Can't tell** | Independent of the reader; fits Groq's 8,000 tokens a minute; invented quotes never decide | May miss a page the reader found; long FAQs cut | **Yes** |
| The pages our reader opened | Same input | The judge inherits the reader's mistakes | No |

**How I'd say it in an interview:** "Even the judge has to quote the page, and code checks it; 13 of
its claims weren't on the page and were thrown out."

## 34. Spot checks: 10 random cards, agreement by code; the screen avoids the double negative (28 Nov 2026)

| Option | Good | Bad | Chosen? |
|---|---|---|---|
| **Streamlit cards, Agree / Disagree saved to SQLite, the 10 picked once and kept** | Rate computed by code; the 10 never change mid-marking | One more small page | **Yes** |
| A markdown file filled in by hand | Nothing to build | Rate counted by hand | No |
| **Show `no_support_tool` as "has a support tool?" (display only)** | I misread "No" as "no tool" on evo; this fixes it | Screen wording differs from the Checklist | **Yes** |

**How I'd say it in an interview:** "The judge agreed with me on 8 of 10 spot checks. My first pass
said 6, because a double-negative label fooled me, so I fixed the screen, not the numbers."

## 35. A busy model server (503) is not retried; the run is repaired by hand (28 Nov 2026)

| Option | Good | Bad | Chosen? |
|---|---|---|---|
| **Keep retries for rate limits only; delete the 4 failed rows and re-run with `--run-id`; log says "model failed"** | No change the spec doesn't ask for; 11 free calls fixed it | A human must notice; a known gap | **Yes** |
| Retry 503 in `llm.py` too | Automatic | Not in the spec; changes the tested gateway | No |

**How I'd say it in an interview:** "Four Stores failed because Google's server was busy, not
because of the Stores. I recorded it as a gap, re-ran just those four, and fixed a log line that
blamed the wrong thing."

## 36. No deadline; the demo is deployed last, from the reviewed public repo (29 Nov 2026)

Streamlit Community Cloud's free plan deploys only from a public repo, and this repo holds notes
(background, budget, quiz answers) not yet reviewed for going public.

| Option | Good | Bad | Chosen? |
|---|---|---|---|
| **Build the app locally now; at the ship gate review, make the repo public, deploy once** | One repo, one deploy; nothing goes public unreviewed | No link until the end | **Yes** |
| Make the repo public now, clean up later | Link today | Old commits stay readable after a file is deleted | No |
| Second public repo, or a Hugging Face Space with only `demo/` | Link early, main repo private | An extra place to keep in sync | No |

The 6 December target is dropped too (his call): solid beats fast.

**How I'd say it in an interview:** "I deployed last, after a privacy review, so nothing went
public before I'd checked it; the app only ever reads one exported file with no emails or phones."

## 37. The demo app reads one exported file, never the database (29 Nov 2026)

| Option | Good | Bad | Chosen? |
|---|---|---|---|
| **Export only what the screen shows to `demo/run-2026-11-28.json` (pydantic shape in `demo_data.py`)** | Small (420 KB), readable, checked for private data; no AI, no keys; host needs only Streamlit and pydantic | One more script; re-export after a new run | **Yes** |
| Commit a copy of `storescout.db` | No export code | Carries the AI cache, call logs, page text and Draft edits; breaks "the database stays local" | No |

**How I'd say it in an interview:** "The public app reads one file I exported on purpose, so I know
exactly what is public: no cache, no logs, no saved pages."

## 38. Store contact details are blacked out; anything else stops the export (29 Nov 2026)

The first export was refused: 5 Stores' quotes held their own support emails and one phone
number ("To start a return, email customerservice@..."). The plan said only "stop".

| Option | Good | Bad | Chosen? |
|---|---|---|---|
| **Black out emails and phones in Store-page text (quotes, notes, reader steps), then check the whole file and stop if anything is left** | The export can be written; Drafts, reasons and names are never quietly changed, only checked | A blacked-out quote is no longer word for word (the screen says so) | **Yes** (approved 29 Nov) |
| Stop and fix by hand each time | Nothing changed automatically | Every export of a real run would fail | No |
| Drop quotes that hold contact details | Quotes stay exact | Loses real Evidence (returns policies) | No |

**How I'd say it in an interview:** "My own privacy check refused my first export: stores print
their support emails in their returns policy. I black those out in quoted page text, but if an
email shows up anywhere else, such as in a Draft, the export stops instead of hiding it."

## 39. The export rebuilds Evidence and re-decides each Verdict (29 Nov 2026)

The database saves each Answer but not its Evidence or the one-line reason.

| Option | Good | Bad | Chosen? |
|---|---|---|---|
| **Rebuild them from saved Signals with judge.py's rules; run `decide()` again and stop if it differs from the saved Verdict** | No re-run, no model calls; a changed Seller file is caught (14 of 17 Maybes would flip if "heavy support load" stopped being important) | `line_evidence()` repeats judge.py's picking rule; a change there must be made twice | **Yes** |
| Change the batch to save Evidence and reasons, then re-run | One source of truth | Spends the day's free quota again for no new result | No |

**How I'd say it in an interview:** "The export re-decides every Verdict and refuses to publish if
it doesn't match what was saved, so the demo can't show reasons from rules the run never used."

## 40. Publish the comparison with the judge's blank support-load lines as they are (29 Nov 2026)

On 6 of the 9 Stores where the Answer key says Maybe but StoreScout says Contact, the judge gave
no answer on support load, so the key itself is unsure there.

| Option | Good | Bad | Chosen? |
|---|---|---|---|
| **Publish as is and explain the gap in "Where it fails"** | No re-tuning the key after seeing results; honest; costs nothing | Those Stores count against StoreScout even though the key may be the one that is wrong | **Yes** (Shreyas) |
| Re-ask the judge on those 6 Stores | Key might get sharper | Changing the answer key after seeing scores looks like grading your own homework; spends Groq quota | No |

**How I'd say it in an interview:** "I froze the answer key before scoring. Where the judge
couldn't decide, I left it and wrote it up as a limit, instead of re-asking until the numbers
looked better."

## 41. When Groq's answer is empty, take the JSON its reasoning ends with (30 Nov 2026)

On the reader prompt, Groq's gpt-oss-120b wrote its reply (e.g. `{"action": "open", ...}`) at the
very end of its reasoning text and sent an empty answer: 14 of the first 15 Stores came back "not
judged". Tested by hand on Allbirds: renaming "open", Groq's JSON mode (a 400 error) and low
reasoning effort did not help.

| Option | Good | Bad | Chosen? |
|---|---|---|---|
| **In `llm.py`, if the answer is empty, use a JSON object that runs to the very end of the reasoning; log `from_reasoning` on the call** | Small, tested with a fake provider; Flash-Lite results and prompts unchanged; every rescued call is counted | A workaround for one provider's behaviour; must be disclosed | **Yes** (Shreyas) |
| Give the reader a real "open page" tool definition | The model's built-in way of acting | Bigger change to the hand-written loop; two models no longer get the same prompt | No |
| Publish the Groq StoreScout rows as "not judged" | No code change | Half the table empty; the large-model comparison is lost | No |

After code review: the flag is stored in the cache as well, so a replay still knows an answer was
rescued, and each Store's count is saved with its comparison result.

**How I'd say it in an interview:** "The big model answered correctly but put the answer in its
thinking field and returned a blank. I took the JSON only if it ends the reasoning, logged every
time that happened, and reported the count instead of hiding it."

## 42. "Without the Evidence check" re-uses the full run's answers, with the check switched off (29 Nov 2026)

| Option | Good | Bad | Chosen? |
|---|---|---|---|
| **Same reader output as full, Made-up claims put back** | Zero extra AI calls; the check is the only difference, so the gap is its effect | Cannot show a model that behaves differently when it knows it is not checked | **Yes** |
| A separate run with a different prompt | Independent | Two changes at once; doubles the cost | No |

**How I'd say it in an interview:** "To measure the proof check alone, I re-scored the same AI
answers with the check switched off. Only one thing changes, so the 2-Verdict gap is the check's."

## 43. "AI does everything" sees the same pages as the judge plus the page's script addresses (29 Nov 2026)

| Option | Good | Bad | Chosen? |
|---|---|---|---|
| **Same pages + script addresses** | Fair: it gets the raw material code uses to find tools | One more prompt to write | **Yes** |
| Page text only | Simpler | It cannot see tools at all, so it loses unfairly | No |

**How I'd say it in an interview:** "I gave the plain-AI baseline the same raw material my code
uses, so it lost on tools fairly, not because it was blindfolded."

## 44. The judge is also the large model; said openly (29 Nov 2026)

| Option | Good | Bad | Chosen? |
|---|---|---|---|
| **Keep Groq as judge and say so under the table** | No new provider; spend stays zero | It may favour its own way of reading | **Yes** |
| A different judge model | Cleaner | No other free large model in `MODELS.md`; redoes slice 5 | No |

**How I'd say it in an interview:** "The judge and the large model are the same, which could
favour it. I had no second free large model, so I said so next to the numbers."

## 45. A Store not judged counts as wrong, in its own column (29 Nov 2026)

| Option | Good | Bad | Chosen? |
|---|---|---|---|
| **Counts as wrong; shown as "Not judged"** | Honest: a sales rep would get no answer | Lowers every score a little | **Yes** |
| Leave it out of the 50 | Higher numbers | Hides failures | No |

**How I'd say it in an interview:** "Every score is out of all 50. A shop the tool failed on counts
as wrong, because a rep would have got nothing."

## 46. Marking is plain counting with no AI (29 Nov 2026)

| Option | Good | Bad | Chosen? |
|---|---|---|---|
| **`score()`: saved answers + key in, table out, no AI** | Same numbers every time; anyone can recount from the published key; free; tested on 3 pretend shops | Needs a fixed answer key built beforehand | **Yes** |
| An AI marks each answer | Could judge "nearly right" answers | Marks can change between runs; a second judge to trust | No |

**How I'd say it in an interview:** "The scoring is a plain function with no AI in it, so the
numbers are repeatable, anyone can recount them from the published answer key, and I could test it."

## 47. Groq's 8,000-token request cap: publish the failures, add a "Same Stores" column (1 Dec 2026)

On Groq's free tier one request may be at most 8,000 tokens. StoreScout's reader keeps every page
it opens in one conversation, so on bigger Stores Groq refuses it (8 of the first 25).

| Option | Good | Bad | Chosen? |
|---|---|---|---|
| A. Publish as is | No change; honest | Blames StoreScout for a free-tier size limit | No |
| B. Trim page text to stay under 8,000 | Groq gets every Store | Changes the system mid-measurement; Flash-Lite would need a re-run to stay fair | No |
| **C. A, plus "Same Stores": correct out of the Stores every Approach on that model judged** | Measured run unchanged; like-for-like count beside the honest one; no re-runs | One more column to explain | **Yes** |

**Given up:** a Groq score on all 50 for StoreScout. **How I'd say it in an interview:** "My agent's
conversation grew with every page, and on bigger shops it outgrew the free tier's 8,000-token
request cap. I kept those failures in the score and added a like-for-like column, instead of
changing the system halfway through the measurement."

## 48. Slice 8 look: Streamlit's own tools plus one small CSS block (2 Dec 2026)

| Option | Good | Bad | Chosen? |
|---|---|---|---|
| **Theme file, `st.badge`, bordered containers; a small CSS block that hooks onto `st-key-*` classes (stripes, hover lift, fade-in)** | No Store text ever goes into HTML; if Streamlit renames things only the look is lost, the app still works | Less control than full HTML | **Yes** |
| Custom HTML for every card | Any look | Store text must be escaped by hand or it can break the page; breaks when Streamlit changes | No |
| Leave Streamlit (React, Next.js) | Best looks | Weeks of work with no AI in it; the spec says Streamlit | No |

**Given up:** pixel control. **How I'd say it in an interview:** "I styled it with Streamlit's own
theme and badges, plus a small CSS block that never contains Store text, so a page that says
something strange can't break the screen."

## 49. The opened Store is a pop-up, and the page switch sits on the page (2 Dec 2026)

Found from phone screenshots at 390 px wide.

| Option | Good | Bad | Chosen? |
|---|---|---|---|
| **Pop-up (`st.dialog`); page switch as a row of buttons at the top** | On a phone the Store opens where you are; the switch is visible | One more click to close | **Yes** |
| Right-hand column; switch in the sidebar | Laptop sees list and Store side by side | On a phone the column lands below all 101 cards, and the sidebar hides behind a button | No |

**How I'd say it in an interview:** "I checked the demo at phone width with real screenshots, and
that changed two choices: the Store opens in a pop-up and the page switch is on the page."

## 50. A logo and letter circles drawn in code; no real Store logos (2 Dec 2026)

| Option | Good | Bad | Chosen? |
|---|---|---|---|
| **StoreScout logo as an SVG file; each Store a circle with its first letter, colour from `crc32(name)`** | No other company's marks; no request to their sites; colour fixed across restarts | Plainer than real logos | **Yes** |
| Real Store logos | Recognisable | Other companies' marks, can read as a client list; a request per Store; broken images | No |
| Colour from Python's `hash(name)` | Built in | Random per start, so colours change every time the host restarts | No |

Also rejected: counting-up numbers and more animation (style over substance). A loss stays a loss:
the Groq headline shows -8 in red.

**How I'd say it in an interview:** "I drew a letter avatar instead of fetching store logos: they're
other companies' trademarks, and a wall of them looks like a client list I don't have."

## 51. The video is a 20-second /brag launch video, not a recorded walkthrough (2 Dec 2026)

| Option | Good | Bad | Chosen? |
|---|---|---|---|
| **`/brag-slim` launch video (about 20 s, music, real app screens and real numbers)** | No recording session; made from the real project; reusable on every future project | No voice: it shows the app works, not that he can explain it; can read as style over substance | **Yes** (Shreyas) |
| Brag teaser plus a 60-90 s recording he narrates | Both reach and proof he understands it | One recording session | No (Claude's recommendation, not chosen) |
| 60-90 s recording only (the old spec) | His voice, live run | Recording time; plainer | No |

What was given up: the video no longer shows him explaining a Store. That proof now has to come
from the README, the demo app and interviews. Rules kept: real screens and real numbers only, no
invented claims, he approves the video before it is shared.

Added 2 Dec: a free AI voiceover (Microsoft "Andrew" voice via edge-tts, one line per scene,
music ducked under it; `brag-output/work/voiceover.py`). He approved it; it feels a bit rushed
because 6 lines share 21 s. The video files stay local (`brag-output/` is gitignored); he posts them.

**How I'd say it in an interview:** "The launch video is a 20-second teaser generated from the real
app with an open-source skill; the proof is the live demo and the measured table, and I'm happy to
walk you through any Store live."

## 52. The README opens with 36 of 50, shows the Groq loss in the same table, and stays short (2 Dec 2026)

| Option | Good | Bad | Chosen? |
|---|---|---|---|
| **Headline "36 of 50 vs 25 for plain AI" (Flash-Lite), Groq loss right under it in the table** | Real, every Store judged, the loss is one glance away | Needs a line explaining the Groq rows | **Yes** |
| Headline "+11 Verdicts" | Shows the gain | Unclear on its own | No |
| Short README with links (table, 5 decisions, top failures) | Read in 2 minutes | Detail is one click away | **Yes** |
| Everything inline | One place | Nobody scrolls 600 lines | No |
| **Screenshot taken by code (Playwright) from the running app** | Shows exactly what a visitor sees; repeatable | Doesn't move | **Yes** |
| GIF | Moves | Needs a screen recorder; the /brag video covers motion | No |

What was given up: README numbers are copied by hand from `demo/comparison.json` and
`WHERE-IT-FAILS.md`, so no test catches drift (seen in the slice 9 break: 36 changed to 38, all
tests passed). Review caught two honesty slips before publishing: "independent Answer key" (it
uses StoreScout's own rules) and "contact 4 Stores that already pay for a tool" (3 got Contact).

**How I'd say it in an interview:** "The README leads with my best measured number and puts the
row where I lost right underneath it, with the reason; I'd rather a founder find my failure in the
table than in a call."

## 53. Privacy review: personal lines and study notes out of the public history; one public name kept (2 Dec 2026)

**Question:** Before the repo goes public, what stays private, and how?

| Option | Good | Bad | Chosen? |
|---|---|---|---|
| Publish everything as is | No work | Background, budget, quiz answers and weak spots readable by any interviewer | No |
| Delete private files in a new commit | One command | Old commits on GitHub still show them | No |
| **`git filter-repo`: remove the files and personal lines from every commit, force push** | History looks as if they were never there; code commits kept | 132 commits became 70 (note-only commits vanished); a rewrite needs a force push | **Yes** |
| Fresh repo with one commit | Simplest | Loses the day-by-day build history | No |

Kept public: `learn/` decisions, architecture, glossary, plans, study guide, and "Claude writes the
code" in `CLAUDE.md` (hiding it would be dishonest). Kept local only (`.gitignore`): `PROGRESS.md`,
`learn/LEARNING.md`, `learn/pages/`. Google Fonts kept. In the saved demo run, Bero's own page title
names its famous co-founder (Tom Holland); kept, because the no-names rule is about private people,
and editing it would make a quote no longer match the page, the one thing StoreScout guarantees.

**How I'd say it in an interview:** "Before going public I rewrote the git history to take out my
private notes, because deleting a file only hides it from the latest commit; and I left a quote
untouched even where editing was tempting, because every quote matching its page is the product."
