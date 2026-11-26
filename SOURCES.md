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

Assembled on 26 Nov 2026 by Claude from the public pages below (slice 2). The list is
`stores.csv`: company name, homepage URL, category and the source page, nothing else. 101 entries:
25 apparel, 23 beauty, 17 food, 19 home, 12 tech, 5 Non-shops.

| Source page | What it is | Stores taken |
|---|---|---|
| https://wisepops.com/blog/shopify-stores-in-usa | "50+ Best Shopify Stores 2026", with each store's home state | 38 (only the US ones) |
| https://www.shopify.com/blog/shopify-stores | Shopify's own "50 Best Shopify Stores" post | 22 (US-looking ones; .ca, .co.uk and .in sites left out) |
| https://www.shopify.com/examples | Shopify's store examples page | 5 |
| https://www.shopify.com/plus/customers | Shopify Plus case studies | 7 (US ones; the page names the brand, so the homepage is the brand's obvious domain) |
| https://sleeknote.com/blog/best-shopify-stores | "30+ Best Shopify Stores in 2026" | 14 (US DTC brands) |
| https://koala-apps.io/blog/top-shopify-stores/tech/ | Top Shopify tech-accessory stores, with "Based in" column (updated 23 Nov 2026) | 10 (all "United States") |
| https://en.wikipedia.org/wiki/List_of_artificial_intelligence_companies | US AI software companies; homepage from each company's Wikipedia infobox | 5 Non-shops |

Being on a "Shopify stores" list is where we found a Store, not proof it runs on Shopify: StoreScout
checks that itself (the "runs on Shopify?" line). Some homepages were not linked on the source page
and are the brand's own obvious domain; a wrong one shows up as a fetch failure in the run.
