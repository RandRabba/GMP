# Running the GMP test suites in a clean environment

Everything here is synthetic: no real patient data, no real Firebase project, no deployed service.

**Tested with:** Windows 11, Python 3.13.8, the versions in `constraints.txt`, Firestore emulator 1.22.0 on OpenJDK 21.
The Backend and engine suites also pass on Python 3.12.16, the version line of the `Dockerfile`. Linux is covered only by CI
(section 6).

## 1. Set up once

PowerShell, from the `Backend` folder:

```powershell
py -3.13 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt -c constraints.txt
.venv\Scripts\python -m pip install openpyxl et_xmlfile -c constraints.txt
$env:PYTHONPATH = "..\ML"
```

On Linux or macOS use `.venv/bin/python` and `export PYTHONPATH=../ML`.

- **`tzdata` is required.** Windows has no time zone data of its own. Without the package every plan request is refused
  with "unknown time zone", and hundreds of tests fail.
- `.venv` is ignored by Git.

## 2. Backend, without an emulator

```powershell
.venv\Scripts\python -m pytest tests
```

The emulator and integration tests are skipped here. Sections 4 and 5 run them.

## 3. Engine

```powershell
cd ..\ML
..\Backend\.venv\Scripts\python -m pytest tests
cd ..\Backend
```

## 4. Firestore emulator

Start the emulator in a second window. It needs Java 21:

```powershell
java -jar "$HOME\.cache\firebase\emulators\cloud-firestore-emulator-v1.22.0.jar" --host 127.0.0.1 --port 8085
```

`firebase setup:emulators:firestore` downloads that file. Then, in the first window:

```powershell
$env:FIRESTORE_EMULATOR_HOST = "127.0.0.1:8085"
.venv\Scripts\python -m pytest tests/test_gmp_meal_plans_firestore.py tests/test_gmp_firestore_timeouts.py tests/test_gmp_production_engineering_firestore.py
Remove-Item Env:FIRESTORE_EMULATOR_HOST
```

- **One emulator per test run.** Every test empties the emulator first, so two runs on one emulator disturb each other,
  even with different project names.
- The tests refuse any host other than this computer and any project that does not start with `demo-`.
- **Run nothing heavy at the same time.** GMP gives a Firestore write 10 seconds and does not repeat it, so on an overloaded
  computer a test can fail with 503.

## 4a. A real, non-production Firestore project

The emulator checks neither indexes nor access rules. These tests do, on a real project with synthetic data:

1. Create a Firebase project that will **never** hold patient data, with a Firestore database in native mode.
   Do not add collections or sign-in accounts yet.
2. Create a service account and keep its file outside every repository.
3. **Before the first deployment**, check that this is the right project and that it is empty. The check only reads; the id is
   given twice, as your statement that the project exists only for GMP's tests:

```powershell
$env:DMS_FIREBASE_CREDENTIALS = "<path of the service-account file>"
.venv\Scripts\python integration/check_test_project.py --project <project id> --confirm-dedicated <project id>
```

   Continue only after `CONFIRMED` (exit status 0). `REFUSED` (1) means the wrong project or a project in use, `NOT CONFIRMED`
   (2) that something could not be read. After an interrupted test run, GMP's own test data also give `REFUSED`.
4. Deploy the indexes and the access rules (no client may read anything). Run this in the
   `Backend` folder. The configuration refuses the production project of DMS, where these rules would lock its apps out:
   `firebase deploy --config firebase.gmp-test.json --only firestore --project <project id>`

   **Wait until all indexes show Enabled before running the tests** (Firebase console, Firestore, Indexes; 4 indexes).
   "Deploy complete!" does not mean that they are ready: tests that start too early fail with "a required index is missing or
   still being built". That happened on 30 December 2026: 8 failed at first, and 15 passed later without a code change.
5. Make sure that `FIRESTORE_EMULATOR_HOST` is not set, then run:

