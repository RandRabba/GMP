# What GMP still needs from the System Backend

For the developers of DMS-Backend. Everything below was read from its public commit `8dfa309`. The System Backend is the
same at `fd4c18e`, the commit GMP is tested against now; only the patient app differs. Nothing in that repository was changed for this list. GMP's side of each interface exists and is tested. "First" names the decision that must come before the work
(`Audits_And_Reports/GMP_TASK12_CRITICAL_PATH_PREPARATION_2026-12-30.md`, section 3).

| # | Interface | Today in DMS | Change | First |
|---|---|---|---|---|
| 1 | Date of a height or weight | "Today" is the UTC date. In Bahrain a value entered between 00:00 and 03:00 with today's date is refused with 422 | Ready: `dms_patches/measurement_local_date.patch` | None |
| 2 | Classified glucose readings | `app/services/gmp_events.py` can send them, but nothing calls it | See below | D7: which readings are critical |
| 3 | "Takes no medication" | Without a prescription record, GMP receives "not collected" | See below | D6: is this statement required, and who may make it |
| 4 | Activity level | Not collected | A new field, a screen and a new contract version. Not needed if one factor is used for everyone | D4: targets |
| 5 | Allergies that the patient entered, and dietary restrictions | Held back until a doctor reviews them; a patient can overwrite what a doctor entered | See part 4 | None: decided by the project lead on 2 January 2027 (D3-A, D3-R) |

## 1. Date of a measurement

`git apply <GMP>/Backend/integration/dms_patches/measurement_local_date.patch` in the root of DMS-Backend. It changes two
source files and adds 7 test cases. "Today" becomes the patient's own date, from the time zone that DMS already stores; the UTC
date stays allowed, so nothing that was accepted before is refused. In a copy of the commit, the DMS suite passes 1,150 tests
with the patch and 1,143 without it. The same 3 failures and 212 errors appear both times; they come from the Bahrain food file, which
is not in the public repository, and one other test unrelated to the patch.

**Accepted when** `pytest tests/test_patient_info.py` passes. GMP accepts these dates since Task 14; before, it refused the plan.

## 2. Classified glucose readings

- **Where readings arrive.** The patient app writes them directly to Firestore, so the server never sees them. DMS needs an
  endpoint or a Cloud Function that receives each new reading once.
- **What to send.** Call `send_glucose_event(event, bundle, http=..., base_url=...)` with:

| Field | Value |
|---|---|
| `event_id` | Unique per classification. Sending the same one again is safe |
| `patient_id`, `reading_id` | Firebase uid of the patient, id of the reading |
| `measured_at` | Time of the measurement, with time zone |
| `classification` | `normal`, `abnormal_controlled` or `critical`, from the approved rule. GMP never classifies |
| `classification_source` | Name and version of that rule |

- **Answers.** 202: stored. 401 or 422: a programming or configuration error; do not repeat. `GmpUnavailable`: repeat later
  with the **same** `event_id`, until it is accepted. A lost critical reading means no safety hold.

**Accepted when** a reading saved in the app appears in GMP once, also after a repeated delivery and after GMP was stopped.
`test_g4` in `Backend/tests/test_gmp_cross_backend_scenarios.py` already runs the real sender against GMP's real address.

## 3. "Takes no medication"

GMP's contract needs no change: `medications` with status `provided` and no items means "takes none"; `not_collected` means
"unknown". DMS needs a stored statement with its author and time, used in `medications()` of
`app/services/gmp_patient_data.py` only when no prescription is active. A newer prescription must win over the statement.

**Accepted when** a patient without prescriptions gives `not_collected`, the same patient with the statement gives `provided` and
no items, and adding a prescription lists it. `test_d5` covers the first case on GMP's side.

## 4. Allergies that count at once, and a new plan after a change

The project lead decided on 2 January 2027: an allergy that the patient enters is used at once; GMP then makes a new plan;
dietary restrictions are not supported in this version. These are project decisions, no professional has reviewed them.
Read from `fd4c18e`. Nothing of this is built in DMS or in the app.

**System Backend**

| What | Change |
|---|---|
| Use the allergy at once | `GMP_ACCEPT_UNREVIEWED_PATIENT_ALLERGIES=true` (default: off, `app/core/config.py`). No code change |
| Restrictions that are already stored | `GMP_ACCEPT_UNREVIEWED_PATIENT_RESTRICTIONS=true` too. Otherwise a stored, unreviewed restriction, even "none", reaches GMP as unknown and blocks the plan. Keep the records: GMP still respects them |
| A patient cannot remove a doctor's allergy | `PUT /me/patient-info/allergies` replaces the whole record today, also one that a doctor entered or reviewed, and marks it "patient reported". Needed: if the stored record is `clinician_entered` or `clinician_reviewed`, the patient may only **add**. Answer 409 when an allergy, or a free-text one, would disappear, or when "no allergies" is sent. Check it inside the same transaction that writes. Only a doctor removes one |
| Who entered which allergy | The source belongs to the whole record today. After an addition by the patient, each allergy needs its own source, so that the doctor's part stays protected and the label is right |

An allergy entered as free text, outside the 14 groups, still blocks the plan: GMP cannot check foods against it.

**Patient app**

| What | Change |
|---|---|
| Dietary restrictions | Hide the card and its form in `gmp_patient_info_screen.dart` (`_restrictionsCard`), and the words about restrictions in the introduction |
| Label | For `patient_reported`: "Entered by the patient, not reviewed" in place of "waiting for review" (`pi_status_waiting_review`), in English and Arabic. Remove the note that GMP needs a review (`pi_gmp_needs_review`) for allergies |
| A doctor's allergy | Show it without a way to remove it, and explain the 409 |
| New plan | When `allergy_check` is `changed`: keep the meals hidden and call `POST /gmp/meal-plans/renew` with a new `request_id` and the `plan_id` shown. Repeat with the **same** id after a network failure |
| Its answers | 200 / 201 with `plan`: show it. `refused` with `missing_meals`: say that no meal is available for these meal types. `refused` with an empty list: show the reason as for a normal request. 409 `conflict`: read the active plan again. 409 `on_hold`: the hold text. 503: try again later. Except after the first, the meals stay hidden |
| Texts in `gmp_allergy.dart` | "changed" and "missing" tell the patient to speak to, or wait for, the doctor. They no longer fit |

**Accepted when** a patient enters an allergy in the app and sees a new plan without that allergen, without a doctor; and a
patient's request to remove a doctor's allergy is refused. `test_c1c` in `Backend/tests/test_gmp_cross_backend_scenarios.py` covers
the two backends, with both settings on.
