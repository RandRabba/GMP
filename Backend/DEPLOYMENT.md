# GMP Backend — Deployment Guide (no deployment has been performed)

**Status:** documentation and a platform-neutral container definition only. No environment, project, credential or
hosting platform has been chosen or configured (project-lead decision). Production generation stays refused until
approved clinical inputs are pinned (see "Activation").

## 1. What runs

- One FastAPI app: `python -m app.gmp.meal_plans.serve --host 0.0.0.0 --port 8000` (from `Backend/`). It checks the
  configuration first (section 2) and **does not start when a required setting is missing or invalid**. It then runs
  `uvicorn app.main:app` with an idle limit of 75 seconds. That limit must be longer than the one of the clients and the
  load balancer: with uvicorn's 5 seconds, a request on a connection that was idle for longer fails with "connection
  reset". Starting `uvicorn` directly skips the check; use that for local work only.
- GMP routes under `/gmp/...`. Legacy DMS routes of this repository (`/auth`, `/alerts`, `/caregivers`, `/chat`,
  `/reminders`, `/glucose`) are unchanged; whether they are deployed is a project-lead decision.
- The ML library `dms_ml.meal_plan` is imported **in-process** (no ML microservice). Install the authoritative ML
  repository as a package or put it on `PYTHONPATH`; runtime dependency: pydantic only.
- Storage: Firestore through `FirestoreStore` (`DMS_FIREBASE_CREDENTIALS` set) or SQLite for local work.

## 2. Configuration (environment variables)

| Variable | Required | Purpose |
|---|---|---|
| `DMS_FIREBASE_PROJECT_ID` | yes (prod) | Firebase project whose ID tokens are accepted (patients, doctors) |
| `DMS_FIREBASE_CREDENTIALS` | yes (prod) | service-account JSON path for Firestore; unset = SQLite. A file that is not a service-account key stops the start |
| `DMS_GMP_PRODUCTION_PROJECT_APPROVED` | approved production only | The start is refused, also with `--development`, when `DMS_FIREBASE_PROJECT_ID` or the `project_id` in the key file is `dmsa-d5604`, the live project of DMS with real patients. Only the exact value `dmsa-d5604` allows it; an empty or any other value does not. **Leave it unset in every test deployment.** Set it only after the project lead has approved production in writing. It changes no other rule |
| `FIRESTORE_EMULATOR_HOST` | tests only | must be unset in production: Google's library would store patient data in an emulator. The start is refused |
| `DMS_SQLITE_PATH` | dev only | SQLite file |
| `DMS_SYSTEM_BACKEND_URL` | yes | System Backend base URL (patient-data bundle, doctor-link checks) |
| `DMS_GMP_SERVICE_SECRET` | yes | shared secret of the service assertions (>= 32 chars, same value as `GMP_SERVICE_SECRET` on the System Backend); unset = GMP service calls answer 503 |
| `DMS_GMP_FIRESTORE_TIMEOUT_SECONDS` | no (10) | bound of every GMP Firestore operation |
| `DMS_GMP_RATE_LIMITS` | no | e.g. `generate=10/60,assess=30/60,confirm=10/60,preview=30/60,allergy=30/60` (defaults); `off` disables. In-memory per instance. Over the `allergy` limit a plan is still answered, with `allergy_check` = `not_checked` |
| `DMS_GMP_FOOD_PREFERENCES` | no (`off`) | `on` lets patients store liked and disliked foods, which order the meals (never the safety rules). Decision D8 = (a): part of this version. **Turn it on only when both are true:** the patient app in use contains the food preferences screen (it is in DMS since `b7ad1d5`; an app built from an older version does not have it), and a food catalogue is released, because without one the list is empty. Try it in a test deployment first, and set it the same way on every instance. While it is off, the app hides the entry. Turning it off again deletes nothing; stored choices are then not used |
| `DMS_GMP_METRICS_TOKEN` | monitoring | bearer token of `/gmp/internal/metrics` (>= 32 chars, different from every other secret); unset = 503 |
| `DMS_GMP_ALERT_LIMITS` | no | limits of the monitor command (section 6), e.g. `unavailable=10` |
| `DMS_GMP_ALERT_URL` | monitoring | https address the monitor command sends every alert to (section 6); unset = alerts are only printed |
| `DMS_GMP_ALERT_TOKEN` | no | bearer token for that address (different from every other secret) |
| `DMS_GMP_CATALOGUE_PATH` + `_SHA256` | activation | pinned, production-registered food catalogue |
| `DMS_GMP_TEMPLATE_REGISTRY_PATH` + `_SHA256` | activation | pinned, registered template registry |
| `DMS_GMP_POLICY_PATH` + `_SHA256` | activation | pinned, registered generation policy |
| `DMS_GMP_CATEGORY_RULES_PATH` + `_SHA256` | optional | pinned, registered cross-category rules (unset = every cross-category replacement refused) |
| `DMS_GMP_TARGET_PROTOCOL_PATH` + `_SHA256` | optional | pinned, released target protocol, made with `ML/scripts/build_target_protocol.py` (unset = targets must be entered for each patient) |
| `DMS_CORS_ORIGINS`, `DMS_CORS_ORIGIN_REGEX` | web app | explicit origins; default regex allows localhost only |
| `DMS_JWT_SECRET`, `DMS_TOKEN_TTL_DAYS`, `DMS_GMP_AUTH_KEY`, `DMS_GMP_DELIVERY_SERVICE_KEY` | legacy | legacy DMS routes / the old GMP task-plan modules of this repo (not the meal-plan system) |

