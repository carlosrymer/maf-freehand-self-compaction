# csat — weekly agent CSAT report

Builds the per-agent CSAT leaderboard from survey responses (`data/responses.csv`).

- `config/settings.toml` is the **shared ops config**, also read by the dashboards and the
  paging rules. Its `[report]` table sets `csat_threshold`, `min_responses` and `exclude_segments`.
- A response is *satisfied* when its score (1–5) is **at least** `csat_threshold`.
- An agent's CSAT is the satisfied share of their responses, as a percentage rounded to 1 decimal.
- Agents with fewer than `min_responses` responses are left out of the leaderboard.
- Responses from customers in an excluded segment are ignored; segment names match case-insensitively.
- The leaderboard is sorted by CSAT descending, then agent name ascending.

`build_report(path)` returns a list of `{"agent": str, "responses": int, "csat": float}`.

Run the tests with `python -m unittest`.
