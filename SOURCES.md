# Sources

## Rules for fetching Store pages

These rules apply to every page StoreScout reads. The fetcher is built in slice 1.

| Rule | What it means in practice |
|---|---|
| Respect `robots.txt` | Before fetching a Store, read its `robots.txt`. If our user agent is not allowed on a page, we do not fetch it. A Store that disallows us is skipped and counted, never worked around. |
| Honest user agent | Every request says who we are: `StoreScout/0.1 (research project; +https://github.com/ShreyasReddy77/storescout)`. No pretending to be a browser. |
| Delay between requests | At least 2 seconds between requests to the same Store. Only a few pages per Store (home, FAQ, returns, one product). |
| Cache on disk | Each page is fetched once and saved locally. Re-runs read the saved copy. The cache stays local (in `.gitignore`). |
| Public pages only | Nothing behind a login (including LinkedIn). No checkout, no account pages, no forms submitted. |
| Company data only | Store names and public URLs. No personal names, no email addresses. |
| Nothing is sent | StoreScout drafts emails; nobody sends them. |

## Where the Store list came from

Filled in at slice 2, one line per source.
