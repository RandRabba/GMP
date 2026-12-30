# GMP meal plans on Firestore: queries, required indexes, verification status

**Status (2026-12-30): verified on a LOCAL Firestore emulator and on one real, non-production project
(`gmp-verification-test`, synthetic data, commit `5c7bdf2`: 15 passed, 0 skipped).** **Production Firestore remains untested, and nothing was deployed to `dmsa-d5604`.**

- **Emulator:** v1.22.0, pinned by firebase-tools 15.40.0 (JAR SHA-256 checked), running on Android Studio's
  OpenJDK 21.0.7 on 127.0.0.1, with `demo-` projects and synthetic data only.
- **Tests:** `tests/test_gmp_meal_plans_firestore.py` (opt-in through `FIRESTORE_EMULATOR_HOST`). It re-runs every
  meal-plan backend test with the app's real `FirestoreStore`, plus Firestore-specific scenarios: failures at every
  storage stage, threaded races, restarts, outages, document sizes and 7/14/30/90-day round trips. **70 passed.**
- **Not covered by the emulator:** it does **not** enforce composite indexes, so the indexes below were
  verified on the real test project instead.

Defects found on the emulator and fixed:
- `FirestoreStore` leaked `google.api_core` errors. They are now translated into the `StoreError` family:
  `StoreReadFailed`, `CreateOutcomeUnknown` and `StoreWriteOutcomeUnknown`.
- The read routes answered 500 when the store couldn't be read. They now answer 503.

## Operation timeouts (opt-in, GMP uses 10 s)

- **Default:** `FirestoreStore` without a timeout passes **no** retry or timeout arguments, so every other feature
  keeps the SDK's default behaviour. Unit tests check the exact arguments.
- **Opting in:** `store.with_operation_timeout(seconds)` returns a view on the **same** client.
  GMP's routes use `plan_store.for_gmp(store)`. The value is `DMS_GMP_FIRESTORE_TIMEOUT_SECONDS`, default 10,
  valid range (0, 600]. SQLite stores are used as they are.
- **Reads** (`get`, query `stream`): the SDK retries transient errors, but the retry window and each attempt are
  capped by **one** deadline fixed when the call starts (api-core `TimeToDeadlineTimeout`), so retries cannot extend
  it.
- **Writes** (`create`, `set`, `update`, `delete`): one attempt with that deadline and **no** SDK re-send.
  - A timed-out or failed write is reported as outcome-unknown (`CreateOutcomeUnknown`, `StoreWriteOutcomeUnknown`),
    never as "not applied".
  - No automatic re-send can turn our own applied write into a misleading `AlreadyExists`.
- **Measured** with a 2 s timeout against a black-holed host (real transport): get 2.01 s, query 2.02 s, create
  2.01 s, set 2.01 s, update 2.01 s. Without a timeout, about 170 s per call.
- **Opting in for other features later:** depend on a view such as `get_store().with_operation_timeout(...)` in
  that feature's routes, exactly as `routers/gmp_meal_plans.get_gmp_store` does. Never change the shared default.

## Queries issued by `plan_store.py`

| Collection | Filter | Order | Composite index needed |
|---|---|---|---|
| `gmp_mealplan_states` | `patient_id ==` | `revision` (asc and desc, `limit 1`) | **yes** (`patient_id` ASC, `revision` ASC) and (`patient_id` ASC, `revision` DESC) |
| `gmp_mealplan_days` | `plan_id ==` | `day_index` ASC | **yes** (`plan_id` ASC, `day_index` ASC) |
| `gmp_mealplan_snapshots` | `patient_id ==` | `created_at` DESC, `limit 1` (clinician assessment preview) | **yes** (`patient_id` ASC, `created_at` DESC) |
| every other collection | get / create by document id only | — | no |

Deployable file: `backend/firestore.indexes.gmp.json` (same four entries; `tests/test_gmp_firestore_indexes.py` fails
if a GMP query needs a composite index that is missing there, or if this list and the file differ).

Proposed `firestore.indexes.json` entries for the project the GMP Backend uses (deployed only to the test project):

```json
{"collectionGroup": "gmp_mealplan_states", "queryScope": "COLLECTION",
 "fields": [{"fieldPath": "patient_id", "order": "ASCENDING"}, {"fieldPath": "revision", "order": "ASCENDING"}]},
{"collectionGroup": "gmp_mealplan_states", "queryScope": "COLLECTION",
 "fields": [{"fieldPath": "patient_id", "order": "ASCENDING"}, {"fieldPath": "revision", "order": "DESCENDING"}]},
{"collectionGroup": "gmp_mealplan_days", "queryScope": "COLLECTION",
 "fields": [{"fieldPath": "plan_id", "order": "ASCENDING"}, {"fieldPath": "day_index", "order": "ASCENDING"}]},
{"collectionGroup": "gmp_mealplan_snapshots", "queryScope": "COLLECTION",
 "fields": [{"fieldPath": "patient_id", "order": "ASCENDING"}, {"fieldPath": "created_at", "order": "DESCENDING"}]}
```

The System Backend's `GmpDataRepository.linked_doctors` runs a **collection-group** query on `patients` filtered by
`patientUid`. That needs a collection-group single-field index (a `fieldOverrides` entry for `patients.patientUid`
with `queryScope` `COLLECTION_GROUP`) in that project's `firebase/firestore.indexes.json`. It is not added there
yet: it changes deployed configuration and needs the team's decision.

