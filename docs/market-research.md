# Market research: vehicle and spare-parts marketplace

**Status:** Discovery draft  
**Prepared:** 11 December 2026  
**Initial market:** Kenya; East Africa expansion in scope.

## 1. Confirmed purpose and audiences

The proposed website is for car buyers, private sellers, businesses/organizations selling vehicles, brokers/agents sourcing or listing cars for others, and different spare-parts sellers. Visitors should be able to browse/contact sellers, buy vehicles, and request dealer quotes. The initial order and business model for direct contact, quotes, checkout, deposits, and held payments remain to be decided.

The user wants each car clearly labeled as a private sale or as sold by an organization, with the organization name entered. A broker listing makes it important to distinguish the person/account posting the ad from the vehicle owner and the person authorized to sell it.

## 2. Main finding

**Closest all-round Kenya reference: [Cada](https://cada.ke/).** Its public site combines cars, parts, garages, private sellers, dealers, brokers/agents, and business tools. Its terms explicitly address buyers, private sellers, dealers, garages, parts shops, brokers and agents. See its [home](https://cada.ke/), [cars](https://cada.ke/cars), [parts](https://cada.ke/parts), [sell](https://cada.ke/sell), and [terms](https://cada.ke/terms).

**Best Kenya reference for explicit seller-type categories: [kemotives](https://www.kemotives.co.ke/dealers).** The public seller directory separates dealerships, individual sellers, brokers and spares/accessories sellers, with county and verification filters. It combines cars and parts, seller profiles, comparison and direct contact. See [directory](https://www.kemotives.co.ke/dealers), [about](https://www.kemotives.co.ke/about) and [support](https://www.kemotives.co.ke/support).

**Best regional example of per-listing seller labels: [Motocar](https://motocar.africa/) in Uganda.** Its public page says each car listing identifies the seller as Owner, Verified Broker or Dealer. This closely matches the requested transparency, though Motocar is car-focused.

## 3. Reference comparison

| Site | Focus | Useful patterns | Fit |
|---|---|---|---|
| [Cada](https://cada.ke/) (Kenya) | Cars, parts, garages, business tools | Separate car/parts paths; structured car filters; business onboarding for dealers, garages, parts shops and agents; private-car listing steps ask for ID and logbook; terms discuss broker authority. | Closest overall benchmark. Clearly distinguish third-party listings from platform-owned stock if our business ever sells inventory. |
| [kemotives](https://www.kemotives.co.ke/dealers) (Kenya) | Cars, spares, accessories | Directory filters by dealership, individual seller, broker and parts seller; seller stock/profile pages; comparison; call/WhatsApp; verification described separately from inspection. | Strong local benchmark for seller labels, directories and role/verification distinction. |
| [Motocar](https://motocar.africa/) (Uganda) | Cars | Every listing reportedly shows Owner, Verified Broker or Dealer; location, budget, body-type and car search; direct WhatsApp. | Most directly relevant seller-label pattern. Extend to organization and parts vendors. |
| [AutoJiji](https://autojiji.co.ke/) (Kenya) | Spare parts | Select a car before searching; part fitment; vetted vendor profiles/ratings; request-a-part; order tracking/returns are described. | Strong parts-specific discovery reference; operational promises should only be adopted if we can support them. |
| [Carjo](https://carjo.co.ke/) (Kenya) | Parts, accessories, hire, cars, services | Multiple automotive categories; parts search and request flow where sellers can respond with offers. | Useful for quote-led parts discovery and navigation. Site-published payment/delivery claims were not independently verified. |
| [Autofiti](https://autofiti.co.ke/faq/) (Kenya) | Cars, parts and automotive services | FAQ describes private sellers, dealers, parts shops, service providers, account/listing and payment help. | Good reference for breadth and help content; detailed live workflows were not independently exercised. |
| [FundiSpare](https://fundispare.co.tz/) (Tanzania) | Parts, sellers, mechanics | Separate customer, seller and mechanic accounts; verified supplier profiles and part requests. | Regional parts reference if mechanics/services are considered. |
| [Wavuka](https://www.wavuka.com/about) (Tanzania) | Cars and parts | Private sellers and dealers; location filters, direct messages, comparison and buyer alerts. | Regional all-in-one reference for discover/compare/contact. Public claims need hands-on validation. |
| [BongoAuto](https://autobongomotors.co.tz/) (Tanzania) | Cars and spare parts | Cars, parts, reseller posting, inspection/shipping information and buyer guides. | Regional reference for inventory plus adjacent services; confirm service availability before treating as requirements. |
| [Jiji Kenya](https://jiji.co.ke/) | Broad classifieds including cars and parts | Separate vehicle and parts classifieds within a large general marketplace; direct discovery/contact. | Useful general classifieds benchmark; less automotive-specific than focused platforms. Parts category example: [Nairobi listings](https://jiji.co.ke/nairobi/car-parts-and-accessories/spare). |

## 4. Patterns to carry into requirements

### Seller identity and authority

Show seller type on search cards, listing details and seller profiles. Candidate categories: **Private owner**, **Dealership**, **Broker/agent**, and **Organization/fleet**. For organizations, capture the seller’s public business/organization name. Keep poster identity separate from vehicle owner and record whether a broker is authorized to sell. Broker profile information should be public by default, with an opt-out. Whether the vehicle owner's identity is public remains a separate consent decision.

Keep three facts separate: seller type, seller verification, and vehicle inspection. A verified dealer/identity badge does not prove a particular vehicle was inspected or has clear title. Explain what a check covers and when it happened.

### Distinct paths for cars and parts

Car search can use make/model/year, price, mileage, body type, transmission, fuel, condition, location and stock status. Parts need part name/number, condition (genuine, used, aftermarket, refurbished), compatible vehicle, brand, vendor, location and availability. AutoJiji’s choose-your-car-first interaction and Cada’s fitment/part-number filters are strong examples.

### Listings plus requests

Support a buyer request for an unavailable/unclear part and a request-a-quote flow for dealers. Capture needed item or vehicle, specifications, location, budget and contact preference, then route it to suitable sellers. Decide how sellers receive and respond to leads.

### Kenya first, regional-ready

Use explicit country and location fields. A regional rollout affects currency, phone formats, languages, verification, delivery, payments, import information and buyer guidance. Kenya can be the first market while the data model accounts for other East African countries.

## 5. Candidate initial requirements

These are research-backed candidates, not final commitments:

1. Separate car and parts discovery while keeping both accessible from the main site.
2. Permit browsing and searching without login; require accounts for saved searches and seller actions.
3. Require a seller type on every car listing: private owner, dealer, broker/agent or organization/fleet.
4. For organization sellers, capture a seller-entered public business/organization name.
5. For broker listings, record owner/authority relationship and decide what evidence and moderation are needed.
6. Give parts sellers profiles and structured listings with compatibility and part condition.
7. Treat direct contact and request-a-quote as primary flows; decide whether checkout/deposits belong in launch or a later phase.
8. Provide moderation and user reporting for suspicious, duplicate, inaccurate or sold listings.
9. Describe verification and inspection badges precisely and separately.
10. Keep country, location, currency and onboarding country-aware for East Africa growth.

## 6. Decisions and open questions for the product brief

### Decisions recorded

- **Launch market:** Kenya. Add other East African countries when demand calls for them.
- **Broker visibility:** Broker profile information should be public by default, with the broker able to choose otherwise. The vehicle owner's identity is a separate consent decision.
- **Later-phase services:** Garages, vehicle hire, imports and insurance will be decided later.
- **Payment direction:** Cover standard Kenyan payment instruments and a mix of working payment platforms, with options for cash, debit/credit, mobile money, bank transfer, cryptocurrency, and financing/credit. For East Africa expansion, select integrations using a performance index. Candidate measures include payment success rate, uptime, settlement time, country coverage, fees, and dispute/refund support. Current official materials describe Kenyan mobile-money and merchant PSP rails, while crypto service provision is subject to Kenya's VASP licensing framework. See [CBK's authorized PSP directory](https://www.centralbank.go.ke/wp-content/uploads/2026/08/Directory-of-Authorized-Payment-Service-Providers-August-7-2026.pdf), [Paystack Kenya payment channels](https://paystack.com/docs/v2/ke/payments/channels), and the [CBK/CMA notice on Kenya's VASP regulations](https://www.centralbank.go.ke/wp-content/uploads/2026/11/CBK-CMA-Public-Notice-Operationalisation-of-the-VASP-Regulations-2026-.pdf). These are references for discovery, not a final provider shortlist.

### Open questions

- For organizations, should the public label show trading name, legal name, both, or a configurable display name?
- Should a vehicle owner's identity be public, visible only to approved buyers, or kept private while showing that a broker's authority was checked?
- Which seller and vehicle checks can the platform actually perform?
- Will parts be bought directly from vendors, through the platform, or both?
- Which Kenyan payment providers and financing partners should be supported first, and should money be collected by the platform or paid directly to sellers/lenders?
- What minimum performance score should a payment platform meet for inclusion, and who will monitor that score?

## 7. Research limits

This desk research uses public product pages, help/FAQ content, seller pages and terms available on 11 December 2026. It records what sites publicly describe; it does not independently validate stock, safety, service performance, checkout, payment handling or delivery. Features, prices, policies and availability change. These are product references, not recommendations to copy branding, text or visual design.

## 8. Mock stock pricing references

The prototype's demo inventory uses common Kenya listings and approximate asking prices, not live stock or price guidance. Current public examples show 2010 Toyota Vitz listings across roughly KSh 490,000–880,000, 2017 Toyota Probox examples commonly around KSh 900,000–1,350,000, and 2019 Mazda CX-5 examples around KSh 2,750,000–3,450,000. Parts examples include Vitz brake pads near KSh 5,200, a Toyota 1NZ alternator near KSh 7,500, an Axio headlamp around KSh 8,000, and a Note e-Power inverter around KSh 57,000. These amounts vary by condition, grade, chassis, seller, stock and date; each mock listing is labeled as sample content.

Sources checked 12 December 2026: [Cars45 2010 Toyota Vitz listings](https://www.cars45.co.ke/listing/toyota/vitz/2010), [Cars45 2017 Toyota Probox listings](https://www.cars45.co.ke/listing/toyota/probox/2017), [Garika 2019 Mazda CX-5 listings](https://garika.co.ke/used-cars/mazda/cx-5/2019), [Vitz brake pads](https://rmotorparts.com/products/toyota-toyota-vitz-brake-pads--f476bb84-8984-4bde-9c9d-7e0c7a30017d), [Toyota 1NZ alternator listing](https://jiji.co.ke/nairobi-central/car-parts-and-accessories/toyota-1nz-alternator-for-probox-fielder-nze-axio-premio-l14KnPrnUwa0Gbn0rJWHpSXZ.html), [Toyota Axio headlamp](https://www.mspares.co.ke/shop/single_product/1050), and [Nissan Note e-Power inverter](https://www.calhanautotechsolutions.co.ke/shop/batteries).


