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
