# Big Mike's Bytes

Free, hand-curated data, tools, and Northeast rock shows — every listing honestly described and re-checked on a schedule.

Hub site for: **databytes** (data sources & APIs), **musicbytes** (shows & venues), **financialbytes** (money, plainly).

## Layout

```
public/                     everything the site serves
  index.html                hub home page
  databytes/index.html      databytes listing page
  data/databytes/           the source of truth (sources, categories, status)
docs/                       notes for maintainers (data format)
scripts/                    verification scripts (step 3)
.github/                    scheduled update workflows (step 4)
wrangler.jsonc              tells Cloudflare to serve the public/ folder
```

## Hosting

- Cloudflare Worker `bigmikesbytes-hub`, connected to this repo; every push to `main` deploys.
- Static files only: `wrangler.jsonc` points Cloudflare at `public/`.
- Live at https://bigmikesbytes.com

## Rules

- Never commit secrets (API keys, tokens). Those go in GitHub / Cloudflare settings, not in files.
- Data changes from automated jobs arrive as commits or pull requests; review before merging.
