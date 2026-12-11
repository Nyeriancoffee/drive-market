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
- Garages, car hire, imports, and insurance are deferred for a later decision.

## First build slice

This first implementation is a front-end prototype with realistic sample inventory. It demonstrates navigation between cars and parts, search/filtering, seller-type labels, vehicle/part detail views, favorites, seller inquiry and quote forms, seller listing entry with local photo upload and previews, and a payment-method selection preview. A local Python server stores listing records in SQLite and photos in an uploads folder on this computer. The browser-only fallback stores compressed photos in local storage. This is not yet hosted for shared access and does not connect to user accounts, WhatsApp, online checkout, lenders, crypto services, or payment providers.

## Initial product requirements

1. Distinct car and parts browsing modes.
2. Search by vehicle or part details, with location and budget filters.
3. Seller type visible on every vehicle card and detail view.
4. Organization name entered for organization listings.
5. Broker listings clearly distinguish the broker from the owner; owner details respect the owner's visibility choice.
6. Parts listings include compatible vehicle details and condition.
7. Buyers can send a seller inquiry or request quotes for cars/parts.
8. Sellers can start a listing with the correct seller category.
9. Payment options have a designed extension point for Kenyan rails and later country-specific providers.
10. Moderation, identity/authority verification, and payment-provider performance monitoring are required before production transactions.

## Decisions still needed

- Public display name versus legal organization name.
- What seller and vehicle checks the platform can actually perform.
- Whether parts are paid directly to vendors, through platform checkout, or both.
- First payment/financing partners and payment settlement model.
- How an East Africa payment performance index is scored and maintained.
- Final brand name, visual identity, and target countries after Kenya.

## Product references

See [market research](market-research.md) for the platform comparison and source links. The prototype uses original styling and structure, informed by public marketplace workflows.