**Request size:** the GMP routes refuse a body of more than 5 MB with 413 (`app/body_limit.py`), before it is in memory. A
proxy in front of the service may set a lower limit.

Secrets come from the platform's secret store; never from files in the repository. Nothing in the repository
contains a secret.

The start command runs this check; it can also be run alone (no network access, no secret values printed; exit 1 on any error):

    python -m app.gmp.meal_plans.preflight            # production rules
    python -m app.gmp.meal_plans.preflight --development

**`_SHA256` values are content hashes, not file hashes.** Use exactly the values printed by
`ML/scripts/build_release.py` (also in `release_manifest.json`), in lowercase; the output of `sha256sum` or
`Get-FileHash` is refused. The release builder, this check and the running service use the same definition
(`dms_ml.meal_plan.contracts.sha256_of`: canonical JSON of the validated content), so line endings and indentation do
not matter and any change of the content does. In both modes the check also fails when a pinned input is not listed in
the ML library's release registry, because the service would not use it.

## 3. Container (platform-neutral)

`Backend/Dockerfile` builds the app with the ML library copied in. From the repository folder:

    docker build -f Backend/Dockerfile -t gmp-backend .

It runs as a non-root user and has a health check on `/gmp/health`. It listens on the port in the variable `PORT`, else on
8000; the health check asks the same port. CI builds and starts it (`.github/workflows/ci.yml`); it is not pushed or deployed anywhere.

**The same source gives the same image.** The base image is fixed by its digest, and `requirements.lock.txt` lists every
package with its SHA-256; pip refuses any other file. `.dockerignore` (repository folder) sends only the app, the
ML library and that list to the build, and the Dockerfile copies only these named paths. A local `.env`, key file or database,
or a secret file that a host puts into the build folder, cannot get into an image. Tests with dummy files check this.

**Renew both regularly**, because a fixed image receives no security updates:

1. Read the current digest: `docker buildx imagetools inspect python:3.12-slim` (the line `Digest`). Put it in the `FROM` line.
2. For newer packages, change `constraints.txt`, then run `python integration/lock_requirements.py` with Python 3.12.
3. Run the tests. `tests/test_gmp_container.py` compares these files and starts the service from exactly the folders of the
   image. It does not need Docker; it does not replace the CI job that builds the image.

## 3a. Render, one free instance (tested for a short time, not running now)

**Hosted test on 31 December 2026:** 15 PASS, 0 FAIL, 1 NOT RUN, with synthetic data; the services were deleted afterwards. Record and
limits: `../Audits_And_Reports/GMP_UPDATED_REQUIREMENT_SCORE_LEDGER.md`, section 8.

**The whole hosted test, with a DMS test service, step by step in Arabic:** `../Audits_And_Reports/GMP_RENDER_TEST_GUIDE.md`.

Read from Render's documentation on 2026-12-30: `render.com/docs/` with `docker-secrets`, `web-services`, `deploys`,
`health-checks`, `free` and `infrastructure-as-code`.

**Create the service by hand: New > Web Service > Public Git Repository**, with the https address of this repository. Render
does not support automatic deploys for a service made this way, and it needs no access to the GitHub account. There is no
`render.yaml` on purpose: a Blueprint is synced on every push that changes it until "Auto Sync" is turned off by hand, so a push
could deploy.

