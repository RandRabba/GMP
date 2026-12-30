# GMP: deployment and operational gaps

29 December 2026; storage and CI updated 30 December 2026. **The GMP service has not been deployed.** Only Firestore indexes and access rules were deployed, to the test project `gmp-verification-test`. **Production Firestore remains untested, and nothing was deployed to `dmsa-d5604`.** No hosting provider or monitoring platform was chosen or contacted. Task 9 added a tool that creates the target protocol file (`DMS_GMP_TARGET_PROTOCOL_PATH`); it changed nothing else here. Task 10 added the counter `gmp_target_calculations_refused_total`; no alert uses it yet. Task 11 prepared the tests for a real Firestore project and made the log name the cause of storage failures. Task 14 ran the contents of the container on Linux and added a check for the first hosted environment. The operating instructions are in `Backend/DEPLOYMENT.md` and `Backend/RUNBOOK.md`.

## 1. What is ready and what is missing

| Area | Ready, tested on this computer | Missing |
|---|---|---|
| **Container** (R33) | Dockerfile with a fixed base image, a SHA-256 for every package, a non-root user and a health check. The contents of the image were run on Linux: start, refusal without configuration, health, stop, and all tests | A host. GitHub Actions built the image and started it (run 52782371084); it was not published |
| **Start** (R33, R35) | The service checks its configuration first and does not start if a setting is missing or invalid | Real settings, secrets and an address |
| **Storage** (R31) | Everything passes on the Firestore emulator. Every operation has a 10-second limit. **Done on the real test project `gmp-verification-test`:** indexes and access rules deployed; 8 failures in the first run, because the indexes were not ready; then 15 passed, 0 skipped (`../GMP_UPDATED_REQUIREMENT_SCORE_LEDGER.md`, section 4) | Production Firestore is untested. Load from many patients is untested |
| **Backup** (R32) | Export, check and restore; damaged, mixed or incomplete files are refused; an interrupted restore can be repeated. A command for scheduled backups that keeps the newest ones. A full restore drill with both backends | A scheduler, automatic platform backups, encrypted storage, and a restore exercise there |
| **Monitoring** (R34) | Counters without patient data, and a monitor command that reports six kinds of problems and sends them to an https address. Undelivered alerts are repeated | A service that receives the alerts and informs a person; confirmed limits |
| **CI** (R37) | Workflow for all suites except the browser and Android tests. **Done:** all 9 jobs green for commits `2c5ce69` (run 52766873999) and `5c7bdf2` ([run 52782371084](https://github.com/RandRabba/GMP/actions/runs/52782371084)) | - |
| **Scheduled jobs** | Protected addresses for clean-up and for repeating a failed regeneration | A scheduler that calls them |
| **Real services** (R29, R38) | Local tests with live local servers, and the whole app on an Android virtual device. One command checks a hosted environment (`Backend/TESTING.md`, section 4c) | Firebase sign-in, a physical phone, and a test of the whole chain |

## 2. Behaviour during failures

| Situation | What happens | What the client should do |
|---|---|---|
| Storage fails or does not confirm a write | 503. GMP does not repeat an unconfirmed write | Repeat the **same request ID**. It returns the stored plan or finishes the request |
| The answer is lost or the client disconnects | GMP finishes the request | The same |
| Two requests at the same time | One becomes active; the other follows it or gets 503 | Repeat on 503 |
| A connection was idle | The server keeps it open for 75 seconds | Nothing |
| A regeneration fails for a technical reason | It stays owed and is counted | The scheduler repeats it |

**Still uncertain until there is a platform:** time limits of its load balancer or proxy, limits of real Firestore under load, behaviour when an instance is stopped during a request, and several instances working together. A 90-day plan is the largest answer and should be tested first.

## 3. What the project lead must provide

1. A hosting platform and the person responsible for it.
2. A **non-production** Firebase project, separate from patient data. `gmp-verification-test` exists and was used for the storage tests; sign-in was not tested there.
3. An https address for GMP and one for the System Backend.
4. A place for secrets. Never in the repository.
5. Encrypted storage and a retention period for backups.
6. A service that accepts alerts over https, and the people who receive them.
7. One Android test device.

## 4. Checks for the first staging deployment

1. The container job in CI is green. **Done** for commit `5c7bdf2`.
2. The service refuses to start with an empty configuration, then starts with the staging one.
3. `/gmp/health` answers. It reports that no production inputs are ready, and that is correct.
4. A test patient signs in with real Firebase and gets a clear refusal, because nothing is released.
5. The Firestore indexes exist, and a client cannot read GMP's collections directly. **Done** on `gmp-verification-test`; repeat it if staging uses another project.
6. A backup is exported, checked and restored into an empty project.
7. A deliberate failure produces an alert that reaches a person.
8. The app on a phone completes the same flow.

`Backend/integration/staging_check.py` does checks 3 and 4 and also tests https, limits, browser access, patient separation, the doctor's page and monitoring. `Backend/tests/test_gmp_firestore_real_project.py` does check 5. The others stay manual.

Use only synthetic patients for all of these. A synthetic release may be used only in a separate test environment, never as approved data.
