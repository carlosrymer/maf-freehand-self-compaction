# billing — cancellation refunds

Computes the prorated refund owed when a customer cancels a subscription.

- `billing/rates.py` is **owned by Finance**: monthly list price per seat and the annual discount.
- Plan names in subscription records come from the CRM in any case (`pro`, `PRO`, `Pro`).
- Monthly plans pay `rate × seats` per period. Annual plans pay `rate × 12 × seats × (1 − ANNUAL_DISCOUNT)`.
- The period runs from `period_start` (inclusive) to `period_end` (exclusive); its length is the
  actual number of days between them. Unused days are the days from the cancellation date to `period_end`.
- Refund = amount paid × unused days ÷ period days, rounded half-up to the cent.
- No refund when the cancellation falls in the last 7 days of the period (unused days ≤ 7),
  or on/after `period_end`.
- `total_refunds` sums refunds across a JSON Lines file of subscriptions.

Run the tests with `python -m unittest`.
