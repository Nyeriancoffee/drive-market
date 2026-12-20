# Seller subscriptions and billing

**Status:** Pricing reference approved for the initial Kenya launch; payment implementation remains pending  
**Initial market:** Kenya  
**Hosting during development:** Render; production infrastructure must remain portable

## Decisions recorded

- Keep public browsing available without an account.
- Provide a free entry tier so private sellers and new marketplace users can participate.
- Offer paid monthly plans to brokers, dealerships, organizations and parts businesses.
- Treat listing promotion as an optional advertising add-on, separate from subscription access.
- Offer M-Pesa renewal prompts that the customer approves each billing period, and card auto-renew where the selected payment provider supports it.
- Keep plan prices, listing caps and billing settings in server-managed configuration so they can change without editing frontend code.
- Use the publicly listed Motifiti rates as Drive Market's initial pricing reference: private car sellers pay KES 500 per vehicle for 7 days or KES 1,500 for 30 days; dealer capacity plans start at KES 750 per week. Larger dealer tier prices must be set before offering those tiers.
- Show the applicable listing fee and term before a seller submits a car listing. Do not activate a listing from a browser-side payment claim; only publish after payment is confirmed by a provider webhook or transaction verification.
- Keep spare-parts listing charges separate from vehicle charges until a parts price is chosen. Motifiti's public parts-selling page currently advertises free parts listings; treat this as a comparison point, not a Drive Market price decision.
- Do not charge a sale commission as part of the subscription model. Drive Market currently connects buyers and sellers rather than completing vehicle transactions.

## Current constraints

The live prototype has no user accounts, seller dashboard, subscription data model, real checkout, payment webhook or persistent production storage. The listing form is anonymous. A subscription cannot safely control listing limits until a listing belongs to an authenticated seller account. A browser success page must never activate a plan by itself.

Render is a development host for this cycle. Its current free service filesystem is temporary, so it must not hold the production database or listing photos. The app should use database and object-storage interfaces configured through environment variables; local SQLite and local files remain development-only adapters.

## Proposed plan shape

The private car listing prices above are the approved starting reference. Motifiti's public FAQ describes dealer capacity tiers of 10, 50, 150 and 300 cars and says prices start at KES 750/week, with monthly payment about 25% cheaper, but does not publish each tier's exact price. Drive Market should publish only a dealer tier whose exact fee is configured; until then, larger capacities require a custom quote. Confirm local seller response and conversion before treating these benchmark rates as permanent.

| Plan | Intended seller | Initial entitlement |
|---|---|---|
| Free | Private owner or new seller | A small configurable number of standard active listings; direct seller contact |
| Broker | Broker/agent | Higher active listing cap, public broker profile, listing management tools |
| Business | Dealer, organization or parts seller | Business profile, multiple active listings, stock management and basic performance reporting |
| Promotion add-on | Any eligible seller | Temporary featured placement, charged separately from the monthly plan |

Plan cards must state the price, billing period, active listing limit, included features, renewal behavior, tax treatment and cancellation terms before checkout. A featured placement must not promise a sale or a specific number of inquiries.

