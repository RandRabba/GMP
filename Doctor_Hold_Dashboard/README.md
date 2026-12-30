# GMP: Doctor Critical Glucose Hold page (`doctor_dashboard/`)

Scope decision D1 = (b), confirmed on 2026-12-29: this is the **only** GMP doctor interface. The linked doctor can:

1. view the patient's active Critical Glucose Hold and the glucose episode;
2. view the hold history;
3. clear the hold, after confirming that the patient was evaluated, with a written decision reference (3–200 characters).

**It shows no assessment, meal plan or meal replacement, and contains no approval of meal plans, meal replacements, nutrition targets, allergies or dietary restrictions.** Tests enforce this, and the GMP Backend offers a doctor no other route.

## Files

| Path | Contents |
|---|---|
| `doctor_dashboard/gmp-hold.html`, `js/pages/gmp-hold.js` | The page (patient list → one patient). |
| `js/ui/gmp-hold-ui.js` | HTML views (pure functions; all backend text is escaped). |
| `js/data/gmp-clinician.js` | GMP Backend calls: `GET /gmp/clinician/patients/{uid}/hold`, `POST /gmp/meal-plans/holds/clear`. |
| `js/data/gmp-hold-patient.js` | One read-only System Backend call, `GET /patients/{id}/patient-info`, for the patient's account id. |
| `tests/gmp-hold.test.js`, `tests/gmp-hold-contract.test.js`, `tests/fixtures/gmp_clinician_contract.json` | Unit and contract tests (synthetic data). |
| `browser_tests/` | The page in a real browser against local test instances of both backends (see Tests). |
| `patches/gmp_hold_dashboard_integration.patch` | Sidebar entry (`layout.js`), English / Arabic texts (`i18n/en.js`, `i18n/ar.js`), test registration (`package.json`). |

**Patch base:** the patch was made against the dashboard of the canonical DMS working tree, which already contains the unpublished Clinical Review work. It does **not** apply to the dashboard at `b1d2ee2` as it is; the hunks are small and can be applied by hand.

## Configuration

One setting is added to `js/config.js` (not included here, because that file holds the project's Firebase settings):

```js
  // GMP Backend (a separate backend). null = not configured: the hold page says so.
  gmpBaseUrl: null,
```

Set it to the GMP Backend address, and add the dashboard's origin to the GMP Backend's `DMS_CORS_ORIGINS`.

## Tests

In the full dashboard: 409 tests, 408 passed, 0 failed, 1 skipped (30 December 2026).

**In a real browser:** 13 tests in `browser_tests/`, passed on 2026-12-30 with Edge 159 on Windows, against the real code of both backends running locally. `Backend/TESTING.md`, section 5, has the command. Not covered: real Firebase sign-in, a real database, a hosted dashboard, and other browsers. The DMS dashboard does not contain the page yet; the tests build a temporary copy.
