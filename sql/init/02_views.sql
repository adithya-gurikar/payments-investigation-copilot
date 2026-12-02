-- Masked views: the only objects the MCP role can read. Columns are listed
-- explicitly so a new base column is never exposed by accident.
--
-- is_fraud is deliberately absent. It is the answer label, so an agent that
-- could read it could "explain" a flag by looking it up.
--
-- The views run with their owner's rights, so readers need no access to the
-- warehouse schema.

CREATE SCHEMA agent;

CREATE VIEW agent.transactions WITH (security_barrier) AS
SELECT f.transaction_key,
       f.source_trans_num,
       f.date_key,
       d.full_date + f.time_of_day AS transaction_time,
       f.time_of_day,
       f.customer_key,
       f.merchant_key,
       f.amount,
       f.distance_km,
       f.fraud_score
FROM warehouse.fact_transaction AS f
JOIN warehouse.dim_date AS d USING (date_key);

-- City and population are omitted and the ZIP is cut to three digits.
CREATE VIEW agent.customers WITH (security_barrier) AS
SELECT customer_key,
       gender,
       age_band,
       state,
       left(zip, 3) AS zip3,
       job_category
FROM warehouse.dim_customer;

CREATE VIEW agent.merchants WITH (security_barrier) AS
SELECT merchant_key, merchant_name, category
FROM warehouse.dim_merchant;

CREATE VIEW agent.dates WITH (security_barrier) AS
SELECT date_key, full_date, day_of_week, month, quarter, year, is_weekend
FROM warehouse.dim_date;

COMMENT ON VIEW agent.transactions IS 'One row per card transaction';
COMMENT ON VIEW agent.customers IS 'Masked customer attributes';
COMMENT ON VIEW agent.merchants IS 'Merchants and their categories';
COMMENT ON VIEW agent.dates IS 'Calendar attributes';