```powershell
$env:DMS_FIREBASE_CREDENTIALS = "<path of the service-account file>"
$env:GMP_FIRESTORE_REAL_PROJECT = "<project id>"
.venv\Scripts\python -m pytest -rs -s tests/test_gmp_firestore_real_project.py
Remove-Item Env:GMP_FIRESTORE_REAL_PROJECT, Env:DMS_FIREBASE_CREDENTIALS
```

- Expected: 15 passed, 0 skipped. The output says `REAL project <id>`.
- The tests refuse to start in the production project, when the id and the file do not match, when the project has a
  collection that is not GMP's, or when GMP's collections contain anything they did not write. They delete their own
  documents at the end.
- With a local emulator and a `demo-` project id, the same command is only a rehearsal: 14 passed, 1 skipped.
- The full procedure, with rules, evidence and cleanup, is in section 5 of
  `../Audits_And_Reports/GMP_TASK12_CRITICAL_PATH_PREPARATION_2026-12-30.md`.

## 4b. Access rules on the emulator

Checks that no client, not even a signed-in patient asking for their own data, reaches a GMP collection directly. Start an
emulator with the rules file to be checked, for example today's rules of DMS:

```powershell
java -jar <cloud-firestore-emulator>.jar --host 127.0.0.1 --port 8191 --rules <path of the rules file>
$env:GMP_FIRESTORE_RULES_EMULATOR = "127.0.0.1:8191"
.venv\Scripts\python -m pytest tests/test_gmp_firestore_rules.py
Remove-Item Env:GMP_FIRESTORE_RULES_EMULATOR
```

Expected: 21 passed, 0 skipped. It checks a rules file, not which rules are deployed in a real project.

## 4c. A hosted, non-production service

Prepare: GMP and the System Backend run at https addresses with one non-production Firebase project, and three **synthetic**
accounts exist there: two patients and one doctor who is linked to the first patient only. Then:

```powershell
$env:GMP_STAGING_URL = "https://<address>"
$env:GMP_STAGING_FIREBASE_PROJECT = "<project id>"
# also set: GMP_STAGING_FIREBASE_API_KEY, GMP_STAGING_METRICS_TOKEN, and _EMAIL and _PASSWORD for
# GMP_STAGING_PATIENT, GMP_STAGING_OTHER_PATIENT and GMP_STAGING_DOCTOR
.venv\Scripts\python integration\staging_check.py --synthetic-accounts-only --idle-seconds 70 --report <new file>.json
```

| Result | Meaning |
|---|---|
| Exit status 0, 16 PASS | Accepted, with released inputs |
| Exit status 3, 15 PASS, only `isolation` NOT RUN | The most that is possible while nothing is released: there is no plan to test with |
| Any FAIL, or another NOT RUN | Not accepted |

What each result means for the score of R33: `../Audits_And_Reports/GMP_UPDATED_REQUIREMENT_SCORE_LEDGER.md`, section 7.

- The report contains no address of an account, password, token or id, and an existing report is never overwritten.
- **For Render, follow `../Audits_And_Reports/GMP_RENDER_TEST_GUIDE.md`.** `integration/render_test_accounts.py` makes the three accounts and
  deletes them, and `firebase.render-test.json` deploys GMP's indexes and rules and the index `patients.patientUid` that DMS needs.
  Both refuse the production project and `gmp-verification-test`.
- The script refuses the production project and any address without https. On `http://127.0.0.1` it is only a rehearsal, and the
  report says so. `tests/test_gmp_staging_check.py` and the cross-backend test `test_g3` rehearse it.
- It does not test a phone, alerts that reach a person, or a restore. Those stay manual.

## 5. Integration with the DMS System Backend

Needs a **copy** of the System Backend's `backend` folder with its own `.venv`. The runner starts and stops it on this
computer with a random test secret:

```powershell
.venv\Scripts\python integration\run_dms_integration.py --dms-dir <copy>\backend --ml-dir ..\ML --out <folder outside the repositories>
```

