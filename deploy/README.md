# deploy/

`github-pages-workflow.yml` is **parked and unused**. The token I publish with doesn't have
GitHub's `workflow` scope, so a push that adds anything under `.github/workflows/` is rejected.
The site is published by `scripts/deploy_pages.sh` instead. It force-pushes `site/` to the root of
a `gh-pages` branch, which turns Pages on, and mirrors it into `docs/` on `main`. If your token can
install workflows, move this file to `.github/workflows/` and it does the same job.