| Setting | Value |
|---|---|
| Language | Docker |
| Branch | `main` |
| Root Directory | empty |
| Dockerfile Path | `Backend/Dockerfile` |
| Docker Build Context Directory | `.` |
| Docker Command | empty (the image's own command, with the production rules) |
| Instance Type | Free |
| Health Check Path | `/gmp/health` |
| Auto-Deploy, if it is shown | Off |
| Secret File | name `gmp-firebase-key.json` |
| `DMS_FIREBASE_CREDENTIALS` | `/etc/secrets/gmp-firebase-key.json` |
| `DMS_FIREBASE_PROJECT_ID`, `DMS_SYSTEM_BACKEND_URL`, `DMS_GMP_SERVICE_SECRET` | section 2; entered at Render only |
| `DMS_CORS_ORIGIN_REGEX` | empty value, or `^$` (matches no address) when the form does not accept an empty one; the web app's address goes into `DMS_CORS_ORIGINS` |
| `PORT` | leave unset: Render sets it (10000) and the service uses it |

- **The first deploy starts when the service is created.** Every later one is started by a person: Manual Deploy on the service page.
- **The region cannot be changed later.** Choose it with data protection in mind. Synthetic data only.
- **Do not add a payment method.** Without one, Render suspends free services for the rest of the month when a free limit is
  reached. If Render asks for a card at any step, stop there.
- **Free limits:** 750 instance hours a month for the workspace; the service sleeps after 15 minutes without requests and needs
  about a minute to wake; its local files are lost at every restart, so only Firestore keeps data. Render says free instances are not
  for production.

**Can the user `gmp` read `/etc/secrets/<file>`?** Render's documentation says that a non-root user can get "Permission denied", and
that the user must be in group 1000. The image puts `gmp` into that group, and CI reads a file with those rights in the container.
**Confirmed on Render in the hosted test of 31 December 2026:** the key was a Render Secret File, GMP started, and it read its
database (reported by the project owner). For a new service, a safe test without a real key:

1. Create the service with only `DMS_FIREBASE_CREDENTIALS` and a secret file with this dummy content:
   `{"type": "service_account", "project_id": "dummy", "client_email": "dummy", "private_key": "dummy"}`
2. The start is refused, as intended: the other settings are missing. Nothing is contacted and no port is opened.
3. Read the report in the log. No error names `DMS_FIREBASE_CREDENTIALS`: the file can be read. An error "is not a
   service-account key file" or "names a file that does not exist": it cannot. Then stop and report it; do not run the service as root.

**Done:** the first real build on Render worked, on a free service and without a card (reported by the project owner).

**Still open:** a lasting https address of a non-production System Backend. Without one the service does not start, and the services of
the hosted test were deleted. After a deploy, run section 6a.

## 4. Firestore

- Indexes: `app/gmp/meal_plans/FIRESTORE.md` (composite indexes for `gmp_mealplan_states`, `gmp_mealplan_days`,
  `gmp_mealplan_snapshots`). They are not in the monorepo `firebase/firestore.indexes.json`; where they live depends
  on which Firebase project hosts GMP (decision PL-07). Deploy them to a **non-production** project first,
  then run the tests of `TESTING.md`, section 4a, against it.
- Security rules: GMP collections are server-only (no client rule matches `gmp_*`). `TESTING.md`, section 4b, checks a rules
  file on the emulator; run it whenever the rules of the project that hosts GMP change.
- Backups: enable point-in-time recovery or scheduled exports for the GMP collections (data-protection decision).

## 5. Scheduled jobs (System Backend scheduler, service assertions)

| Endpoint | Purpose | Suggested schedule |
|---|---|---|
| `POST /gmp/internal/regenerations/run` | retry an owed critical-episode regeneration | every 5 minutes |
| `POST /gmp/internal/assessments/purge` | delete expired replacement assessments (retention) | every 15 minutes |

## 6. Monitoring

- Health: `GET /gmp/health` (liveness + whether approved inputs are configured; no secrets) and `GET /health`.
- Logs: `gmp.requests` (method, route template, status, duration - no ids, bodies or tokens) and `gmp.audit`
  (consequential actions with pseudonymous ids: plan replaced, hold viewed / cleared, purge).
- Counters: `GET /gmp/internal/metrics` with `Authorization: Bearer <DMS_GMP_METRICS_TOKEN>`, in the Prometheus format:
  requests and answer times per route template, plan outcomes, refused target calculations, glucose events, regenerations and
  clean-up runs. No ids or patient data. Each instance has its own counters; a restart starts from zero.
- Alerts: run this next to the service. It prints one JSON line per alert, and exits with 1 when a limited run
  (`--checks N`) reported any:

      python -m app.gmp.meal_plans.monitor --url https://<gmp-host> --interval 60

| Alert | Raised in one interval when |
|---|---|
| `unreachable` | the health or metrics address does not answer correctly |
| `server_errors` | 1 or more 5xx answers other than 503 |
| `unavailable` | 5 or more 503 answers (storage, System Backend or configuration) |
| `rate_limited` | 20 or more 429 answers |
| `regeneration_failures` | 1 or more technical failures of a critical-glucose regeneration |
| `purge_failures` | 1 or more failed clean-up runs |
| `not_delivered` | an alert could not be sent to `DMS_GMP_ALERT_URL` (printed only) |

The limits are engineering values; the project lead confirms them before production.

**Delivery.** With `DMS_GMP_ALERT_URL`, every alert is also sent there: one `POST` per alert with a JSON body such as
`{"id": "...", "at": "...", "alert": "unavailable", "count": 7, "limit": 5, "meaning": "..."}`, never patient data. An alert
that was not accepted (any answer other than 2xx) is kept and sent again at the next checks, so the receiver should ignore an
`id` it already has. The waiting alerts are in the monitor's memory: restarting it loses them, but they were printed.
**Not provided:** the receiving service that tells a person (chat, e-mail, on-call), and a hosted monitoring platform. Both
depend on the hosting decision.

## 6a. Check a hosted environment

`python integration/staging_check.py --synthetic-accounts-only` checks a non-production service from outside: https, real
Firebase sign-in, access to the database and the System Backend, patient isolation, the doctor page, limits, browser access and
monitoring. `TESTING.md`, section 4c, says how to run it and what must pass.

## 7. Activation (clinical gates - not engineering)

Production refuses every plan until ALL of these exist: approved food catalogue, approved template registry,
approved generation policy (each pinned by path + SHA-256 AND registered in the ML library's production registry),
a registered reviewer, and approved patient targets. See `GMP_FINAL_COMPLETION_AUDIT.md`.

## 7a. Logical backup of the GMP data (in addition to platform backups / PITR)

    python -m app.gmp.meal_plans.backup export <new-file.jsonl>   # never overwrites an existing file
    python -m app.gmp.meal_plans.backup verify <file.jsonl>       # integrity, ownership, and every plan is readable
    python -m app.gmp.meal_plans.backup check  <file.jsonl>       # dry run against the configured store
    python -m app.gmp.meal_plans.backup restore <file.jsonl>      # create-only; any conflict = nothing written
    python -m app.gmp.meal_plans.backup rotate <folder> <keep>    # for a scheduler: dated backup, then delete old ones

Every command prints JSON; the exit status is 0 only when everything is in order.

- The export reads the commit points first, so it is consistent while the service runs. It checks the finished file at
  once; `"unreadable"` names plans that were already damaged in the database.
- `verify`, `check` and `restore` refuse a file that is damaged, incomplete, contains a document twice, or mixes the
  documents of different patients or plans. A refused restore writes nothing.
- `rotate` writes `gmp-backup-<UTC time>.jsonl`, checks it, and only then deletes its own older files beyond the newest
  `<keep>`. When it fails, or when the new backup shows damaged plans, nothing is deleted. Run it from a scheduler (one at a
  time) and raise an alarm when the exit status is not 0. How often, how many to keep and where are decisions of the
  project lead; there is no default.
- **Stop the service during a restore.** One that stops halfway (crash, timeout) is completed by running it again. Until
  then plans can be missing, but a patient is never shown without a critical-glucose hold that the backup contains.
- **The file contains patient data.** Store it encrypted, with access for the operators only, and delete it when its
  retention period is over. The command does not encrypt it.
- Practise restores into an EMPTY non-production store only.

## 8. Rollback

Deploy by immutable image tag; roll back by redeploying the previous tag. Plan data are append-only (state
revisions, plan versions): a rollback never rewrites stored plans. Pinned inputs are versioned by SHA-256; reverting a
pin reverts the inputs for NEW plans only.
