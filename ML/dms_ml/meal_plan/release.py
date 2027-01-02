"""RELEASED configuration: the food catalogue, the meal templates and the generation rules GMP uses for real patients,
built from the validated candidate data and an explicit release settings file - WITHOUT any approval workflow.

    result = build_release(settings, candidate_catalogue, evidence, definitions)   -> ReleaseResult
    (raises ReleaseRefused listing EVERY missing / invalid setting - nothing is defaulted)

A release replaces the former approval gates by a controlled, versioned configuration:
* every input is the validated candidate data (the candidate validator must report 0 problems);
* every choice that affects patients is an explicit setting in the release file - none has a default:
  - `alternative_energy`: "accept" | "exclude"  (the 18 USDA energy values given only as Atwater energy);
  - `allergen_absence_basis`: "none" | "ingredient_level" | "ingredient_and_cross_contact" (what counts as "absent");
  - `include_draft_template_amounts`: true | false (templates with engineering-draft reference amounts);
  - `policy`: a value for every generation-rule setting (P01-P22);
* two optional parts are empty unless the release file states them, and nothing is ever made up for them:
  - `arabic_names`: food_ref or template_id -> Arabic name (the manifest counts what has none; those stay English);
  - `dietary_attributes`: food_ref -> restriction -> compatible / incompatible (what is not stated stays "unknown");
  - `substitutions`: ingredient substitution rules, each with its source and a REGISTERED reviewer
    (catalogue_review.CATALOGUE_REVIEWERS, empty today), between two released foods with the same unit;
* every Arabic name and dietary attribute names one of the release's `sources` (who supplied it, which version, under
  which licence); the manifest lists them. This records where data comes from; it is not an approval;
* the outputs carry the release id / version / time; the engine accepts them only when pinned in the release
  registries (catalogue.PRODUCTION_CATALOGUES, templates.PRODUCTION_TEMPLATE_REGISTRIES, policy.PRODUCTION_POLICIES)
  and, in the GMP Backend, by path + SHA-256.

Allergens per food and group (never weakened): "present" from presence evidence; "absent" ONLY from absence evidence
admitted by `allergen_absence_basis`; everything else "unknown" (which excludes the food for a patient with that
allergy). A single-food identity is never treated as proof that cross-contact is impossible unless the release says
"ingredient_and_cross_contact" AND the evidence itself states cross-contact "excluded".
Every food added after the first 39 (FIRST_FOODS) is released only when its food review is approved, whatever its source;
until then it is listed in the manifest as excluded. A
withdrawn food or meal (withdrawn.py) is never released, also when it is approved; the manifest gives the reason. Every released food names its own USDA release.
Dietary attributes: "unknown" unless the release file states them per food. A statement that the evidence of the same
release contradicts (e.g. "vegan" for a food in which milk is present) refuses the release.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from pydantic import Field, ValidationError

from . import arithmetic
from .allergen_evidence import AllergenEvidenceSet
from .catalogue import CatalogueSource, FoodCatalogue
from .catalogue_candidate import CandidateCatalogue
from .catalogue_publish import MAX_COMPONENT_AMOUNT, per_serving_amounts
from .catalogue_recipes import RecipeDefinition
from .catalogue_review import REQUIRED_NUTRIENTS, reviewer_problem
from .catalogue_source_usda import USDA_FOUNDATION, usda_release
from .contracts import (ALLERGEN_CODES, DIETARY_RESTRICTIONS, ID, NUTRIENT_KEYS, SEMVER, CategoryAssignment, Contract,
                        FoodNutrient, FoodSnapshot, NutrientSource, SettingBool, SettingNumber, UtcDatetime,
                        setting_problems)
from .policy import GenerationPolicy, PolicyApproval
from .policy_proposal import PolicyProposal
from .templates import (DEFAULT_RULE_USES, MealTemplate, ReviewRecord, SubstitutionRule, TemplateComponent,
                        TemplateRegistry)
from .text_screen import engine_text_problem
from .withdrawn import WITHDRAWN_FOODS, withdrawn_meal

ABSENCE_BASES = ("none", "ingredient_level", "ingredient_and_cross_contact")
#: "compatible" with the restriction is impossible when one of these is PRESENT (what the words mean, not a clinical rule).
#: Milk says nothing about lactose_free: lactose-free milk is milk.
CONTRADICTS = {"vegan": ("milk", "eggs", "fish", "crustaceans", "molluscs"),
               "vegetarian": ("fish", "crustaceans", "molluscs"), "gluten_free": ("cereals_containing_gluten",)}
#: The closed list of the 39 foods of the first candidate catalogue: they follow the release settings, without an approved
#: food review. NEVER add a food here. Every other food needs an approved review, so a new one cannot slip through.
FIRST_FOODS = frozenset(f"usda_fdc:{n}" for n in (
    321360, 321611, 323294, 325430, 328637, 328841, 329370, 330137, 331960, 332282, 333374, 334194,
    746769, 746770, 746772, 746773, 746785, 747447, 748967, 790646, 1105314, 1750341, 1999632, 2258587,
    2262072, 2346394, 2346396, 2346403, 2346404, 2346406, 2346409, 2512380, 2512381, 2644283, 2644288, 2684440,
    2685568, 2758994, 2759000))
_ARABIC = re.compile("[\u0621-\u064a]")


class ReleaseRefused(ValueError):
    def __init__(self, problems: list[str]):
        super().__init__("release refused: " + "; ".join(problems))
        self.problems = problems


class SubstitutionSetting(Contract):
    """One ingredient substitution of the release file. Every field is required, except ``uses``: a rule may replace a
    food the patient must not eat (allergen, dietary restriction) only when it names "allergen" or "dietary_restriction" itself."""
    rule_id: str
    from_food_ref: str
    to_food_ref: str
    amount_ratio: SettingNumber
    meal_types: tuple[str, ...]
    source: str
    reviewed_by: str
    reviewed_at: str
    uses: tuple[str, ...] = DEFAULT_RULE_USES


class DataSource(Contract):
    """Where names or attributes of the release file come from. Every field is required and written by the release owner."""
    name: str = Field(min_length=3, max_length=200)
    version: str = Field(min_length=1, max_length=80, description="edition, version or date of the source")
    licence: str = Field(min_length=3, max_length=200, description="licence or written permission to use and publish it")
    supplied_by: str = Field(min_length=3, max_length=120, description="who prepared the entries (role or name)")


class ReleaseSettings(Contract):
    release_id: str = Field(pattern=ID)
    version: str = Field(pattern=SEMVER)
    released_by: str = Field(pattern=ID, description="who releases (project role / id) - not an approval")
    released_at: UtcDatetime
    alternative_energy: str | None = None
    allergen_absence_basis: str | None = None
    include_draft_template_amounts: SettingBool | None = None
    dietary_attributes: dict[str, dict[str, str]] = Field(default_factory=dict)
    policy: dict[str, object] = Field(default_factory=dict, description="setting -> value, every P01-P22 setting")
    arabic_names: dict[str, str] = Field(default_factory=dict, description="food_ref or template_id -> Arabic name")
    sources: dict[str, DataSource] = Field(default_factory=dict, description="source id -> source")
    dietary_attribute_sources: dict[str, str] = Field(default_factory=dict, description="food_ref -> source id")
    arabic_name_sources: dict[str, str] = Field(default_factory=dict, description="food_ref or template_id -> source id")
    substitutions: tuple[SubstitutionSetting, ...] = ()


@dataclass
class ReleaseResult:
    catalogue: FoodCatalogue
    registry: TemplateRegistry
    policy: GenerationPolicy
    manifest: dict
    excluded: list[tuple[str, str]] = field(default_factory=list)


def _substitution_rules(s: ReleaseSettings, cat: CandidateCatalogue, reviewers) -> tuple[list, list[str]]:
    units = {f.canonical_id: f.basis_unit for f in cat.foods}
    rules, problems = [], []
    for x in s.substitutions:
        found = [f"{ref} is not a catalogue food" for ref in (x.from_food_ref, x.to_food_ref) if ref not in units]
        if not found and units[x.from_food_ref] != units[x.to_food_ref]:
            found.append("the two foods have different units")
        if who := reviewer_problem(x.reviewed_by, "production", reviewers):
            found.append(who)
        try:
            rules.append(SubstitutionRule(
                rule_id=x.rule_id, from_food_ref=x.from_food_ref, to_food_ref=x.to_food_ref,
                amount_ratio=x.amount_ratio, meal_types=x.meal_types, source=x.source, approval="approved",
                data_use="production", uses=x.uses,
                review=ReviewRecord(status="reviewed", reviewed_by=x.reviewed_by, reviewed_at=x.reviewed_at)))
        except ValidationError as exc:
            found.append("invalid rule: " + "; ".join(e["msg"] for e in exc.errors()))
        problems += [f"substitutions {x.rule_id}: {p}" for p in found]
    ids = [x.rule_id for x in s.substitutions]
    problems += [f"substitutions {i}: listed more than once" for i in sorted({i for i in ids if ids.count(i) > 1})]
    return rules, problems


def _source_problems(s: ReleaseSettings) -> list[str]:
    p = []
    for field, stated, named in (("dietary_attributes", s.dietary_attributes, s.dietary_attribute_sources),
                                 ("arabic_names", s.arabic_names, s.arabic_name_sources)):
        for key in stated:
            if key not in named:
                p.append(f"{field} {key}: no source is stated")
        for key, source in named.items():
            if key not in stated:
                p.append(f"{field} {key}: a source is stated but no entry")
            if source not in s.sources:
                p.append(f"{field} {key}: {source!r} is not one of the release's sources")
    return p


def _contradictions(s: ReleaseSettings, evidence: AllergenEvidenceSet) -> list[str]:
    p = []
    for ref, attrs in s.dietary_attributes.items():
        present = {e.allergen for e in evidence.for_food(ref) if e.status == "present"}
        p += [f"dietary_attributes {ref}: {r}='compatible' contradicts the evidence that {a} is present"
              for r, groups in CONTRADICTS.items() if attrs.get(r) == "compatible" for a in groups if a in present]
        if attrs.get("vegan") == "compatible" and attrs.get("vegetarian") == "incompatible":
            p.append(f"dietary_attributes {ref}: a vegan food cannot be incompatible with a vegetarian diet")
    return p


def _settings_problems(s: ReleaseSettings, proposal: PolicyProposal, cat: CandidateCatalogue,
                       template_ids: set[str]) -> list[str]:
    p = []
    if s.alternative_energy not in ("accept", "exclude"):
        p.append("alternative_energy must be 'accept' or 'exclude'")
    if s.allergen_absence_basis not in ABSENCE_BASES:
        p.append(f"allergen_absence_basis must be one of {ABSENCE_BASES}")
    if s.include_draft_template_amounts is None:
        p.append("include_draft_template_amounts must be true or false")
    refs = {f.canonical_id for f in cat.foods}
    for ref, attrs in s.dietary_attributes.items():
        if ref not in refs:
            p.append(f"dietary_attributes: {ref} is not a catalogue food")
        for r, v in attrs.items():
            if r not in DIETARY_RESTRICTIONS or v not in ("compatible", "incompatible"):
                p.append(f"dietary_attributes {ref}: {r}={v!r} (restriction / value unknown)")
    for key, name in s.arabic_names.items():
        if key not in refs and key not in template_ids:
            p.append(f"arabic_names: {key} is not a catalogue food or meal template")
        if not _ARABIC.search(name) or not name.strip() or len(name) > 120:
            p.append(f"arabic_names {key}: not an Arabic name of at most 120 characters")
        elif engine_text_problem(name):
            p.append(f"arabic_names {key}: medication language or a claim")
    settings = {i.setting for i in proposal.items}
    missing = sorted(k for k in settings if s.policy.get(k) is None)       # absent or null = not decided
    if missing:
        p.append("policy settings without a value: " + ", ".join(missing))
    unknown = sorted(set(s.policy) - settings)
    if unknown:
        p.append("unknown policy settings: " + ", ".join(unknown))
    return p


def _allergen_status(ref: str, evidence: AllergenEvidenceSet, basis: str) -> dict[str, str]:
    status = {g: "unknown" for g in ALLERGEN_CODES}
    for e in evidence.for_food(ref):
        if e.status in ("present", "may_contain"):
            if status[e.allergen] != "present":
                status[e.allergen] = e.status
    for e in evidence.for_food(ref):
        if e.status != "absent" or status[e.allergen] in ("present", "may_contain"):
            continue
        method = evidence.method(e.method_id)
        if basis == "ingredient_level":
            status[e.allergen] = "absent"
        elif basis == "ingredient_and_cross_contact" and e.cross_contact == "excluded" and method is not None \
                and method.answers_cross_contact:
            status[e.allergen] = "absent"
    return status


def _food(f, settings: ReleaseSettings, evidence: AllergenEvidenceSet) -> FoodSnapshot:
    nutrients, sources = {}, {}
    for k in NUTRIENT_KEYS:
        n = f.nutrients[k]
        usable = n.state == "reported" and n.value is not None and not (
            n.needs_acceptance and settings.alternative_energy != "accept")
        if usable:
            nutrients[k] = FoodNutrient(state="reported", value=float(n.value))
            if n.source_nutrient:
                sources[k] = NutrientSource(source_nutrient=n.source_nutrient, basis=n.basis or "not_stated",
                                            derivation_code=n.derivation_code)
        else:
            nutrients[k] = FoodNutrient(state="not_reported")          # missing stays missing, never 0
    status = _allergen_status(f.canonical_id, evidence, settings.allergen_absence_basis)
    usda = usda_release(f.source_release)
    named = "" if usda is USDA_FOUNDATION else f"{usda.label} "        # Foundation: the wording of earlier releases
    attrs = {r: "unknown" for r in DIETARY_RESTRICTIONS}
    attrs.update(settings.dietary_attributes.get(f.canonical_id, {}))
    return FoodSnapshot(
        food_ref=f.canonical_id, source="usda_fdc", source_record_id=f.source_record_id, name_en=f.name_en,
        name_ar=settings.arabic_names.get(f.canonical_id, f.name_ar), food_kind="generic_food", basis_amount=f.basis_amount, basis_unit=f.basis_unit,
        basis_status="confirmed", nutrients=nutrients, review_status=f"released {settings.release_id}"[:40],
        quality_flags=f.quality_flags, source_version=f"USDA FDC {named}record {f.source_record_sha256[:16]}",
        source_sha256=usda.sha256, allergen_data="per_allergen", allergen_status=status,
        contains_allergens=tuple(sorted(g for g, v in status.items() if v in ("present", "may_contain"))),
        dietary_attributes=attrs, usable=True, unusable_reasons=(), nutrient_sources=sources or None)


def _policy(settings: ReleaseSettings, proposal: PolicyProposal) -> GenerationPolicy:
    v = settings.policy
    sub = lambda prefix: {k.split(".")[1]: v[k] for k in v if k.startswith(prefix)}        # noqa: E731
    return GenerationPolicy(
        policy_id=proposal.policy_id, version=settings.version, data_use="production",
        approval=PolicyApproval(status="released", approved_by=settings.released_by,
                                approved_at=settings.released_at, reference=f"release {settings.release_id}"),
        portion=sub("portion."), variety=sub("variety."), preservation=sub("preservation."),
        eligible_diabetes_types=v["eligible_diabetes_types"],
        required_patient_fields=v["required_patient_fields"],
        require_known_conditions=v["require_known_conditions"], condition_rules=v["condition_rules"],
        require_known_medications=v["require_known_medications"], medication_rule=v["medication_rule"],
        require_known_restrictions=v["require_known_restrictions"], allow_ambiguous_basis=v["allow_ambiguous_basis"],
        max_candidates_per_slot=v["max_candidates_per_slot"], max_search_steps=v["max_search_steps"],
        disclaimers=v["disclaimers"])


def build_release(settings: ReleaseSettings, candidate: CandidateCatalogue, evidence: AllergenEvidenceSet,
                  definitions: list[RecipeDefinition], proposal: PolicyProposal, *,
                  reviewers: dict | None = None) -> ReleaseResult:
    """reviewers: who may review a substitution rule (default: the project's registry, empty today)."""
    problems = _settings_problems(settings, proposal, candidate, {d.template_id for d in definitions})
    released = [f for f in candidate.foods if f.canonical_id not in WITHDRAWN_FOODS
                and (f.canonical_id in FIRST_FOODS or f.approval_status == "approved")]
    rules, rule_problems = _substitution_rules(settings, candidate.model_copy(update={"foods": tuple(released)}), reviewers)
    problems += rule_problems + _source_problems(settings) + _contradictions(settings, evidence)
    if candidate.data_use != "production" or evidence.data_use != "production":
        problems.append("release inputs must be the production candidate data")
    if problems:
        raise ReleaseRefused(problems)
    try:
        policy = _policy(settings, proposal)
    except ValueError as exc:                                             # an out-of-range value, a bad text, ...
        found = setting_problems(exc) if isinstance(exc, ValidationError) else [str(exc)]
        raise ReleaseRefused([f"policy values invalid: {x}" for x in found]) from None

    foods = {f.canonical_id: _food(f, settings, evidence) for f in released}
    releases = {r: sum(f.source_release == r for f in released) for r in dict.fromkeys(f.source_release for f in released)}
    catalogue = FoodCatalogue(
        catalogue_id=f"gmp-released-{settings.release_id}"[:64], version=settings.version, data_use="production",
        sources=tuple(CatalogueSource(
            source="usda_fdc", sha256=u.sha256,
            version=f"USDA FoodData Central {u.data_type if r is None else u.label} (released subset)",
            description=f"GMP release {settings.release_id} of the validated candidate foods" + (f"; {u.note}" if u.note else ""))
            for r, u in ((r, usda_release(r)) for r in releases)),
        foods=foods)

    excluded, templates = [], []
    when = settings.released_at.isoformat()
    for d in sorted(definitions, key=lambda x: x.recipe_id):
        if why := withdrawn_meal(d.template_id, (c.food_ref for c in d.components)):
            excluded.append((d.template_id, why))
            continue
        draft = any("PROPOSED DRAFT" in (c.quantity_source or "") for c in d.components)
        if draft and not settings.include_draft_template_amounts:
            excluded.append((d.template_id, "draft_reference_amounts_not_released"))
            continue
        if not d.categories:
            excluded.append((d.template_id, "no_meal_category"))
            continue
        missing_foods = [c.food_ref for c in d.components if c.food_ref not in foods]
        if missing_foods:
            excluded.append((d.template_id, "food_not_in_release:" + ",".join(missing_foods)))
            continue
        # drafts without serving data: each quantity IS the reference amount of one meal (the same reading as the
        # candidate template validation, template_candidate.py)
        amounts = per_serving_amounts(d) if d.serving is not None else \
            {c.component_id: float(c.quantity) for c in d.components}
        if any(not (0 < a <= MAX_COMPONENT_AMOUNT) for a in amounts.values()):
            excluded.append((d.template_id, "component_amount_out_of_range"))
            continue
        totals = arithmetic.total([arithmetic.item_nutrients(foods[c.food_ref], amounts[c.component_id])
                                   for c in d.components])
        inexact = [k for k in REQUIRED_NUTRIENTS if not totals[k].exact]
        if inexact:
            excluded.append((d.template_id, "serving_total_not_exact:" + ",".join(inexact)))
            continue
        cats = tuple(CategoryAssignment(category=c.category, reason=c.reason, status="released",
                                        reviewed_by=settings.released_by, reviewed_at=when) for c in d.categories)
        templates.append(MealTemplate(
            template_id=d.template_id, version=d.version, name_en=d.name_en,
            name_ar=settings.arabic_names.get(d.template_id),       # never the draft's own, unreleased translation
            meal_types=d.meal_types, categories=cats,
            components=tuple(TemplateComponent(component_id=f"c{n}", food_ref=c.food_ref,
                                               reference_amount=amounts[c.component_id], unit=c.unit,
                                               scalable=c.scalable) for n, c in enumerate(d.components, 1)),
            review=ReviewRecord(status="released", reviewed_by=settings.released_by, reviewed_at=when),
            approval="released", source=("; ".join(d.sources) or f"release {settings.release_id}")[:200],
            data_use="production"))
    if not templates:
        raise ReleaseRefused(["no template can be released"] + [f"{t}: {r}" for t, r in excluded])
    registry = TemplateRegistry(registry_id=f"gmp-released-{settings.release_id}"[:64], version=settings.version,
                                data_use="production", templates=tuple(templates),
                                substitutions=tuple(rules))
    manifest = {
        "release_id": settings.release_id, "version": settings.version, "released_by": settings.released_by,
        "released_at": when, "catalogue": {"id": catalogue.catalogue_id, "sha256": catalogue.sha256,
                                           "foods": len(foods)},
        "food_releases": {u.label: {"foods": n, "source_sha256": u.sha256, **({"note": u.note} if u.note else {})}
                          for u, n in ((usda_release(r), n) for r, n in releases.items())},
        "excluded_foods": [(f.canonical_id, WITHDRAWN_FOODS.get(f.canonical_id, "food_review_not_approved"))
                           for f in candidate.foods if f not in released],
        "registry": {"id": registry.registry_id, "sha256": registry.sha256, "templates": len(templates),
                     "substitutions": [r.rule_id for r in rules]},
        "without_arabic_name": {"foods": sum(not f.name_ar for f in foods.values()),
                                "templates": sum(not t.name_ar for t in templates)},
        "sources": {i: {**x.model_dump(), "dietary_attributes": sum(v == i for v in settings.dietary_attribute_sources.values()),
                        "arabic_names": sum(v == i for v in settings.arabic_name_sources.values())}
                    for i, x in sorted(settings.sources.items())},
        "policy": {"id": policy.policy_id, "version": policy.version, "sha256": policy.sha256},
        "settings": {"alternative_energy": settings.alternative_energy,
                     "allergen_absence_basis": settings.allergen_absence_basis,
                     "include_draft_template_amounts": settings.include_draft_template_amounts,
                     "dietary_attributes_for_foods": len(settings.dietary_attributes)},
        "inputs": {"candidate_catalogue_sha256": candidate.sha256, "allergen_evidence_sha256": evidence.sha256},
        "excluded_templates": excluded}
    return ReleaseResult(catalogue, registry, policy, manifest, excluded)
