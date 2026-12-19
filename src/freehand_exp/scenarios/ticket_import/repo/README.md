# helpdesk — ticket export importer

Loads the nightly helpdesk export (`data/export.csv`) and summarises it.

The export is produced by a vendor system we do not control. Known quirks:

- The file starts with a UTF-8 byte-order mark.
- `created` is ISO (`2026-03-05T14:02:00`), US-style (`Mar 5 2026 14:02`), or Unix epoch seconds.
  All are UTC. Load it as a naive `datetime`.
- `tags` is separated by `|` or `,`, with stray spaces and mixed case. Normalise to a sorted,
  de-duplicated list of lower-case tags; empty means `[]`.
- `csat` is an integer 1–5, written as `4` or `4.0`; blank or `N/A` means no rating (`None`).
- The vendor re-exports edited tickets, so an `id` can appear more than once: the **last** row wins.

`summary(records)` returns `{"tickets": n, "rated": n, "mean_csat": float rounded to 2 places
or None, "by_tag": {tag: count}}`.

Run the tests with `python -m unittest`.
