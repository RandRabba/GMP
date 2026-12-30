<div dir="rtl">

# GMP: جلسة اعتماد قرارات الوصول إلى 80%

أُعدّت في 30 ديسمبر 2026 لقائد المشروع والطبيب وأخصائي التغذية.

**هذه الوثيقة محايدة: لا توصي بأي خيار، ولا تقترح أي قيمة، ولا تعطي مثالًا. لا شيء فيها مُعتمد.**

- أسماء الإعدادات والنصوص الإنجليزية منقولة حرفيًا من المستودع. المصادر في القسم 7.
- اترك الخانة فارغة إذا لم يُتخذ القرار. GMP يرفض عندئذ ولا يخمّن.
- لا يُحتسب البند إلا إذا امتلأت خاناته الأربع كلها.
- تعبئة الوثيقة لا تفعّل شيئًا في النظام، ولا تضيف أي نقطة.
- الجهة المخوّلة بكل قرار مذكورة في العمود `Who` في `GMP_OWNER_DECISION_FORM.md`. ويبقى ذلك النموذج هو السجل الرسمي للقرارات.

| القسم | البنود | المتطلبات |
|---|---|---|
| 1 | D3-A، D3-R | R23 |
| 2 | 6 قيم للحصص وقيمتان للتنوع | R04، R05 |
| 3 | 13 قيمة إصدار إضافية | شرط لأي إصدار، ومنه R04 وR05 وR40 |
| 4 | القرار D4، و13 قيمة لبروتوكول الأهداف | R08، R11 |
| 5 | U-1 إلى U-4 | R40 |

المجموع 41 بندًا: 2 + 8 + 13 + 1 + 13 + 4. ويُضاف إليها سؤال وحدة `portion.amount_step` في القسم 2.

## 1. القرار D3: ما يُدخله المريض بنفسه

البندان منفصلان، ويمكن أن يختلف جوابهما.

| الرمز | السؤال | الخيارات في نموذج القرار |
|---|---|---|
| D3-A | هل يجوز استخدام **الحساسيات** (`allergies`) التي أدخلها المريض قبل أن يراجعها طبيب؟ | "(a) yes (b) only "I have none" (c) no" |
| D3-R | السؤال نفسه عن **القيود الغذائية** (`dietary restrictions`) | "(a) yes (b) only "I have none" (c) no" |

حالة التنفيذ اليوم:

| الخيار | ما يحدث | هل هو مبني؟ |
|---|---|---|
| (a) | يُستخدم ما أدخله المريض مباشرة | نعم، بإعدادين في DMS وليس في GMP: `GMP_ACCEPT_UNREVIEWED_PATIENT_ALLERGIES` و`GMP_ACCEPT_UNREVIEWED_PATIENT_RESTRICTIONS`. كلاهما متوقف افتراضيًا |
| (b) | يُستخدم الجواب "I have none" مباشرة، وينتظر كل ما عداه مراجعة الطبيب | لا، ويحتاج تعديلًا في DMS |
| (c) | لا تُستخدم أي معلومة قبل مراجعة الطبيب | نعم، وهو السلوك الحالي |

**القرار:**

| الرمز | البند | القرار | المصدر | الاسم والدور | التاريخ |
|---|---|---|---|---|---|
| D3-A | الحساسيات | | | | |
| D3-R | القيود الغذائية | | | | |

## 2. قيم الحصص والتنوع (R04، R05)

مكانها في المستودع: `ML/data/release/gmp_release_settings_v1.json`، وكلها `null` اليوم.

