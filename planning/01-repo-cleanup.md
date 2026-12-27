# 01: Repo cleanup and ETL test isolation

## Goal

Make the docs match the code, and make the test suite pass whether or not the
real dataset is loaded. Out of scope: any change to the schema or ETL behaviour.

## Decisions

- **Plans live in `planning/`, one page per step.** The project guide is already
  the full specification, so a heavier spec tool would repeat it.
- **Plans and `docs/images/` are tracked.** `CLAUDE.md`, the skills, the guide and
  its PDF stay local.
- **ETL load tests count only their own rows.** They expected exact table totals,
  which only holds in an empty warehouse. Filtering is simpler than a second test
  database, and the role tests keep checking the real one.

## Preflight

- [x] Docker is running. Verify: `make up` exits 0.

## Tasks

- [x] Add the roadmap, this plan and two project skills. Verify: the files exist.
- [x] Correct the README layout and the status in `CLAUDE.md`. Verify: every path
      not marked "planned" in the README exists.
- [x] Track `docs/images/` but not the guide. Verify: `git check-ignore
      docs/PROJECT_GUIDE.md` prints the path, and does not for
      `docs/images/architecture.png`.
- [x] Confirm the full load. Verify: `load_batch` has a finished batch for each
      file, with 1,296,675 and 555,719 rows read, and rows read equal rows loaded
      plus quarantined.
- [x] Isolate the ETL load tests. Verify: `make test` passes with the full dataset
      loaded, and fact row counts are the same before and after.

## Result

Finished 2026-12-26.

- Full load confirmed: 1,296,675 and 555,719 rows read and loaded, 0 quarantined.
  Fraud rows are 7,506 and 2,145, matching the CSVs.
- The warehouse holds 999 customers, 700 merchant and category pairs, and 730 dates.
  2020-02-29 is missing because the source has no transactions that day.
- Before the fix, 2 of 113 tests failed with the data loaded. Now all 113 pass, both
  with the full dataset and in a temporary empty database. Row counts did not change.
