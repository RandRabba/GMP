# GMP Test Baseline and Reproducibility

**Date:** 29 December 2026
**Classification: PASS**, for the environment tested here (Windows 11, Python 3.13.8, local Firestore emulator).

## 1. Summary

- **Every suite now runs without a failure** in a fresh environment built from the repository's own files.
- **The two known failures had different causes.** One was a broken test. The other had found a small real defect in the Backend.
- **A third problem was hidden.** The declared dependencies did not include time zone data. A clean Windows installation therefore failed 138 Backend tests, and 186 engine tests with a further 27 errors.
- No assertion was deleted, skipped or loosened. No clinical rule, threshold, meal policy or open decision was changed.
- This is technical evidence with synthetic data only. It is not clinical validation or a statement of production readiness.

## 2. Starting state

| Item | Value |
|---|---|
| Branch and HEAD | `main`, `bc35533b76ec4aa323e3814d39425c32f7e15c18`, equal to `origin/main` |
| Working tree | 25 modified and 7 untracked files, all from earlier work, all kept |
| Staged | Nothing |
| DMS-Backend | Commit `8dfa309`, with 7 generated Flutter files already shown as modified |

All tests ran on copies outside the repository.

## 3. Results

| Suite | Before: clean install as declared | Before: with time zone data added | After the fixes |
|---|---|---|---|
| Backend, no emulator | 1,858 passed, **138 failed**, 148 skipped | 1,995 passed, **1 failed**, 148 skipped | **2,003 passed, 0 failed, 148 skipped** |
| Engine | 179 passed, **186 failed, 27 errors**, 7 skipped | 392 passed, 0 failed, 7 skipped | **392 passed, 0 failed, 7 skipped** |
| Firestore emulator | Not run | 145 passed, **1 failed**, 0 skipped | **147 passed, 0 failed, 0 skipped** |
| Integration with the System Backend over HTTP | Not run again | 15 passed (earlier the same day) | **15 passed**, in each of 2 runs |

- Each row is a separate suite. The counts overlap, because the emulator suite repeats many Backend tests on Firestore, so they must not be added together.
- Backend grew by 7 tests and the emulator suite by 1. All are new tests from this task.
- An earlier report shows 148 emulator tests instead of 146. That run also included the 2 tests of `test_gmp_firestore_indexes.py`, which need no emulator. Here they are counted under Backend.
- The dashboard and Flutter suites were not run, because none of their files changed.

### Skipped tests after the fixes

| Skipped | Reason | Run elsewhere? |
|---|---|---|
| 133 Backend | Need the Firestore emulator | Yes, in the emulator suite |
| 15 Backend | Need the System Backend | Yes, in the integration suite |
| 2 engine | Need a path to the System Backend folder | No |
| 2 engine | Need the original USDA archive | No |
| 2 engine | Need the Bahrain Food Composition Table, which may not be distributed | No |
| 1 engine | Needs the separate DMS recommendation module | No |

## 4. Causes

### 4.1 Missing time zone data: environment defect

GMP uses Python's `zoneinfo`, for example for `Asia/Bahrain`. Windows has no time zone data for it, and `tzdata` was not in `requirements.txt` or `pyproject.toml`. Earlier runs passed only because the package had been added by hand.

This affects more than tests. On such a machine every plan request is refused with "unknown time zone".

**Fix:** `tzdata==2026.6` is declared in both files.

### 4.2 `test_the_route_only_reads`: test defect

- **What it checks:** the plan-eligibility address accepts only GET.
- **Cause:** the test read FastAPI's `app.routes` list. FastAPI 0.130 lists every route there. Versions 0.140 and later, including the installed 0.170.2, keep included routers nested, so the test found nothing.
- **The product was correct:** the route is still GET only, and other methods answer 405.
- **Fix:** a helper, `mounted_routes`, uses FastAPI's own route iterator when it exists. The assertions are unchanged. The test file passes on FastAPI 0.130.0 and 0.170.2.

### 4.3 `test_threads_racing_for_the_same_revision_exactly_one_wins`: Backend defect