| الرمز | الإعداد | المعنى | النص في المستودع | الوحدة |
|---|---|---|---|---|
| P01 | `portion.min_scale` | أصغر حصة لوجبة مخططة، كمضاعف لكميات الوجبة | "Smallest portion of a planned meal, as a multiple of the meal's quantities" | مضاعف (`multiple`) |
| P02 | `portion.max_scale` | أكبر حصة لوجبة مخططة، كمضاعف لكميات الوجبة | "Largest portion, as a multiple" | مضاعف (`multiple`) |
| P03 | `portion.scale_step` | الخطوة بين حجمَي حصة متتاليين | "Step between two portion sizes" | غير محدد في المستودع. يذكر `ML/dms_ml/meal_plan/portions.py` فقط: "s on the grid min_scale..max_scale (step scale_step)" |
| P04 | `portion.amount_step` | تقريب الكميات | انظر "سؤال مفتوح" أسفل الجدول | **سؤال مفتوح: يُحسم قبل اعتماد أي قيمة** |
| P05 | `portion.min_adjustment` | أصغر تغيير لمكوّن واحد من وجبة المريض نفسه، كمضاعف | "Smallest change to one item of the patient's own meal, as a multiple" | مضاعف (`multiple`) |
| P06 | `portion.max_adjustment` | أكبر تغيير لمثل هذا المكوّن | "Largest change to such an item" | مضاعف: "new / original amount" (`ML/dms_ml/meal_plan/policy.py`) |
| P07 | `variety.window_days` | عدد الأيام التي يُحسب خلالها التكرار | "Number of days in which repetition is counted" | يوم (`days`) |
| P08 | `variety.max_uses_in_window` | كم مرة يجوز أن تظهر الوجبة نفسها خلال هذه الأيام | "How often one meal may appear in these days" | عدد المرات (`times`) |

### سؤال مفتوح: وحدة `portion.amount_step`

يصف المستودع هذه الوحدة بنصوص مختلفة:

| الملف | النص الحرفي |
|---|---|
| `GMP_OWNER_DECISION_FORM.md`، البند P04 | "Rounding of each quantity, in grams" |
| `ML/dms_ml/meal_plan/policy.py`، الصنف `PortionRules` | "Amounts are rounded to amount_step in the food's unit." |
| `ML/dms_ml/meal_plan/policy_proposal.py`، البند P04 | "rounding of every amount (g / ml)" |

**يجب حسم الوحدة قبل اعتماد أي قيمة لهذا الإعداد.** لا ترجّح هذه الوثيقة أي نص منها.

| السؤال | القرار | المصدر | الاسم والدور | التاريخ |
|---|---|---|---|---|
| ما وحدة `portion.amount_step`؟ | | | | |

**القرار:**

| الرمز | البند | القرار | المصدر | الاسم والدور | التاريخ |
|---|---|---|---|---|---|
| P01 | `portion.min_scale` | | | | |
| P02 | `portion.max_scale` | | | | |
| P03 | `portion.scale_step` | | | | |
| P04 | `portion.amount_step` | | | | |
| P05 | `portion.min_adjustment` | | | | |
| P06 | `portion.max_adjustment` | | | | |
| P07 | `variety.window_days` | | | | |
| P08 | `variety.max_uses_in_window` | | | | |

## 3. بقية قيم الإصدار (13 قيمة)

مكانها الملف نفسه: `ML/data/release/gmp_release_settings_v1.json`، وكلها `null` اليوم.

- النص الإنجليزي منقول حرفيًا من القسم 3 في `GMP_OWNER_DECISION_FORM.md`، وهو المرجع. الترجمة للتوضيح فقط.
- عن الإدخالات الممكنة يقول النموذج: "Possible entries" are what the software accepts. **They are technical limits, not advice.**

| الرمز | الإعداد | المعنى (النص الأصلي) | الإدخالات الممكنة (النص الأصلي) | الترجمة للتوضيح |
|---|---|---|---|---|
| P11 | `preservation.max_history_meals_per_type` | "How many recent own meals are considered for each meal type" | "0 to 20" | عدد وجبات المريض الحديثة التي تُؤخذ في الاعتبار لكل نوع وجبة |
| P12 | `eligible_diabetes_types` | "Who may receive a plan" | "one or more of: type1, type2, gestational, prediabetes, other" | من يجوز أن يحصل على خطة |
| P13 | `required_patient_fields` | "Data that must be known before a plan" | "any of: date_of_birth, sex, height, weight; or none" | البيانات التي يجب معرفتها قبل الخطة |
| P14 | `require_known_conditions` | "Must other medical conditions be known?" | "yes / no" | هل يجب معرفة الحالات الطبية الأخرى؟ |
| P15 | `condition_rules` | "For each condition: plan normally, or no plan" | "condition: no_dietary_rule_needed / block; or no rules" | لكل حالة: تخطيط عادي، أو لا خطة |
| P16 | `require_known_medications` | "Must medications be known? (D6)" | "yes / no" | هل يجب معرفة الأدوية؟ (يعتمد على D6) |
| P17 | `medication_rule` | "A patient who takes medication (D6)" | "block_when_active / approved_no_rule_needed" | المريض الذي يتناول دواء (يعتمد على D6) |
| P22 | `disclaimers` | "Text shown with every plan" | "one or more sentences" | النص الذي يظهر مع كل خطة |
| REL-1 | `alternative_energy` | "Use the 18 USDA energy values that were calculated by another method?" | "accept / exclude" | هل تُستخدم قيم الطاقة الـ18 من USDA التي حُسبت بطريقة أخرى؟ |
| REL-2 | `allergen_absence_basis` | "What proves that an allergen is absent? none = nothing does; ingredient_level = the food itself, without looking at cross-contact; ingredient_and_cross_contact = both" | "none / ingredient_level / ingredient_and_cross_contact" | ما الذي يثبت غياب مسبّب الحساسية؟ `none`: لا شيء يثبته. `ingredient_level`: المكوّن نفسه دون النظر إلى التلوث التبادلي. `ingredient_and_cross_contact`: كلاهما |
| REL-3 | `include_draft_template_amounts` | "Use meals that contain draft quantities (29 of 51)?" | "yes / no" | هل تُستخدم الوجبات التي فيها كميات مسودة (29 من 51)؟ |
| REL-4 | `released_by` | "Who releases" | "Name or project role" | من يصدر الإصدار |
| REL-5 | `released_at` | "When" | "Date and time" | متى يصدر |