Market examples show different approaches: [Automart](https://www.automart.co.ke/pricing/) advertises a free standard listing and paid sponsored placement, while [Vozilo](https://vozilo.co.ke/how-to-pay-for-postings) lists per-vehicle and featured-post fees. These public prices are reference points only and may change.

## Payment behavior

Paystack is a candidate Kenya payment provider, not a final provider selection. Its Kenya documentation lists cards, M-Pesa, Airtel Money, PesaLink, Apple Pay and Google Pay as channels. Its subscription documentation says automated subscriptions are charged via bank card, and its support documentation says M-Pesa is not currently available for recurring charges. Therefore:

- The seller checkout uses Paystack hosted checkout for Kenya payment methods enabled on the merchant account (M-Pesa, Airtel Money, cards, PesaLink/bank transfer, Apple Pay and Google Pay where available). These are payment methods, not pricing plans. The server initializes checkout and verifies the provider reference, KES amount and success status before accepting a car listing. The browser never supplies the authoritative fee amount.
- Add crypto quote choices as explicit asset/network pairs: USDT on Tron (TRC20) or Ethereum (ERC20), USDC on Ethereum (ERC20) or Solana (SPL), and BTC on Bitcoin mainnet. This is a narrow initial set drawn from the issuers' supported protocols; do not accept bridged/lookalike tokens or transfers on an unselected network. Before enabling crypto payment, configure and verify the receiving address for each pair, show it with the network name and a copyable address, and reconcile confirmations server-side. Never request a seed phrase or private key. Never tell a seller to send funds until the checkout can issue a verified payment instruction.
- Brokers and dealers can select the public plan capacities: Starter (up to 10 cars) at KES 750/week or KES 2,250/month (derived from the FAQ's approximate 25% monthly discount), Growth (up to 50), Pro (up to 150), and Fleet (up to 300). The larger plans require a configured quote and must not be presented as payable until their exact prices are approved.

- **Card:** Offer auto-renew only after the customer explicitly authorizes recurring card billing through the provider's hosted or compliant checkout.
- **M-Pesa:** Create an invoice for each cycle and ask the seller to approve the payment prompt. Extend the subscription only after server-side verification confirms successful payment.
- **Payment status:** Treat provider webhooks as the authoritative signal. Verify signatures, store the provider reference, process events idempotently, and use transaction verification to recover delayed or missing callbacks.
- **Failure/recovery:** Notify the seller, allow a configurable grace period, keep existing listings visible during grace, and prevent new listings or boosts when plan entitlements lapse. Never delete listing data because a payment failed.
- **Cancellation:** Let sellers stop auto-renew without immediately removing entitlements already paid for. Clearly show the effective expiry date.

Provider sources: [Kenya payment channels](https://paystack.com/docs/v2/ke/payments/channels), [subscription lifecycle](https://paystack.com/docs/v2/payments/recurring/subscriptions), and [M-Pesa recurring-payment limitations](https://support.paystack.com/en/articles/2128322).

## Required product features

### Seller identity and access

- Seller registration and sign-in; public browsing remains account-free.
- Seller profile with private contact data, public display name, seller category and country.
- Organization/team membership with owner and staff roles for business accounts.
- Listing ownership enforced server-side on create, update, archive and delete actions.
- Email/phone verification, secure sessions, CSRF protection, abuse throttling, password reset and account deletion/export paths.

### Subscription lifecycle

- Server-managed plan catalog and entitlement rules.
- Subscription states: pending, trialing if enabled, active, past due, non-renewing, cancelled and expired.
- Start, renew, change plan, cancel renewal and restore flows.
- Invoice/receipt history, provider references, currency, amount, tax/fee detail and payment method label; never store card numbers or M-Pesa PINs.
- Listing caps checked on the server, not just hidden in the browser.
- Grace-period and expiry jobs that are safe to retry.
- Admin view for subscription and payment history, with audited manual corrections and refund tracking.

### Listing operations and performance

- Paginated search endpoints and database indexes for active listings, seller, location, price, category and created time.
- Upload photos directly to durable object storage using short-lived signed uploads; validate size, file signature and image dimensions server-side.
- Background tasks for image resizing, cleanup, email/SMS notices, and expiring listings; the request handler should not wait on slow external calls.
- Database migrations, point-in-time backups, restore procedure and health monitoring.
- Idempotency keys for checkout and webhook event IDs to prevent duplicate charges or duplicate subscription extensions.
- Log provider reference and outcome without logging passwords, full payment credentials or other unnecessary personal data.

## Implementation sequence

1. **Foundation:** Choose authentication, PostgreSQL and S3-compatible photo storage; add migrations and move listing ownership into seller accounts.
2. **Entitlements:** Add configurable plan catalog, seller dashboard, listing caps and subscription state transitions without enabling paid checkout.
3. **Sandbox billing:** Implement a payment-provider adapter, hosted checkout, M-Pesa renewal prompts, card recurring authorization, signed webhook handling and invoice history in sandbox mode.
4. **Operations:** Add admin review, notification/retry jobs, monitoring, backups, cancellation/refund handling and billing support content.
5. **Production readiness:** Validate real seller flows, restore a database backup, exercise duplicate/delayed webhooks, confirm provider account approval, then switch production secrets and payment mode.

Render can host development previews, but production configuration should be portable through `DATABASE_URL`, object-storage settings, payment-provider keys, webhook secrets, app base URL and email/SMS credentials. Secrets belong in the host's secret manager, never in Git. Paystack checkout requires `PAYSTACK_SECRET_KEY` in the host's secret environment. The Render blueprint declares this variable without a value; set a Paystack test secret key in the Drive Market web service before testing checkout, then use a live key only after merchant approval and production readiness. Never put the secret in Git or chat. Listings without a matching server-verified paid reference are rejected before photo files are written. Crypto methods remain unavailable until a supported receiving address and transaction verification/monitoring method are configured. Spare-parts listing prices remain undecided and are outside this vehicle-fee checkout.

### M-Pesa listing payments

Selecting M-Pesa asks for the Kenyan number that should receive the prompt. The server calculates the fee and starts a Paystack mobile money charge. The browser checks the reference until the server verifies the amount and currency. Photos are uploaded only after verification. Retrying an unconfirmed request uses the same reference to reduce duplicate prompts.

Paystack test keys simulate M-Pesa using 0710000000 without sending a real phone prompt. A real STK prompt requires an approved Paystack live account, a live secret key and an eligible M-Pesa number. Keep the key in the Render environment. Never share it in chat or commit it to Git.

## Launch measures

- Active paying business sellers and subscription renewal rate.
- Active listings per seller and share of listings receiving at least one buyer inquiry.
- Checkout completion and payment success by channel.
- Failed renewal recovery rate and support contacts per billing cycle.
- Paid promotion views and inquiries compared with standard placements.

Do not optimize for subscription count alone: the plans need to produce useful live inventory and buyer inquiries.
