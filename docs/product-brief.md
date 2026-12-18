# Product brief — automotive marketplace

**Status:** Initial build brief (discovery draft)  
**Launch market:** Kenya  
**Expansion:** Other East African countries when demand supports expansion  
**Working product name:** Drive Market (temporary; branding is undecided)

## Product goal

Create one digital marketplace where people can discover cars and spare parts, understand who is offering them, and contact the right seller or request a quote. The experience serves individual buyers and sellers, brokers/agents, dealerships and other organizations, and parts vendors.

## Audiences

- Buyers looking for a car or spare part.
- Private owners listing their own cars.
- Brokers/agents listing or sourcing cars for another owner.
- Dealerships and organizations/fleets selling vehicles.
- Spare-parts shops and independent parts sellers.

## Confirmed direction

- Kenya is the launch market; add East African countries based on demand.
- Car listings must clearly identify the seller as a private owner, dealer, broker/agent or organization. Organization sellers can enter their public business name.
- Broker profile information is public by default, with an opt-out. The vehicle owner's identity is a separate consent choice.
- Buyers should be able to browse/contact, buy, and request dealer quotes. The exact purchase workflow and payment collection model are still undecided.
- Desired payment coverage includes cash, debit/credit, mobile money, bank transfers, cryptocurrency, and financing/credit. Integrations should cover working platforms, selected by a performance index for regional reliability and coverage.
- **Seller monetization:** For the Kenya launch, use Motifiti's public rates as the starting reference: private car listings at KES 500 per vehicle for 7 days or KES 1,500 for 30 days; dealer capacity plans start at KES 750/week. Exact prices for higher dealer capacities remain to be configured. Show the fee and term before submission; payment must be verified server-side before a paid listing is published. Parts pricing is a separate decision. Support M-Pesa payment prompts and card checkout where connected; do not simulate successful payment.
- Garages, car hire, imports, and insurance are deferred for a later decision.

## First build slice

The current public site is a development preview on Render, backed by a Python server and SQLite/local photo storage. It demonstrates cars and parts browsing, search/filtering, seller labels, listing entry, and a buyer payment-method selection preview. A protected admin dashboard at `/admin` supports review, hiding/restoring, and deleting seller-submitted listings. Seller accounts, seller-fee checkout, subscription billing, live seller messaging, lenders, crypto services, and payment-provider integration are not yet implemented. Render's free filesystem is temporary, so this preview is not a production marketplace. See [subscriptions and billing](subscriptions-and-billing.md) for the production capability plan and [admin dashboard](admin-dashboard.md) for its setup.

## Initial product requirements

1. Distinct car and parts browsing modes.
2. Search by vehicle or part details, with location and budget filters.
3. Seller type visible on every vehicle card and detail view.
4. Organization name entered for organization listings.
5. Broker listings clearly distinguish the broker from the owner; owner details respect the owner's visibility choice.
6. Parts listings include compatible vehicle details and condition.
7. Buyers can send a seller inquiry or request quotes for cars/parts.
8. Sellers can start a listing with the correct seller category.
9. Public browsing does not require login; seller accounts are required to publish and manage listings.
10. Enforce free and paid subscription entitlements on the server, including active-listing caps and expiry/grace behavior.
11. Support M-Pesa approval per renewal and card auto-renew only where the selected provider supports it; verify all payment changes server-side.
12. Payment options have a designed extension point for Kenyan rails and later country-specific providers.
13. Moderation, identity/authority verification, durable storage, backups, and payment-provider performance monitoring are required before production transactions.
14. Admin access is protected by server-side credentials; admins can review, hide/restore demo and seller listings, and permanently delete seller submissions with their uploaded photos.

## Decisions still needed

- Public display name versus legal organization name.
- What seller and vehicle checks the platform can actually perform.
- Whether parts are paid directly to vendors, through platform checkout, or both.
- First payment/financing partners and payment settlement model.
- Exact seller subscription prices, included active listing counts, billing interval and grace period.
- How an East Africa payment performance index is scored and maintained.
- Final brand name, visual identity, and target countries after Kenya.

## Product references

See [market research](market-research.md) for the platform comparison and source links. The prototype uses original styling and structure, informed by public marketplace workflows.