### P16 وP17 يعتمدان على القرار D6

نص D6 في نموذج القرار:

> What may medications do? The two values are in section 3 (P16, P17)
>
> (a) only allow or block a plan (b) rules written by a clinician

**يجب تسجيل قرار D6 في نموذج القرار قبل اعتماد P16 أو P17.** لا تتخذ هذه الوثيقة قرار D6، ولا تقترح قيمة.

### بوابة الإصدار: 21 قيمة

ترفض أداة الإصدار `build_release` ما دامت أي قيمة من القيم الـ21 المطلوبة فارغة.

| المجموعة | العدد | القسم |
|---|---|---|
| P01 إلى P08 | 8 | 2 |
| P11 إلى P17، وP22، وREL-1 إلى REL-5 | 13 | 3 |
| **المجموع** | **21** | |

- القيم الـ13 في هذا القسم جزء من الـ21. وهي غير القيم الـ13 لبروتوكول الأهداف (T01 إلى T13) في القسم 4، التي لا تدخل في هذه البوابة.
- تطلب الأداة أيضًا ست قيم معبأة مسبقًا (P09، P10، P18 إلى P21). ينتظر نموذج القرار تأكيدها أو تصحيحها، وهي ليست من الـ21 ولا من بنود هذه الجلسة.

**القرار:**

| الرمز | البند | القرار | المصدر | الاسم والدور | التاريخ |
|---|---|---|---|---|---|
| P11 | `preservation.max_history_meals_per_type` | | | | |
| P12 | `eligible_diabetes_types` | | | | |
| P13 | `required_patient_fields` | | | | |
| P14 | `require_known_conditions` | | | | |
| P15 | `condition_rules` | | | | |
| P16 | `require_known_medications` | | | | |
| P17 | `medication_rule` | | | | |
| P22 | `disclaimers` | | | | |
| REL-1 | `alternative_energy` | | | | |
| REL-2 | `allergen_absence_basis` | | | | |
| REL-3 | `include_draft_template_amounts` | | | | |
| REL-4 | `released_by` | | | | |
| REL-5 | `released_at` | | | | |

## 4. القرار D4 وبروتوكول الأهداف (R08، R11)

### القرار D4

نص D4 في نموذج القرار ("section 4" هو القسم 4 من ذلك النموذج):

> May GMP calculate nutrition targets with the values of section 4?
>
> (a) yes, one activity factor for everyone (b) yes, with each patient's activity level; DMS must collect it first (c) no, a doctor enters them

**القرار:**

| الرمز | البند | القرار | المصدر | الاسم والدور | التاريخ |
|---|---|---|---|---|---|
| D4 | حساب أهداف التغذية | | | | |

### القيم الثلاث عشرة

عن هذه القيم يقول نموذج القرار: "They are needed only if D4 is (a) or (b)."

مكانها في المستودع: `ML/data/release/gmp_target_protocol_settings_v1.json`، وكلها `null` اليوم.

