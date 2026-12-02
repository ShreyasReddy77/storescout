# Where it fails

**Final, 2 Dec 2026.** All six rows of the comparison have run on all 50 Stores.

Every number below comes from this project's comparison run against the 50-Store Answer key
(`demo/answer-key.csv`, `demo/comparison.json`). 50 is a small sample, so one Store is 2 points.

## The short version

StoreScout (full) on the small model gets **36 of 50** Verdicts right. Here are the 14 it gets
wrong, grouped by cause:

| # | What goes wrong | Stores wrong | Whose mistake |
|---|---|---|---|
| 1 | The Answer key is unsure about support load; StoreScout says Yes and goes to Contact | 9 | Mostly the key's |
| 2 | A support tool loads after the page, so StoreScout's plain download never sees it | 4 | StoreScout's |
| 3 | StoreScout is unsure about support load where the key is sure | 1 | StoreScout's |
| | **Total** | **14** | |

Two more failures don't change any Verdict, but they matter:

| # | What goes wrong | Count |
|---|---|---|
| 4 | The Evidence check is strict, so it throws away true quotes with one character different | 7 quotes dropped as Made-up claims; 1 of them true for sure (Bruvi) |
| 5 | Reviews apps: StoreScout and the key disagree | 7 of 50 lines; 0 Verdicts changed |

## 1. The Answer key is unsure, StoreScout is not (9 Stores)

**What happens.** On 9 Stores the key says Maybe and StoreScout says Contact. On every one of
them the difference is the reading line "has a heavy support load".

| Why the key ended up Maybe | Stores |
|---|---|
| The judge model gave no answer at all on support load | Graza, Health-Ade, Stanley 1913, The Honey Pot, Taza Chocolate (5) |
| The judge said Can't tell even though the Store has an FAQ page | Kylie Cosmetics (1) |
| The judge said Yes, but its quote was not on the page, so it counts as Can't tell | Liquid Death, Nickey Kehoe, Silk and Willow (3) |

**Cause.** Support load is an important line, and an important line at Can't tell gives Maybe. The
key's Can't tell comes from the judge's reading, not from the Store. Health-Ade and Kylie Cosmetics
are also the 2 of 10 spot checks where Shreyas disagreed with the judge.

**What was decided.** The key was frozen before scoring and not re-asked (decision 40). Re-asking
the judge until the numbers improve would be grading our own homework. So these 9 count against
StoreScout, even though on several of them StoreScout may be the one that is right. If all 9 went
StoreScout's way, the score would be 45 of 50. That is a ceiling, not a result; nobody checked them.

## 2. Support tools that load after the page (4 Stores)

**What happens.** StoreScout says "no support tool" where the key found one:

| Store | Tool the key found | Key | StoreScout |
|---|---|---|---|
| Chamberlain Coffee | Gorgias | Skip | Contact |
| Pura Vida Bracelets | Kustomer | Skip | Contact |
| Stumptown Coffee Roasters | Zendesk | Skip | Contact |
| Trees.com | Gladly | Skip | Maybe |
| PopSockets | Gladly | Skip | Skip (right for another reason) |

**Cause.** StoreScout downloads the page once, the way a search engine would. Some chat tools are
added by a script after the page loads, so they are not in that download. The Answer key used a
headless browser (a real browser with no window) that runs the page's scripts, so it saw them.

**Why it matters most.** This is the most expensive kind of mistake for a Seller: these Stores
already pay for a support tool, and StoreScout says to contact them.

**Not fixed.** Running a browser for every Store is slower and heavier. Even a browser misses
tools that load only after a click or scroll, so the key can miss some too.

## 3. StoreScout is unsure where the key is sure (1 Store)

**Goodr:** the key says Contact; StoreScout said Can't tell on support load, so it gave Maybe. Same
rule as cause 1, the other way round: when either side is unsure on an important line, it becomes
Maybe.

## 4. The Evidence check throws away true quotes

**What happens.** StoreScout keeps a quote only if that exact sentence is on the page it names
(spaces and capitals are ignored). 7 of 118 quotes failed. The check tests exact copying, not
truth.

**Real example: Bruvi.** The reader quoted *"Bruvi expertly brews 7 different beverages..."*. The
page says *"Bruvi® expertly brews..."*. One missing ® made the quote count as a Made-up claim, so
"sells physical goods" became Can't tell and the Verdict became Maybe. Bruvi does sell coffee
brewers. The key also said Maybe, so this counts as **correct, for the wrong reason**. With a looser
check, StoreScout would say Contact and the score would drop to 35. The key and StoreScout share
the same doubt here.

**The other 6** are mostly prices: the reader stitches together text from separate parts of a
product card (Bite, Made In, Nickey Kehoe x2, Trees.com), or changes a character (Poly & Bark).

**What it buys.** The check changed 2 Verdicts (Bruvi, Poly & Bark: Contact without it, Maybe
with it, both Maybe in the key). That is the whole gap between "without the check" (34) and full
(36). It is a small gain, and one of the two is the shaky Bruvi case above.

## 5. Reviews apps (no Verdict changed)

7 of 50 "has a reviews app" lines differ. On 6 (Liquid Death, PopSockets, Pura Vida Bracelets,
Jackery, Lunchskins, Plaud) StoreScout found the app written into the page itself, and the key
missed it, because the key only looks at script addresses, not the page text. Here the key is
wrong. On 1 (Poly & Bark) the key found Yotpo and StoreScout missed it. This line is not important,
so no Verdict changed.

