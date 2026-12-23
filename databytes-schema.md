# databytes data format

The data lives in `public/data/databytes/` so the site can read it directly:

| File | Who writes it | What's in it |
|---|---|---|
| `sources.json` | **Mike** (and approved discovery pull requests) | Every listing and Mike's words about it |
| `categories.json` | **Mike** | The category list shown on the site |
| `status.json` | **The robot only** (verification job) | Freshness results |

The automated job only ever touches `status.json`, so it can never overwrite a
review, a verdict, or a note Mike wrote.

## sources.json: one entry per listing

| Field | Required | What it holds |
|---|---|---|
| `id` | yes | Short unique slug, lowercase-with-dashes. Never changes once set. |
| `name` | yes | Display name |
| `url` | yes | The exact page to send people to (the one the robot checks) |
| `category` | yes | One `id` from `categories.json` |
| `tags` | no | Extra keywords for search |
| `coverage` | yes | `US`, `Global`, or a state code like `CT` |
| `summary` | yes | What it is, one sentence |
| `good_for` | yes | What a regular person would use it for |
| `cost` | yes | `free` · `free_with_account` · `freemium` · `paid` |
| `cost_notes` | no | Where the free part ends |
| `access` | yes | `web`, `api`, `bulk`, `account`: true/false |
| `api` | if api | `docs` link and `auth` (`none`, `api_key`, `token`, `oauth`) |
| `verdict` | yes | `recommended` · `use_with_care` · `avoid` |
| `mikes_take` | yes | Big Mike's honest one-liner |
| `caveats` | no | Flags from the list below |
| `added` | yes | Date it joined the list (YYYY-MM-DD) |
| `reviewed` | yes | Date Mike last reviewed the wording |

### Caveat flags
| Flag | Shown as | Meaning |
|---|---|---|
| `not_fcra` | Not FCRA | Not a consumer reporting agency; can't legally be used for hiring, renting, credit, or insurance |
| `opt_out_available` | Opt-out available | People can remove their own listing |
| `paywall` | Paywall | The useful part costs money |
| `paid_upsell_nearby` | Paid upsell nearby | Free, but paid products sit one click away |
| `affiliate_funnel` | Affiliate funnel | Part of the site routes to paid partners |
| `account_required` | Account required | Free, but needs sign-up |
| `rate_limited` | Daily limits | Daily or hourly caps |
| `state_use_limits` | State use limits | Some states restrict how the data may be used |
| `self_check_only` | Self-check only | Gray area; only check your own exposure |
| `privacy_sensitive` | Privacy-sensitive | Data origin or jurisdiction raises privacy concerns |
| `closing_soon` | Closing soon | Announced shutdown |
| `shut_down` | Shut down | Gone; kept so people know |

Categories marked `"sensitive": true` show an FCRA and ethics note on the site.

## status.json: written by the robot only

Keyed by listing `id`:

```json
{
  "fec-individual-contributions": {
    "state": "live",
    "checked": "2026-12-16T06:00:00Z",
    "last_ok": "2026-12-16T06:00:00Z",
    "http": 200,
    "final_url": "https://www.fec.gov/data/receipts/individual-contributions/",
    "hash": "sha256:…",
    "flags": []
  }
}
```

`state` is one of: `live` · `down` · `redirected` · `paywall_suspected` · `changed` · `unchecked`.
A listing with no entry shows as "Not yet checked."
