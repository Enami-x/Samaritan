# Evidence

Recorded output of real Samaritan runs, unedited. The apps and their bugs are synthetic, and every payment was made in Stripe's test mode.

| Unattended run | Result | Judged by | Length | Cases as expected |
| --- | --- | --- | --- | --- |
| [`20261223T050735Z-full-stripe`](unattended/20261223T050735Z-full-stripe/report.md) | **PASSED** | Stripe's sandbox | 6h 30m | 22 of 22 |
| [`20261223T031647Z-rehearsal-offline`](unattended/20261223T031647Z-rehearsal-offline/report.md) | PASSED | offline test double | 20m | 11 of 11 |
| [`20261222T192023Z-full-stripe`](unattended/20261222T192023Z-full-stripe/report.md) | **FAILED** | Stripe's sandbox | 4h 15m | 14 of 22 |
| [`20261222T182451Z-rehearsal`](unattended/20261222T182451Z-rehearsal/report.md) | PASSED | offline test double | 20m | 11 of 11 |

- The 6h 30m run used commit `5557c7d`. The `contract_sha256` in each of its checkpoints matches the verifier, Stripe reference and app sources of that commit.
- The failed run was killed when the desktop app whose terminal it ran in updated itself. It could not write a final report, so its `report.md` still says RUNNING. One of its cases had also ended with a wrong fix, which the verifier caught. Commit `5557c7d` fixes both problems.
- Both faults in each run, a killed worker and an Omega outage, were planned by the test.

Start with a run's `report.md`. Each case has its own directory with the bug as reproduced (`baseline.json`), the fix (`patch.diff`), the offline proof (`patched.json`) and, where Stripe was used, the proof against Stripe (`sandbox.json`). All events and heartbeats are in the run's `.queue/cases.sqlite3`. The other directories here are earlier single cases.

This folder is ignored by git, so new runs stay local unless they are added with `git add -f`.