## The plain "AI does everything" baseline, for contrast

| | AI does everything | StoreScout (full) |
|---|---|---|
| Correct Verdicts | 25 of 50 | 36 of 50 |
| Wrong tool lines | 43 of 150 | 12 of 150 |
| Made-up claims | 24 of 185, all used | 7 of 118, all dropped |
| Key says Skip, it says Contact | 8 | 3 |

Of its 24 Made-up claims, 15 are a Yes with no quote at all. Its tool mistakes are mostly Can't
tell on reviews apps and missed support tools. On the small model, letting code find tools and
check quotes is worth 11 Verdicts.

## The large model (Groq)

| Approach on Groq | Correct Verdicts | Same Stores (31) | Not judged |
|---|---|---|---|
| AI does everything | 30 of 50 | 20 of 31 | 0 |
| StoreScout without the Evidence check | 17 of 50 | 17 of 31 | 19 |
| StoreScout (full) | 22 of 50 | **22 of 31** | 19 |

**The headline is reversed on Groq.** Out of 50, StoreScout full (22) loses to AI does everything
(30). That is not because it judges worse: on the 31 Stores both judged, StoreScout full is ahead,
22 to 20. It loses because it could not judge 19 Stores at all.

**Cause A: Groq's 8,000-token cap per request (19 Stores, 38 points).** Groq's free tier refuses
any single request over 8,000 tokens with "413 Request too large". StoreScout's reader keeps every
page it opens in one conversation, so on bigger Stores the request outgrows the cap. Waiting does
not help. The 19: CASELY, Case-Mate, Cecred, Dreo, evo, Flipper, Goodr, Jackery, Made In, McGee &
Co., MVMT, Nickey Kehoe, Poly & Bark, PopSockets, Spigen, Stanley 1913, Steve Madden, Stumptown
Coffee Roasters, Tarte Cosmetics. AI does everything sends one small request and never hit it; it
got 10 of these 19 right. They count as wrong (decision 45), so the table also has the "Same
Stores" column (decision 47). The fix would be to trim page text so each request stays small; not
done, to keep the measured run unchanged.

**On the 31 it judged, StoreScout full got 9 wrong, for the same two causes as the small model:**

| Cause | Stores |
|---|---|
| The key is at Can't tell on a reading line; Groq says Yes and goes to Contact (cause 1 above) | Bruvi, Cocofloss, Kylie Cosmetics, Ruggable, Silk and Willow, Taza Chocolate (6) |
| A support tool loads after the page (cause 2 above) | Chamberlain Coffee, Pura Vida Bracelets, Trees.com (3) |

On Bruvi, Cocofloss and Taza Chocolate the key says Can't tell even on "sells physical goods"
(coffee brewers, floss, chocolate), so the key is likely the one that is wrong there.

**The Evidence check matters more on Groq.** 22 of Groq's 89 quotes failed the check (25%, against
6% on the small model). Dropping them changed 5 Verdicts (Graza, Health-Ade, Liquid Death, Plaud,
The Honey Pot: Contact without the check, Maybe with it, Maybe in the key). That is the gap from 17
to 22.

**Empty replies.** Groq often put its answer at the end of its reasoning and sent an empty reply.
`llm.py` takes the JSON object that ends the reasoning and logs every time it does (decision 41).
57 of 120 calls in the StoreScout runs were rescued this way (the two StoreScout rows share the
same reader calls). The rescue applies to every Groq call, but AI does everything on Groq (0 of 50
calls) and the Answer key (0 Stores without a Verdict) never got an empty reply, so their numbers
are unchanged.

## Limits of the measurement itself

- **50 Stores.** One Store is 2 points. Treat a gap of 1-2 Verdicts as noise.
- **The key uses StoreScout's own Verdict rules.** If a rule is wrong, it is wrong on both sides, and
  the comparison cannot catch it.
- **The key's tool lines come from the same fingerprint file** (the list of what each tool's script
  looks like). A tool missing from that file is missed by both.
- **The judge is also the large model** (decision 44). It may favour its own way of reading. There
  was no second free large model to use.
- **The judge was checked by a human on only 10 Stores:** it agreed on 8. The first pass said 6 of 10,
  but 2 of those disagreements (Tarte, evo) came from a confusing screen, not the judge. The screen
  was fixed and both were re-checked.

## Other gaps found while building (outside the comparison)

| Gap | Real example |
|---|---|
| Some Stores block or fail the download | In the full run, 6 of 101 Stores were not judged: 4 refused us (403), 1 rate-limited us (429), 1 website gone. None blocked us in robots.txt. |
| A busy model server (503) is not retried | 4 Stores were saved as failures on 28 Nov and had to be re-run by hand (decision 35) |
| Rejecting a Draft does not improve it | Re-running brings back the same Draft word for word from the cache |
| "No personal names" in a Draft is a prompt rule only | Code would not stop "Sarah, loved your FAQ" |
| A Draft can pass with a weak fact | "your Shopify store" is checked but says nothing specific about the Store |
| Human edits to a Draft are not re-checked | Whatever is typed on the review screen is saved as is |
