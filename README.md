# Big Mike's Bytes

Free, hand-curated data, tools, and Northeast rock shows — every listing honestly described and re-checked on a schedule.

Hub site for: **databytes** (data sources & APIs), **musicbytes** (shows & venues), **financialbytes** (money, plainly).

## Layout

```
public/        the site Cloudflare Pages serves (static files)
data/          the source of truth: one JSON file per collection (coming in step 2)
scripts/       verification + build scripts (coming in step 3)
.github/       scheduled update workflows (coming in step 4)
```

## Hosting

- Cloudflare Pages, connected to this repo; every push to `main` deploys.
- Build: none for now. Output directory: `public`.

## Rules

- Never commit secrets (API keys, tokens). Those go in GitHub / Cloudflare settings, not in files.
- Data changes from automated jobs arrive as commits or pull requests; review before merging.
