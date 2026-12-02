# QuickShip Studio — portfolio demo kit

A ready-to-show portfolio for small paid tasks: **one deployable landing page** and **two runnable Python demos** with tests. Everything is self-contained and uses no third-party packages.

> Live demo: https://quickship-studio.vercel.app · Repository: https://github.com/HouKonaizer/quickship-studio · Contact: `quickship.freelance@gmail.com`.

## Contents

| Path | What it is |
|------|-----------|
| `landing/index.html` | Responsive one-page site, single file, no CDN or build step. Deploy to Netlify Drop or Vercel. |
| `scripts/csv_cleaner.py` | CLI: cleans a messy CSV, deduplicates, writes clean rows, rejects and a JSON report. |
| `scripts/page_extractor.py` | CLI: extracts records from HTML into CSV via simple `tag.class[@attr]` selectors. Checks `robots.txt` in URL mode. |
| `scripts/fixtures/` | Sample inputs so both scripts run offline. |
| `scripts/tests/` | pytest suite (20 tests) covering both scripts and the CLIs. |
| `PITCH.md` | Short English offer + reply templates for Reddit / email. |
| `OUTREACH.md` | Daily routine, three ready replies, own-post template and follow-up. |
| `lead-tracker.csv` | Empty tracker: date, source, post, reply time, service, price, status. |

## Quick start

Requirements: Python 3.10+ (standard library only); pytest only for tests.

```bash
# 1. clean a messy CSV
cd scripts
python csv_cleaner.py fixtures/leads_messy.csv -o clean.csv --rejects rejects.csv --report report.json

# 2. extract records from a page (offline fixture)
python page_extractor.py --html fixtures/listing.html \
  --base-url https://shop.example.com \
  --item "article.card" \
  --fields "title=h2.title,url=a.link@href,price=.price" \
  -o items.csv

# 3. run the tests
python -m pytest tests -q
```

Expected output of step 1: `4 clean / 3 rejected of 7 rows`.
Expected output of step 2: `Done: 3 records -> items.csv`.

Live mode example (only on pages you are allowed to parse):

```bash
python page_extractor.py --url "https://example.com/items?page={page}" --pages 3 \
  --item "article.card" --fields "title=h2.title,url=a.link@href,price=.price" -o items.csv
```

## Landing page

- Single HTML file: no JS framework, no CDN, no fonts to load. Opens offline; a client sees the page instantly.
- The contact form posts through `https://formsubmit.co/ajax/<your inbox>` and delivers messages straight to the inbox; no backend and no data storage on the site. The email links in the page still use `mailto:` as a fallback.
- FormSubmit needs one-time activation: after the first submission, open the confirmation email sent to `quickship.freelance@gmail.com` and confirm the address. Until then, submissions will not arrive.
- Replaceable contact email is defined once: `CONTACT_EMAIL` near the bottom of `landing/index.html`.
- Accessibility basics included: semantic sections, skip link, focus styles, reduced-motion support.

**Publish:** drag `landing/` onto <https://app.netlify.com/drop> (link appears immediately), or push the folder to a new GitHub repo and import it in Vercel as a static site (framework: *Other*, output directory: `landing`).

## How to use this in a client conversation

1. Send the live landing URL as the example of a fast, clean build.
2. Show `csv_cleaner.py` / `page_extractor.py` output files as proof the script actually runs, not just a screenshot.
3. Quote a fixed price from `PITCH.md`, confirm scope in one message, then send the USDT address and network.

Scraped data note: only parse pages you own or sites that permit it; keep the built-in delay and `robots.txt` check. For private or authenticated data, ask for an export instead.

## Replace before sharing

- [x] Contact email `quickship.freelance@gmail.com` in `landing/index.html` (two links + one JS constant)
- [x] Contact email `quickship.freelance@gmail.com` in `scripts/page_extractor.py` (`USER_AGENT`)
- [x] "Selected work" cards link to the live demo and to both scripts in the repository
- [ ] Studio name `QuickShip` if you want your own brand
- [x] Walt USDT/TON deposit address added to `PITCH.md`; P2P Express/Market route to a Russian card is ready (the TRC-20 address would be different)
