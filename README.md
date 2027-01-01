# Drive Market

A marketplace preview for cars and spare parts, starting in Kenya.


 Features
- Browse cars and parts, with search, location and budget filters, and price sorting
- Save favourites in the browser
- List a car or part with 1–4 photos (JPG, PNG, WebP, HEIC/HEIF, 10 MB each)
- Delete your own listing from the device that created it
- Car listing fees through Paystack (M-Pesa prompt or hosted checkout)
- Admin dashboard at `/admin`: hide, restore or delete listings, set availability and offers, view payment and activity logs


Tech
Python standard library server, SQLite, and plain HTML, CSS and JavaScript. No packages to install.
Run locally
Requires Python 3 (tested on 3.12).



## Configuration
| Variable | Purpose | Default |
|---|---|---|
| `HOST` / `PORT` | Server address | `127.0.0.1` / `8010` |
| `MARKETPLACE_DATA_DIR` | Database, uploads and log location | project folder |
| `ADMIN_USERNAME` | Admin sign-in name (no colon) | unset (admin disabled) |
| `ADMIN_PASSWORD` | At least 16 characters | unset (admin disabled) |
| `PAYSTACK_SECRET_KEY` | Paystack key; use a test key while developing | unset (payments disabled) |

The server reads real environment variables; it does not load a `.env` file. Never commit secrets.

## Listing fees
| Plan | Fee |
|---|---|
| Private, 7 days | KES 500 |
| Private, 30 days | KES 1,500 |
| Dealer/broker starter, weekly | KES 750 |
| Dealer/broker starter, monthly | KES 2,250 |

Parts listings are currently free. Listing periods and stock limits are not yet enforced.

## Deployment
`render.yaml` deploys to Render's free plan. Its filesystem is temporary, so listings, photos and payment records can be lost on restart or redeploy.

## Project layout
| Path | Contents |
|---|---|
| `server.py` | API, static files, payments, database |
| `index.html`, `app.js`, `styles.css` | Public site |
| `admin*.html/js/css` | Admin dashboard |
| `demo-listings.json` | Sample inventory |
| `docs/` | Product, billing, research and admin notes |
