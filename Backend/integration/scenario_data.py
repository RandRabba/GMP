"""SYNTHETIC data shared by the DMS test instance (dms_test_server.py) and tests/test_gmp_cross_backend_scenarios.py.
Test data only: no real patient, no real meal photo, no nutrition value used for care. Standard library only (each side
runs in its own virtual environment).

Photos are solid-colour pictures. The fake recognition service in the test instance looks at the colour and answers with
the foods listed here, so the real DMS upload, matching, confirmation and storage code runs without any network.
"""

#: pools of identical patients; a test takes a fresh one each time, so tests do not depend on each other.
#: Every patient is registered and starts with NO patient information, NO meals and NO nutrition targets.
POOLS = {
    "x-std": 62,        # linked to doc1; consultation (Type 2, no conditions); one ENDED prescription (= no medication)
    "x-norx": 3,        # the same, without any prescription record (medication information not collected)
    "x-nolink": 2,      # no doctor at all
}
FIRST_SEQ = 101         # doc1's patient numbers start here (the older scenarios all use number 1)
EXTRA_USERS = {"doc2": "doctor", "care1": "caregiver"}      # doc2 is a doctor who follows nobody


def pool_uids():
    return [f"{kind}-{i:02d}" for kind, n in POOLS.items() for i in range(1, n + 1)]


def seq_of(uid):
    return FIRST_SEQ + pool_uids().index(uid)


#: patients with complete, reviewed information, seeded directly (breakfast, lunch and dinner targets; doc1's patients).
#: The browser and Dart tests use them; "e2e..." are the names Patient_App/test/gmp_e2e_test.dart expects.
UI_PATIENTS = ("ui-hold", "ui-nohold", "ui-past", "ui-down", "ui-plan", "ui-snack", "ui-session",
               "e2eEmpty", "e2eA", "e2eB", "ui-likes", "ui-other", "ui-fish", "ui-all",
               "ui-allergy")
UI_FIRST_SEQ = 201


def ui_seq_of(uid):
    return UI_FIRST_SEQ + UI_PATIENTS.index(uid)


#: only with dms_test_server.py --manual-patients (the phone used by hand): uid -> (allergies, what it is for)
MANUAL_PATIENTS = {"phone-plain": ((), "no allergies"),
                   "phone-milk": (("milk",), "a milk allergy: GMP refuses a plan, because too few foods are known to be free of milk"),
                   "phone-entry": ((), "no allergies yet: make a plan, then enter an allergy yourself")}
MANUAL_FIRST_SEQ = 301
TEST_PASSWORD = "synthetic-password"          # gmp_test_session.dart checks it; it protects nothing


def token_uid(token):
    """The uid of a test token, or None when it is refused: ``it-<uid>`` or ``tok-<uid>``, optionally followed by
    ``.<claims>.<signature>`` (the browser dashboard reads the claims); ``it-expired-...`` is an expired one."""
    head = token.split(".", 1)[0]
    for prefix in ("it-", "tok-"):
        if head.startswith(prefix) and not head.startswith("it-expired-"):
            return head[len(prefix):] or None
    return None


_MAIN = {"energy_kcal": {"minimum": 300, "maximum": 750, "unit": "kcal"},
        "carbohydrate_g": {"minimum": 25, "maximum": 90, "unit": "g"}}
TARGETS = {   # SYNTHETIC test numbers - not clinical values
    "daily": {"energy_kcal": {"minimum": 1000, "maximum": 2300, "unit": "kcal"},
              "carbohydrate_g": {"minimum": 90, "maximum": 300, "unit": "g"}},
    "per_slot": {"breakfast": {"energy_kcal": {"minimum": 250, "maximum": 500, "unit": "kcal"},
                               "carbohydrate_g": {"minimum": 20, "maximum": 70, "unit": "g"}},
                 "lunch": _MAIN, "dinner": _MAIN,
                 "snack_1": {"energy_kcal": {"minimum": 50, "maximum": 300, "unit": "kcal"},
                             "carbohydrate_g": {"minimum": 5, "maximum": 45, "unit": "g"}}},
    "notes": "SYNTHETIC integration-test targets"}

#: fake USDA answers: id -> (description, kcal, carbohydrate, protein, fat, fibre per 100 g). The ids are those of the
#: candidate catalogue, except 9000001, which is known to the System Backend but is NOT in any GMP catalogue.
FOODS = {
    748967: ("Eggs whole", 148.0, 0.96, 12.4, 9.96, 0.0),
    1105314: ("Bananas raw", 97.0, 23.0, 0.74, 0.29, 1.7),
    1750341: ("Apples gala raw", 54.9, 14.8, 0.13, 0.15, 2.1),
    2758994: ("Bread whole wheat", 261.0, 44.5, 12.3, 3.6, 6.0),
    2346394: ("Walnuts raw", 679.0, 10.9, 14.6, 69.7, 5.2),
    2684440: ("Salmon raw", 136.0, 0.0, 22.3, 4.9, 0.0),
    2512380: ("Rice brown raw", 368.0, 76.7, 7.3, 3.3, 3.4),
    9000001: ("Dragonfruit raw", 57.0, 15.2, 0.4, 0.1, 3.1),
}

#: photo -> (colour, [(name, identity, preparation, grams)])
PHOTOS = {
    "eggs_banana": ((200, 40, 40), [("Eggs", "eggs whole", (), 100.0), ("Banana", "bananas raw", ("raw",), 150.0)]),
    "eggs_apple": ((40, 200, 40), [("Eggs", "eggs whole", (), 120.0),
                                   ("Apple", "apples gala raw", ("raw",), 200.0)]),
    "eggs_bread": ((40, 40, 200), [("Eggs", "eggs whole", (), 100.0), ("Bread", "bread whole wheat", (), 60.0)]),
    "eggs_big_banana": ((200, 200, 40), [("Eggs", "eggs whole", (), 100.0),
                                         ("Banana", "bananas raw", ("raw",), 350.0)]),
    "salmon_rice": ((120, 0, 60), [("Salmon", "salmon raw", ("raw",), 150.0),
                                   ("Rice", "rice brown raw", ("raw",), 70.0)]),
    "eggs_rice": ((0, 90, 120), [("Eggs", "eggs whole", (), 130.0), ("Rice", "rice brown raw", ("raw",), 65.0)]),
    "eggs_walnuts": ((90, 60, 200), [("Eggs", "eggs whole", (), 100.0), ("Walnuts", "walnuts raw", ("raw",), 50.0)]),
    "apple": ((40, 200, 200), [("Apple", "apples gala raw", ("raw",), 150.0)]),
    "banana": ((120, 120, 120), [("Banana", "bananas raw", ("raw",), 120.0)]),
    "walnuts_apple": ((200, 40, 200), [("Walnuts", "walnuts raw", ("raw",), 20.0),
                                       ("Apple", "apples gala raw", ("raw",), 100.0)]),
    "unknown_dish": ((250, 250, 250), [("Mystery stew", "mystery stew", (), 250.0)]),
    "dragonfruit": ((5, 5, 5), [("Dragonfruit", "dragonfruit raw", ("raw",), 200.0)]),
}


def photo_of(colour):
    return min(PHOTOS, key=lambda k: sum((a - b) ** 2 for a, b in zip(PHOTOS[k][0], colour)))