## Atomicity relied on

- **Commit point:** `store.create` refuses an existing document id. In `FirestoreStore` this is
  `DocumentReference.create`, which is atomic and raises `AlreadyExists`. Creating the next state revision is
  therefore the commit point (compare-and-set).
- **Two answers to a losing writer:** under contention Firestore refuses a losing `create` with `AlreadyExists` or with
  `ABORTED` (on the emulator: "Transaction lock timeout"). `FirestoreStore.create` reports the second as
  `CreateAborted`, and `commit_state` treats both as a `StateConflict`: reload the state and decide again, within the
  same limit of attempts. Every other failure stays outcome-unknown and is not retried.
- **Durable single-use records:** service assertions (`gmp_mealplan_assertions`) and the glucose-event ledger
  (`gmp_mealplan_events`) use the same `create`.
- **Document size:** a 90-day plan is a header plus 90 day documents. Each is far below the 1 MiB document limit.
  On the emulator, every header and day document of 7/14/30/90-day synthetic plans was read back and checked to be
  under 256 KiB (a quarter of the limit). Real-data plans with larger food tables have not been measured.

- **Size of a patient's record** (added 2026-12-30): the record in `gmp_mealplan_states` lists every plan, episode and
  hold of a patient, and the last 2,000 glucose events. One plan takes about 440 bytes, one event about 110. On the
  emulator, Firestore refused the record above 1 MiB, and with it every later write for that patient.
  - The patient's own requests and replacements therefore stop at 700,000 bytes, about 1,600 plans: 503 with
    `status: history_full`, and an error in the log. Glucose events, the one regeneration, holds and clearances continue.
  - **Not built:** moving old plans to an archive, the only way to make room again. It needs a decision about how long
    plan history is kept.
  - Every change stores the whole record as a new revision, and old revisions are never deleted. Include this in the
    storage estimate and in the decision about retention.

## Patient meal replacement and retention (added 2026-12-27)

**Re-verified 2026-12-27** on the same local emulator: the whole backend suite with `FIRESTORE_EMULATOR_HOST` set,
1,849 passed (including the meal-replacement tests running on the real `FirestoreStore`), 15 skipped.

| Collection | Document id | Content | Queries | Index |
|---|---|---|---|---|
| `gmp_mealplan_preferences` (only with `DMS_GMP_FOOD_PREFERENCES=on`) | Firebase uid | owner uid, liked and disliked food references, `updated_at`; deleted when the patient clears it | by id | none |
| `gmp_mealplan_replacement_assessments` | `ra-<32 hex>` (random, unguessable) | owner uid, plan id, day, slot, template id, requested kind, binding SHA-256, `created_at`, `expires_at` (ISO-8601 UTC strings) | by id (confirm); `expires_at <` now, ordered by `expires_at`, limit (purge) | single-field only (automatic) |

- **Lifetime:** 5 minutes (approved). Validity is enforced at confirmation (expiry + identical recomputed binding +
  active plan / no hold / no open episode inside the commit). The record is never a plan.
- **Retention:** `POST /gmp/internal/assessments/purge` (service assertion, purpose `gmp.assessment_purge`, subject
  `gmp-maintenance`) deletes expired records in bounded batches. Schedule it (e.g. every 15 minutes) from the
  scheduler that already calls `/gmp/internal/regenerations/run`. A Firestore TTL policy is NOT used: it needs a
  Timestamp-typed field (the store writes ISO strings) and deletes only "typically within 24 hours".
- **Security rules:** clients have no access to any `gmp_*` collection (no rule matches them: default deny). Only
  the GMP Backend (Admin SDK) reads and writes them.

## Still to verify before production

**Steps 1 to 3 were done on 2026-12-30 on `gmp-verification-test`** (record: `GMP_UPDATED_REQUIREMENT_SCORE_LEDGER.md`,
section 4). They stay here as instructions for another project.

1. Deploy the indexes above to a NON-production project. **Wait until all indexes show Enabled before running the tests**:
   the first run started too early and had 8 failures.
2. Run `tests/test_gmp_firestore_real_project.py` against it (instructions: `Backend/TESTING.md`, section 4a). It runs every
   query, stores and reads plans of 7 and 90 days, checks simultaneous writers, a hold and a restore, and checks that nobody
   can read GMP's collections without the service account. Result: 15 passed, 0 skipped.
3. Read the times it prints, to confirm the 10 s GMP timeout; the emulator and a black-holed host are not a real network.
   Measured: 7 days created in 1.2 s, read in 0.3 s; 90 days created in 3.9 s, read in 0.8 s.

## Behaviour on a real network

- **Day documents are written up to 8 at the same time** (`PARALLEL_DAY_WRITES`), then the header, then the state revision that
  makes the plan visible. With a simulated 0.1 s per operation, creating a 90-day plan took 11.3 s before and 2.4 s now.
  The first failed write ends the attempt; documents it left behind are never read as a plan.
- **The log names the cause of every Firestore failure:** operation, collection and error type, without ids. A missing index
  or permission is logged as an error with the words "repeating will not help".