- **What it checks:** when eight writers save the same revision, one wins and every other one is told there was a conflict.
- **What happened:** exactly one writer won, but some losers were told that the storage outcome was unknown.
- **Cause:** Firestore refuses a losing writer in two ways: `AlreadyExists`, or `ABORTED` ("Transaction lock timeout" on the emulator). `ABORTED` is the standard answer for "reload and try again". The Backend recognised only the first and treated the second as a storage outage.
- **Not caused by an upgrade:** older versions (google-cloud-firestore 2.34.0, google-api-core 2.43.0) behave the same way. Whether `ABORTED` appears depends on timing, which probably explains why earlier campaigns passed.

**Effect in the product.** It failed safely: no data was lost or duplicated. But the Backend skipped its own reload-and-retry step:

- a critical reading, a plan request or a doctor's clearance could be answered with 503 although a retry would have worked;
- a conflict while saving a regenerated plan discarded that plan and used up one of the five technical failures allowed.

The first effect was seen in a real race on the emulator: with 8 simultaneous critical readings per patient, 4 of 200 deliveries got this wrong answer. The other effects were shown with injected conflicts.

**Evidence that an aborted write is not stored.** In 76 rounds of 8 direct writers on new documents, exactly one writer won each time, and the stored document was always the winner's.

**Fix.** `FirestoreStore.create` now reports `ABORTED` separately, as `CreateAborted`. `commit_state` treats it as a conflict, so the existing loop reloads the state and decides again, at most three times as before. Outages, timeouts and lost responses are still "unknown" and are still not retried.

**After the fix:** the unchanged test passed in 24 of 24 repeated runs. Before the fix it failed in all 7 repeated runs that completed.

## 5. New tests

| Test | What it proves |
|---|---|
| `test_an_aborted_create_is_a_conflict_and_every_other_failure_stays_outcome_unknown` | Only `ABORTED` is treated as a conflict |
| `test_an_aborted_commit_is_a_state_conflict_and_an_unknown_outcome_is_not` | The commit step keeps the two apart |
| `test_a_critical_reading_whose_commit_is_aborted_is_recorded_exactly_once` | The reading is recorded once, not lost or doubled |
| `test_endless_contention_still_ends_with_a_retryable_answer` | Three attempts, then 503, with nothing changed |
| `test_an_unknown_outcome_is_not_retried_inside_the_request` | Outage behaviour is unchanged |
| `test_contention_does_not_use_up_the_technical_failures_of_the_regeneration` | The regeneration succeeds and no technical failure is counted |
| `test_the_linked_doctor_clears_the_hold_despite_an_aborted_commit` | The linked doctor succeeds. An unlinked doctor still gets 403 before anything is written |

With the old application code, 6 of the 7 fail. The other one checks behaviour that was already correct.

## 6. Files changed

| File | Reason |
|---|---|
| `Backend/app/store.py` | New `CreateAborted`; `create` reports it |
| `Backend/app/gmp/meal_plans/plan_store.py` | `commit_state` treats it as a conflict |
| `Backend/requirements.txt`, `ML/pyproject.toml` | Declare `tzdata==2026.6` |
| `Backend/constraints.txt` (new) | Exact version of every package tested |
| `Backend/TESTING.md` (new) | Commands for a clean environment |
| `Backend/tests/conftest.py`, `Backend/tests/test_gmp_m21_plan_requests.py` | The route helper and its use |
| `Backend/tests/test_gmp_commit_contention.py` (new), `Backend/tests/test_gmp_firestore_timeouts.py` | The new tests |
| `Backend/app/gmp/meal_plans/FIRESTORE.md`, `README.md`, `Backend/README.md`, `ML/README.md` | Documentation |

The earlier B2, strict JSON, lifecycle, late-reading and D1 changes are kept, and their tests pass.

## 7. Commands

Setup and Backend, in PowerShell from `Backend`:

```powershell
py -3.13 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt -c constraints.txt
$env:PYTHONPATH = "..\ML"
.venv\Scripts\python -m pytest tests
```

