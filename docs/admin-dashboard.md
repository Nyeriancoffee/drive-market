# Admin dashboard

## What it manages

Open `/admin` on the deployed site. The dashboard lists demo samples and seller-submitted vehicle and parts listings. Seller entries include contact, asking price, location, and submission date. Admins can search/filter the inventory, hide or restore any listing, and permanently delete seller submissions and their uploaded photos.

Demo cars and parts can be hidden or restored from the dashboard. They cannot be permanently deleted because they are sample content tracked in the project files.

## Configure access on Render

The admin API remains disabled until both credentials are configured. In the Render service's **Environment** settings, add:

| Key | Value |
|---|---|
| `ADMIN_USERNAME` | An admin sign-in name (do not include a colon) |
| `ADMIN_PASSWORD` | A unique password with at least 16 characters |

Save the environment changes and let Render restart the service. Then open `https://drive-market-e-africa.onrender.com/admin` and sign in. Credentials are kept in page memory only and must be entered again after a page reload.

Use the dashboard over HTTPS. Do not put the password in source files, GitHub, or a public message. The username and password protect the admin API; the page shell itself contains no listing data and can be loaded before sign in.

## Current limits

- Seller listings are stored in the current SQLite database. Render's free filesystem can be reset by service changes, so listing history is not durable yet.
- Hiding removes a listing from public browsing while keeping it available in admin. Restoring makes it visible again.
- Deleting a seller submission permanently removes its database record and uploaded listing photos.
- The dashboard does not yet manage seller accounts, subscriptions, or payment disputes.