| الرمز | الإعداد | المعنى | النص في المستودع | الوحدة |
|---|---|---|---|---|
| T01 | `bmr_equation` | معادلة الطاقة في حالة الراحة | "Formula for energy at rest" | لا تنطبق (اختيار أو نص) |
| T02 | `activity_factor` | معامل نشاط واحد لكل المرضى | "One factor for every patient" | معامل يُضرب في طاقة الراحة: "resting energy x `activity_factor`" |
| T03 | `bmi_bands` | تغيير الطاقة حسب نطاق من BMI | "Change of energy for a BMI range" | النطاق بقيم BMI: "weight (kg) / height (m)^2"؛ والتغيير معامل: "energy x band factor" |
| T04 | `carbohydrate` | هدف الكربوهيدرات | "Carbohydrate target" | إحدى وحدتين تُختار: نسبة مئوية من الطاقة (`percent_of_energy`) أو غرام في اليوم (`grams_per_day`) |
| T05 | `protein` | هدف البروتين | "Protein target" | إحدى ثلاث وحدات تُختار: `percent_of_energy` أو `grams_per_day` أو `grams_per_kg_body_weight`، ومعها `limit` و`applies_to`؛ أو `not_targeted` |
| T06 | `fat` | هدف الدهون | "Fat target" | كما في T05 ("the same as protein") |
| T07 | `slot_distribution` | حصة كل وجبة من اليوم | "Share of the day for each meal" | كسر من اليوم لكل وجبة ("fraction of the day for each meal") |
| T08 | `tolerance_percent` | المسافة المسموحة عن الهدف | "Permitted distance from a target" | نسبة مئوية (`percent`) |
| T09 | `min_age_years` | أصغر عمر للمريض | "Youngest patient" | سنة (`years`) |
| T10 | `max_age_years` | أكبر عمر للمريض | "Oldest patient" | سنة (`years`) |
| T11 | `source` | من أين تأتي هذه القيم | "Where these values come from" | لا تنطبق (اختيار أو نص) |
| T12 | `released_by` | من يصدر البروتوكول | "Who releases" | لا تنطبق (اختيار أو نص) |
| T13 | `released_at` | متى يصدر | "When" | تاريخ ووقت ("Date and time") |

**القرار:**

| الرمز | البند | القرار | المصدر | الاسم والدور | التاريخ |
|---|---|---|---|---|---|
| T01 | `bmr_equation` | | | | |
| T02 | `activity_factor` | | | | |
| T03 | `bmi_bands` | | | | |
| T04 | `carbohydrate` | | | | |
| T05 | `protein` | | | | |
| T06 | `fat` | | | | |
| T07 | `slot_distribution` | | | | |
| T08 | `tolerance_percent` | | | | |
| T09 | `min_age_years` | | | | |
| T10 | `max_age_years` | | | | |
| T11 | `source` | | | | |
| T12 | `released_by` | | | | |
| T13 | `released_at` | | | | |

## 5. المكوّن غير المناسب للمريض (R40)

| الرمز | السؤال | النص في نموذج القرار |
|---|---|---|
| U-1 | هل يجوز أن يستبدل GMP مكوّنًا واحدًا غير آمن بدل حذف الوجبة؟ | "(a) no, drop the meal (b) yes, only under an approved rule" |
| U-2 | إذا كان الجواب (b): لأي أسباب؟ | "allergy / dietary restriction / both" |
| U-3 | إذا كان الجواب (b): ما الذي يجب معرفته عن المكوّن الجديد؟ | "Written evidence needed, including cross-contact" |
| U-4 | إذا كان الجواب (b): من يعتمد كل قاعدة؟ | "It must be a registered reviewer" |

لا تنطبق وحدة على هذه البنود.

**القرار:**

| الرمز | البند | القرار | المصدر | الاسم والدور | التاريخ |
|---|---|---|---|---|---|
| U-1 | السماح بالاستبدال | | | | |
| U-2 | الأسباب | | | | |
| U-3 | ما يجب معرفته عن المكوّن الجديد | | | | |
| U-4 | من يعتمد كل قاعدة | | | | |

## 6. قائمة التحقق بعد الاعتماد

لا تُحتسب نقاط أي متطلب قبل اكتمال كل المراحل التي تنطبق عليه، بالترتيب:

