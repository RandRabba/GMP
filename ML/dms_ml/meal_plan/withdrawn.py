"""Foods and meals that GMP does not offer, whatever their reviews say (project lead, 2 January 2027).

The records stay in the source, candidate and draft files. An approval, a release setting or the manual phone mode cannot
bring them back: release.py, catalogue_publish.py, restrictions.FoodFilter (generator, preserved meals and replacement) and,
on its own, validator.py all ask this list. It is a project decision, not a clinical one: no professional has reviewed it.
"""
from __future__ import annotations

FAVA = "withdrawn: risk in G6PD deficiency, which the app does not ask about"
#: food_ref -> reason. The second one is the fava bean dish of the Bahrain tables, which no release uses today.
#: Before the Bahrain falafel (FOOD_0044) is ever used, somebody must check whether it is made with fava beans.
WITHDRAWN_FOODS: dict[str, str] = {"usda_fdc:173753": FAVA, "bahrain_fct:FOOD_0045": FAVA}
#: template_id -> reason
WITHDRAWN_MEALS: dict[str, str] = {"MT-RCP-0105": FAVA}


def withdrawn_meal(template_id: str, food_refs) -> str | None:
    """Why this meal is withdrawn: it is on the list, or one of its foods is."""
    return WITHDRAWN_MEALS.get(template_id) or next((WITHDRAWN_FOODS[r] for r in food_refs if r in WITHDRAWN_FOODS), None)
