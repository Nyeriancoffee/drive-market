ALTER TABLE drive_market.listing_payments ADD COLUMN customer_id text,
 ADD COLUMN slots_used integer NOT NULL DEFAULT 0 CHECK (slots_used BETWEEN 0 AND 10),
 ADD COLUMN expires_at text;
ALTER TABLE drive_market.listings ADD COLUMN expires_at text;
CREATE INDEX plan_owner ON drive_market.listing_payments(customer_id,expires_at);
CREATE TABLE drive_market.vehicle_submissions (
 customer_id text NOT NULL, submission_id text NOT NULL, listing_id text UNIQUE NOT NULL,
 payment_reference text NOT NULL REFERENCES drive_market.listing_payments(reference),
 PRIMARY KEY(customer_id,submission_id)
);
ALTER TABLE drive_market.vehicle_submissions ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON drive_market.vehicle_submissions FROM PUBLIC, anon, authenticated;