| المرحلة | متى تكتمل |
|---|---|
| 1. تسجيل الاعتماد | الخانات الأربع ممتلئة، والقرار منقول إلى `GMP_OWNER_DECISION_FORM.md` |
| 2. توفير القيم المطلوبة | كل القيم التي يحتاجها المتطلب معتمدة، ولا قيمة ناقصة |
| 3. التنفيذ | القيم أو القواعد موجودة في المستودع كما اعتُمدت تمامًا، والكود يدعم الخيار المعتمد |
| 4. التحقق الآلي | الاختبارات تنجح بالقيم المعتمدة، لا بقيم مخترعة |
| 5. إنشاء إصدار فعلي | الأداة كتبت الإصدار، وسُجّل برقمه وSHA-256 |
| 6. استخدام الإصدار في خطة، حيث يلزم | خطة فعلية أُنشئت من الإصدار المسجّل |
| 7. دليل التكامل | اختبارات GMP مع System Backend ناجحة، والأمر والأعداد والـ commit وتشغيل CI موثّقة |
| 8. تحديث النقاط | بعد التحقق من الدليل فقط، بالقاعدة الحالية دون تغييرها |

**النماذج الفارغة وتحضير هذه الجلسة لا تكمل أي مرحلة.**

### الإصدار (شرط لـR04 وR05 وR40)

- [ ] **1. الاعتماد:** وحدة `portion.amount_step` محسومة، وقرار D6 مسجّل قبل P16 وP17، ثم القيم الـ21 مسجّلة.
- [ ] **2. القيم:** القيم الـ21 كلها متوفرة، والقيم الست المعبأة مسبقًا مؤكدة في نموذج القرار.
- [ ] **3. التنفيذ:** إدخال القيم في `ML/data/release/gmp_release_settings_v1.json`.
- [ ] **4. التحقق الآلي:** `ML/tests/test_release.py`، ثم كل اختبارات `ML/tests`.
- [ ] **5. الإصدار الفعلي:** تشغيل `ML/scripts/build_release.py` دون رفض، ثم تسجيل ملفاته الثلاثة برقمها وSHA-256.

إنشاء الإصدار لا يضيف نقاطًا بحد ذاته.

### R23 (D3-A وD3-R)

- [ ] **1. الاعتماد:** D3-A وD3-R مسجّلان، كل منهما على حدة.
- [ ] **2. القيم:** لا تنطبق.
- [ ] **3. التنفيذ:** عند (a) يفعّل فريق DMS الإعداد المناسب. عند (b) يبني فريق DMS التعديل أولًا. عند (c) لا يتغير شيء.
- [ ] **4. التحقق الآلي:** `test_c1_an_allergy_the_doctor_has_not_reviewed_blocks_the_plan` و`test_c1b_with_the_setting_on_an_unreviewed_allergy_is_used_and_still_protects_the_patient` في `Backend/tests/test_gmp_cross_backend_scenarios.py`، و`test_s03_unreviewed_allergies_and_restrictions_are_never_sent_as_confirmed` في `Backend/tests/test_gmp_dms_integration.py`.
- [ ] **اختبار ناقص:** لا يوجد اختبار تكامل يثبت استخدام **قيد غذائي محدد** غير مراجَع مع تفعيل إعداده. يلزم إذا كان جواب D3-R هو (a).
- [ ] **5 و6. الإصدار واستخدامه:** لا يطلبهما دليل R23 في السجل ("The existing tests, with the chosen setting").
- [ ] **7. دليل التكامل** بالإعداد المختار، ثم **8. تحديث النقاط**.

### R04 وR05 (الحصص والتنوع)

- [ ] **1 إلى 5:** قائمة "الإصدار" أعلاه مكتملة.
- [ ] **6 و7. خطة من الإصدار ودليل التكامل:** اختبار الخطة المتكامل بالقيم المعتمدة، ومنه `test_h4_every_longer_plan_is_complete_validated_and_read_back`.
- [ ] **8. تحديث النقاط.**

### R08 وR11 (بروتوكول الأهداف)

