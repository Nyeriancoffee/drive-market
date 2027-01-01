# Drive Market

A marketplace preview for cars and spare parts, starting in Kenya.


 Features
- Browse cars and parts, with search, location and budget filters, and price sorting
- Create an account as a buyer, private owner, broker/agent, dealership, organization/fleet, or parts seller
- Sign in and manage listings published from your customer account across devices
- Save favourites in the browser (not yet synchronized across devices)
- List a car or part with 1–4 photos (JPG, PNG, WebP, HEIC/HEIF, 10 MB each)
- Delete your own listing from the device that created it
- Car listing fees through Paystack (M-Pesa prompt or hosted checkout)
- Admin dashboard at `/admin`: view customer account categories and linked listing counts; hide, restore or delete listings, set availability and offers, view payment and activity logs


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

## Customer accounts
Run `python server.py`, then open http://127.0.0.1:8010 and choose **Sign in → Create an account**.
Customer passwords are hashed using PBKDF2-HMAC-SHA256 with individual salts; server-side sessions
expire after seven days and use HttpOnly, SameSite cookies (Secure outside localhost).
The SQLite migration creates account and session tables and adds a nullable owner ID to listings;
existing listings and guest/device-owner-key publishing remain supported. Signed-in seller accounts
must publish using their selected category and account email; buyers cannot publish while signed in.
Customer categories are self-declared, not verified business identities. Accounts do not grant admin access.

Email verification, password recovery, business verification, synchronized favourites, mandatory
seller registration, and production-grade abuse prevention are not implemented yet.
Before inviting real customers, deploy behind HTTPS with persistent database/upload storage,
backups, monitoring and an appropriate production server. The current free Render filesystem
can lose customer accounts and sessions as well as listings.

Run the local API integration tests without contacting payment providers:
```sh
python -m unittest discover -s tests -v
```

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
| `server.py`, `accounts.py` | API, static files, payments, database, customer authentication |
| `index.html`, `app.js`, `accounts.js`, `styles.css` | Public site |
| `tests/test_accounts.py` | Local HTTP account integration tests |
| `admin*.html/js/css` | Admin dashboard |
| `demo-listings.json` | Sample inventory |
| `docs/` | Product, billing, research and admin notes |