Engine, from `ML`:

```powershell
..\Backend\.venv\Scripts\python -m pytest tests
```

Emulator, in a second window, then the tests from `Backend`:

```powershell
java -jar "$HOME\.cache\firebase\emulators\cloud-firestore-emulator-v1.22.0.jar" --host 127.0.0.1 --port 8085
```

```powershell
$env:FIRESTORE_EMULATOR_HOST = "127.0.0.1:8085"
.venv\Scripts\python -m pytest tests/test_gmp_meal_plans_firestore.py tests/test_gmp_firestore_timeouts.py tests/test_gmp_production_engineering_firestore.py
```

Integration:

```powershell
.venv\Scripts\python integration\run_dms_integration.py --dms-dir <copy>\backend --ml-dir ..\ML --out <folder outside the repositories>
```

**How they were run here:** the same suites were split into parts and run in parallel, with one emulator per part and Python's file caching switched off. Together the parts covered all 39 Backend test files. The PowerShell setup was also followed literally in a separate copy, with 4 test files (211 tests passed).

## 8. Versions

- **System:** Windows 11 Pro, Python 3.13.8.
- **Emulator:** Firestore emulator 1.22.0 on OpenJDK 21.0.5. File SHA-256: `9b6498b7f62714d67f48f59b3818883cd682dbcd46b9f59511de81c97bb5166c`.
- **Python packages:** the fresh environment matched this list exactly, and `pip check` found no conflict.

```text
annotated-doc==0.0.7
annotated-types==0.9.0
anyio==4.16.0
CacheControl==0.15.0
certifi==2026.11.20
cffi==2.1.1
charset-normalizer==3.5.3
click==8.5.1
colorama==0.4.6
cryptography==51.0.1
fastapi==0.170.2
firebase_admin==7.8.0
google-api-core==2.46.2
google-auth==2.63.7
google-cloud-core==2.9.2
google-cloud-firestore==2.34.3
google-cloud-storage==3.18.2
google-crc32c==1.9.1
google-resumable-media==2.11.1
googleapis-common-protos==1.76.0
grpcio-status==1.86.1
grpcio==1.86.1
h11==0.16.0
h2==4.4.1
hpack==4.2.0
httpcore==1.0.9
httpx==0.28.1
hyperframe==6.2.1
idna==3.22
iniconfig==2.3.1
msgpack==1.2.4
opentelemetry-api==1.46.2
packaging==26.4
pluggy==1.7.0
proto-plus==1.29.0
protobuf==7.37.1
pyasn1==0.6.5
pyasn1_modules==0.4.2
pycparser==3.12
pydantic==2.14.4
pydantic_core==2.50.5
Pygments==2.21.1
PyJWT==2.15.1
pytest==9.2.0
requests==2.34.2
starlette==1.11.2
typing-inspection==0.4.5
typing_extensions==4.16.0
tzdata==2026.6
urllib3==2.8.1
uvicorn==0.58.0
```

## 9. Limits

- **Not tested:** Python 3.12, which the `Dockerfile` uses, and Linux.
- **Not tested:** a real Firestore project. The conflict behaviour was observed on the emulator only.
- **The container build is still not fully pinned.** The `Dockerfile` does not use `constraints.txt`, and was left unchanged because it is production configuration.
- **Heavy contention still ends in 503.** With 8 simultaneous events for one patient, about half were told to resend after three attempts. This is the existing, safe behaviour and the limit was not changed.
- **One unexplained slowdown.** Two parts of the first baseline run took about 400 seconds instead of about 50. It did not happen again, with or without `tzdata`.
- FastAPI's test client prints one deprecation warning about `httpx`. It does not affect results.

## 10. Confirmations

- **DMS-Backend was not touched.** All 735 recorded file hashes match, the commit is the same, and the same 7 files show as modified. The integration tests used a copy.
- **Nothing was staged, committed, pushed or deployed.** HEAD is unchanged.
- **The engineering completion percentage was not changed.** The requirement matrix was not recalculated.
