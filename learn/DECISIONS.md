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

## 3. The headline is a measured comparison, not a feature list (25 Nov 2026)

**Question:** Similar tools exist (Store Leads, BuiltWith, Clay). What makes this worth building?

| Option | Good | Bad | Chosen? |
|---|---|---|---|
| Pivot to a never-done idea | Novel | Loses 2 days; novelty without measurement still doesn't impress | No |
| Keep the agent, add more features (second Seller) | Shows config flexibility | "Another AI tool"; proves nothing about reliability | No |
| **Keep the agent; make the headline a comparison of three approaches and two models on an Answer key, plus a "Where it fails" write-up and a published Answer key** | Shows the skill founders hire for: knowing how often your AI is wrong and why | About one extra slice; the second Seller is dropped; results might not favour StoreScout | **Yes** |

**What was given up:** the second Seller config.

**How I'd say it in an interview:** "Tools like this exist, but none publish how often their AI
research is wrong. I built an answer key, compared AI-only against my design on it, and published
the numbers and the failures."