It runs two files: `test_gmp_dms_integration.py` (production configuration, every plan refused) and
`test_gmp_cross_backend_scenarios.py` (confirmed meals, snacks, allergies, patient information, doctor boundaries,
a new plan after a changed allergy, failures, targets calculated from the patient's data, plans of 14 to 90 days, a dietary restriction, and two operating drills: an alert when the System Backend stops, and a restore after a total loss; plans come from a synthetic release that exists only in the test process). Together they take a few minutes.

- **Plans in the Firestore emulator instead of SQLite:** set `FIRESTORE_EMULATOR_HOST` as in section 4.
- **The doctor hold page in a real browser:** add `--dashboard <DMS-Backend>\doctor_dashboard`. Needs Node 22 or newer
  and Edge or Chrome (`BROWSER_PATH` for another location); nothing is installed. The dashboard folder is only read: the
  page runs in a temporary copy with GMP's files and patch on top. Screenshots go to `<out>\browser`. Firebase sign-in is
  answered inside the browser with test tokens.
- **The patient app's own clients and screens as well:** add `--patient-app <DMS-Backend>\patient_interface` (needs Flutter
  on `PATH`). The app folder is only read; the tests run in a temporary copy. This includes every end-to-end test and
  `integration/gmp_live_screens_test.dart`. No phone is started.
- **"Too many requests" (part of the same option):** `integration/gmp_rate_limit_live_test.dart` uses a second GMP server with the
  default request limits; all other test servers run without limits. It waits for the real 60-second window twice, so it
  adds about 2 minutes. On a very slow computer it repeats an attempt, three times at most, and then fails. It is never skipped.
- **Food preferences and Arabic names (part of the same option):** `integration/gmp_food_preferences_live_test.dart` uses a third
  GMP server with `DMS_GMP_FOOD_PREFERENCES=on`; it is off on all others. Its release has synthetic settings and carries the
  project's own Arabic names (`gmp_test_server.py --project-names`).
- **App files that DMS does not contain yet** are listed in `../Patient_App/not_in_dms_yet.json`. The list is empty now, so
  every GMP app file must be identical in DMS. The run reports listed files as
  `NOT IN DMS yet` and tests them in the temporary copy. Any other difference between GMP and DMS still fails.
- **The whole app on an Android phone or virtual device:** for a phone, switch on USB debugging, connect it as the only device and
  keep its screen unlocked. For a virtual device, start one (Android Studio, Device Manager), then use
  `--skip-scenarios --patient-app <DMS-Backend>\patient_interface --device emulator-5554` (the name `adb devices` shows).
  This runs `integration/gmp_device_test.dart` instead of the tests above: sign-in, menu, plan, replacement, patient
  information, Arabic, a failure, a hold and the allergy notice, in the installed app. It needs the Android SDK and about 4 GB of free memory and
  takes 4 to 6 minutes. The sign-in is a test sign-in, Firebase has made-up settings and no network, and a virtual device is
  not a physical phone. The app is removed afterwards. At each line `SCREENSHOT <name>` the test waits 5 seconds, so that
  `adb exec-out screencap -p` can take a picture; the tools do not take it themselves. Do not start it shortly before midnight.
- **The app on your own phone, used by hand:** `--patient-app <DMS-Backend>\patient_interface --device <name from adb devices> --manual`.
  This runs no test. It starts the two test servers, installs the whole app and opens it, and prints the sign-in names and the
  test password. The app always shows `TEST - synthetic data, not medical advice`. **Only here** the release treats all 53
  offered candidate foods as approved, so that 14 local meals appear (never fava beans: they are withdrawn). That is SYNTHETIC: nobody approved a food, and no file changes.
  To stop, press Enter or Ctrl+C; do not close the window instead. The servers then stop, and the app and its `adb reverse` rules
  are removed. It stops before installing if an app with the same package name is already on the phone. After a pulled cable
  the servers stop too, but you remove the app by hand. New data is lost at the end; the servers keep nothing. An allergy that you
  enter waits for a doctor's review, which this mode does not offer, so that patient gets no new plan until you start again.
