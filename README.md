# Drive Market

A Kenya-first car and spare-parts marketplace prototype.

## Run locally

1. Open a terminal in this folder.
2. Run `python server.py`.
3. Open [http://127.0.0.1:8010](http://127.0.0.1:8010).

The local server stores listing details in `marketplace.sqlite3` and uploaded images in `uploads/`. The site also supports an in-browser preview fallback when opened directly as a file, but those listings are only stored in that browser.

## Free public preview deployment

The included `render.yaml` prepares a free Render Web Service deployment. To publish it, push this project to a GitHub repository, sign in to Render, choose **New → Blueprint**, and connect the repository. Render will create a public `onrender.com` address.

This free deployment is a preview only. Render's free service sleeps when idle and has an ephemeral filesystem. Listing records and photos uploaded to the live preview can disappear when the service restarts, redeploys, or sleeps. Do not use it to accept real vehicle listings or seller contact information. A reliable marketplace needs persistent database and photo storage, seller accounts, moderation and abuse controls, secure deployment, and real payment integrations. GitHub Pages is not suitable because this project uses a Python backend. See `docs/product-brief.md` and `docs/market-research.md`.


Use **Choose photos** to select pictures already on your device, or **Take a photo** on a phone to open its camera. The picker accepts common image types, including HEIC/HEIF.

In the first **Start selling** window, select **Upload photo/s** to choose saved device pictures. The **Take a photo** option is available on camera-equipped phones. The same controls remain available in listing details.