- [ ] **1. الاعتماد:** D4 مسجّل أولًا، ثم القيم الثلاث عشرة إذا كان الجواب (a) أو (b).
- [ ] **2. القيم:** القيم الثلاث عشرة كلها متوفرة. ترفض `ML/scripts/build_target_protocol.py` ما دامت أي منها فارغة.
- [ ] **3. التنفيذ عند (a):** إدخال القيم في ملف البروتوكول.
- [ ] **3. التنفيذ عند (b):** يجمع DMS مستوى النشاط أولًا. ويلزم أيضًا تعديل في GMP، لأن البروتوكول الحالي فيه معامل واحد لكل المرضى: "ONE factor for every patient: activity level is not collected".
- [ ] **عند (c):** لا تلزم القيم الثلاث عشرة. أثر هذا الخيار على نقاط R08 وR11 غير محدد في المستودع، فيُحسم قبل أي تحديث للنقاط.
- [ ] **4. التحقق الآلي:** `ML/tests/test_target_protocol.py`.
- [ ] **5. الإصدار الفعلي:** ملف البروتوكول مسجّل برقمه وSHA-256 في `RELEASED_TARGET_PROTOCOLS`.
- [ ] **6 و7. خطة ودليل التكامل:** `test_h1`، `test_h2`، `test_h3` و`test_h6` في `Backend/tests/test_gmp_cross_backend_scenarios.py` بالبروتوكول المعتمد، ودون أهداف يُدخلها طبيب.
- [ ] **8. تحديث النقاط.**

### R40 (المكوّن غير المناسب)

- [ ] **1. الاعتماد:** U-1 مسجّل. وإذا كان (b): U-2 وU-3 وU-4 مسجّلة أيضًا، ومعها كل قاعدة على حدة في نموذج القرار.
- [ ] **2 و3. القواعد والتنفيذ عند (b):** تسجيل المراجع في `CATALOGUE_REVIEWERS`، ثم إدخال كل قاعدة معتمدة مع مصدرها ومراجعها وأسبابها (`uses`).
- [ ] **عند (a):** لا تُدخل أي قاعدة. أثر هذا الخيار على نقاط R40 غير محدد في المستودع، فيُحسم قبل أي تحديث للنقاط.
- [ ] **4. التحقق الآلي:** `ML/tests/test_unsuitable_food_exchange.py` و`ML/tests/test_release.py`.
- [ ] **5. الإصدار الفعلي:** قائمة "الإصدار" أعلاه مكتملة، والقواعد جزء منه.
- [ ] **6 و7. خطة ودليل التكامل:** `test_a8_an_ingredient_is_replaced_only_under_an_approved_rule` و`test_a9_a_food_with_the_patients_allergen_is_exchanged_only_under_a_rule_for_that_case` بقاعدة معتمدة.
- [ ] **8. تحديث النقاط.**

### R06 غير محتسب هنا

تعبئة القيم الـ21 أو اعتمادها لا يكفي لنقاط R06. الدليل المطلوب في السجل هو: "A real release accepted by the start check and used for a plan". لذلك لا يظهر R06 في الجدول التالي.

### ما يمكن أن تضيفه هذه البنود

| | النقاط | المجموع المُعلن |
|---|---|---|
| اليوم | - | 70.90 من 94.5 = 75.0% |
| الحد الأقصى لبنود هذه الجلسة (R23 1.2، R04 0.8، R05 0.4، R08 0.8، R11 1.2، R40 0.8) | 5.2 | 76.10 = 80.5% |
| المطلوب لـ80% | 4.70 | 75.6 |

**لا يتحقق هذا الحد الأقصى إلا إذا اعتُمدت كل بنود هذه الجلسة ونُفّذت وتم التحقق منها.** الفائض فوق 80% هو 0.50 نقطة فقط. لذلك يبقى المجموع فوق 80% إذا نقص R05 وحده (0.4 نقطة)، أما نقص أي متطلب آخر من هذه الستة فيُبقيه تحت 80%. القرار D4 والقيم الـ13 الإضافية لا ترفع هذا الحد. وإعداد هذه الوثيقة لا يضيف أي نقطة.

## 7. المصادر

- `GMP_OWNER_DECISION_FORM.md`: المقدمة والأقسام 2 و3 و4 و5
- `GMP_EXTERNAL_INTEGRATION_HANDOFF.md`، القسم 3
- `ML/data/release/gmp_release_settings_v1.json` و`ML/data/release/gmp_target_protocol_settings_v1.json`
- `ML/dms_ml/meal_plan/policy.py` و`portions.py` و`policy_proposal.py` و`release.py` و`target_protocol.py` و`templates.py`
- `ML/scripts/build_release.py` و`ML/scripts/build_target_protocol.py`
- `GMP_UPDATED_REQUIREMENT_SCORE_LEDGER.md`، القسم 2

</div>