- **Only these two, without the scenarios:** add `--skip-scenarios`.
- **Time of day:** the tests plan for the time zone Asia/Bahrain, so the app's tests run with Bahrain's clock
  (`TZ=AST-3`) at any hour. Do not write the zone's name there: Windows reads `Asia/Bahrain` as UTC.
- **One scenario only:** set `$env:PYTEST_ADDOPTS = "-k test_c3"`, and remove it afterwards.
- What is replaced by a test double is listed at the top of the scenario file.

## 6. GitHub Actions

`.github/workflows/ci.yml` runs on every pull request, on pushes to `main`, and by hand. Its jobs use the commands above on
Linux:

| Job | What it runs |
|---|---|
| Repository checks | `git diff --check` on the change |
| Backend, Engine | sections 2 and 3, on Python 3.12 and 3.13 |
| Firestore emulator | section 4, with its own emulator (fixed version and SHA-256); then section 4b, on a second one |
| Cross-backend (SQLite) | section 5 |
| Container image | builds `Dockerfile` with dummy secret files in the build folder and checks that none is in the image; starts it without any configuration, checks `/gmp/health`, that every plan stays refused, the port from `PORT`, and that the non-root user can read a file of group 1000 |
| Patient app screens | section 5 with `--skip-scenarios --patient-app`, including the default request limits and the food preferences, and the Dart analyzer. GMP files that DMS does not contain yet are tested and reported as such. A skipped test fails the job |

- **The cross-backend and patient app jobs use the public DMS-Backend repository at a fixed commit** (`DMS_COMMIT`), which is only read. After a DMS
  change that GMP should be tested against, update that value. If the repository becomes private, these jobs fail.
- `integration/dms_constraints.txt` holds the versions for the DMS side, because its own requirements are not exact.
- **Access rules (section 4b):** the Firestore emulator job starts a second emulator from the same file on `127.0.0.1:8191`, with
  the rules file `firestore.gmp-test.rules`, and sets `GMP_FIRESTORE_RULES_EMULATOR=127.0.0.1:8191`. It then runs
  `tests/test_gmp_firestore_rules.py` and fails if a test is skipped. This emulator runs only inside the job, uses a `demo-`
  project and no credentials, and never contacts a real Firebase project. It does not check the rules deployed anywhere.
- **Local only:** the access rules of another project (section 4b with its rules file), the doctor page in a browser, the app on an Android device, and the integration run with plans in the emulator.

## 7. Dart errors in VS Code

`integration/gmp_live_screens_test.dart`, `gmp_rate_limit_live_test.dart`, `gmp_food_preferences_live_test.dart`, `gmp_device_test.dart`, `gmp_manual_app.dart` and `gmp_test_session.dart` belong to the DMS app `patient_interface`; they are tested
in a temporary copy of that app. This folder is not a Flutter package, so VS Code reports every import as missing until you run, once per computer:

```powershell
python ..\Patient_App\check_integration.py --editor
```

It writes `integration/.dart_tool/package_config.json`, which Git ignores. The DMS folder is only read, and its packages must
have been fetched already. If errors stay, run **Dart: Restart Analysis Server** from the Command Palette. Run it again when
the app's packages change. The same check without VS Code: `python ..\Patient_App\check_integration.py --analyze`.

## Expected result

See `Audits_And_Reports/GMP_TEST_BASELINE_REPRODUCIBILITY_2026-12-29.md`. No test should fail.

## Changing a version

Change `requirements.txt` or `constraints.txt`, run `integration/lock_requirements.py` with Python 3.12 (it writes
`requirements.lock.txt` for the container), create a new `.venv`, and run sections 2 to 5 again. CI installs the same files.
