# sladesk

Computes first-response SLA breaches for the support queue.

- Targets are in **business hours** (Mon–Fri, 09:00–17:00 UTC): urgent 4, high 8, normal 24, low 72.
- A ticket is breached when the business hours from `created_at` to `first_response_at`
  exceed its target. A ticket with no first response yet is measured up to `as_of`.
- Priorities arrive from the helpdesk export with inconsistent case and whitespace.
- Timestamps arrive as `YYYY-MM-DD HH:MM` or `DD/MM/YYYY HH:MM` (both UTC). Empty means none.
- `breach_rate` is a percentage rounded half-up to one decimal place; an empty list is 0.0.

Run the tests with `python -m unittest`.
