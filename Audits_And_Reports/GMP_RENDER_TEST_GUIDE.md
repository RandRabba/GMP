# دليل الاختبار المستضاف على Render (R33)

30 ديسمبر 2026. هذا الدليل لشخص ينفّذ كل خطوة بيده. **نُفّذ الاختبار في 31 ديسمبر 2026:** 15 PASS، و0 FAIL، و`isolation` وحده NOT RUN، ثم حُذفت الخدمتان. الدليل: [`staging-report-20261231-004127.json`](staging-report-20261231-004127.json)، والتفاصيل والحدود في `GMP_UPDATED_REQUIREMENT_SCORE_LEDGER.md`، القسم 8. البيانات كلها اصطناعية، ولا يُستعمل أي مريض حقيقي.

**ما الذي سنفعله؟** نشغّل خدمتين مجانيتين على Render لمدة قصيرة: خدمة DMS التجريبية ثم خدمة GMP. تستعمل الخدمتان مشروع Firebase جديدًا واحدًا. بعدها نشغّل فحصًا واحدًا من هذا الكمبيوتر، ثم نوقف الخدمتين وننظّف.

**قاعدة التقييم** مسجّلة قبل التشغيل في `GMP_UPDATED_REQUIREMENT_SCORE_LEDGER.md`، القسم 7.

## قواعد التوقف

توقّف فورًا ولا تكمل في أي من هذه الحالات:

- **طلب Render أو Firebase بطاقة دفع.** أغلق الصفحة ولا تُدخل أي بطاقة.
- ظهر اسم المشروع `dmsa-d5604` أو `gmp-verification-test` في أي أمر أو صفحة تعمل عليها.
- ظهرت كلمة `REFUSED` أو `NOT CONFIRMED`.
- اختلفت النتيجة عن "النتيجة المتوقعة" في الخطوة.

**لا تكتب كلمة مرور أو مفتاحًا أو سرًّا** في ملف داخل المستودع أو في محادثة أو صورة شاشة. قد تختلف أسماء الأزرار قليلًا في الموقعين. إذا لم تجد ما يقابل الاسم المكتوب، فتوقّف واسأل.

## قبل البدء

افتح نافذة PowerShell واحدة وأبقها مفتوحة حتى النهاية. ادخل إلى مجلد `Backend` في مستودع **GMP**:

```powershell
cd "$HOME\Desktop\GMP\Backend"
New-Item -ItemType Directory -Force "$HOME\gmp-render-test" | Out-Null
Remove-Item Env:FIRESTORE_EMULATOR_HOST, Env:FIREBASE_AUTH_EMULATOR_HOST -ErrorAction SilentlyContinue
```

**النتيجة المتوقعة:** لا رسالة خطأ. المجلد `gmp-render-test` خارج كل المستودعات، وفيه نحفظ المفتاح والتقرير.

## 1. مشروع Firebase جديد

مشروع واحد مشترك بين الخدمتين.

1. افتح `https://console.firebase.google.com` ثم **Create a project**. اختر اسمًا جديدًا، مثل `gmp-render-test`. أوقف Google Analytics.
2. افتح **Project settings > General** وانسخ **Project ID** كما هو. قد يختلف عن الاسم.
3. تأكد أن الخطة المعروضة هي **Spark** (بلا فوترة). لا تضغط Upgrade.
4. افتح **Firestore Database > Create database**. اترك المعرّف `(default)`، واختر **Standard** إذا سُئلت، ثم **Production mode**. اختر موقعًا قريبًا من منطقة Render التي ستختارها في الخطوة 4. لا يمكن تغيير الموقع لاحقًا.
5. افتح **Authentication > Get started > Sign-in method**، وفعّل **Email/Password** فقط. **لا تضف أي حساب ولا أي مجموعة (collection) بيدك.**
6. افتح **Project settings > General** وانسخ **Web API Key**. إذا لم يظهر، أضف تطبيق ويب من الصفحة نفسها (بلا Hosting).
7. افتح **Project settings > Service accounts > Generate new private key**، واحفظ الملف بالاسم `key.json` في المجلد `gmp-render-test`.

ثم في PowerShell. ضع معرّف مشروعك بدل `PROJECT-ID`:

```powershell
$P = "PROJECT-ID"
$env:DMS_FIREBASE_CREDENTIALS = "$HOME\gmp-render-test\key.json"
.venv\Scripts\python integration/render_test_accounts.py check --project $P --confirm-dedicated $P
```

**النتيجة المتوقعة:** `CONFIRMED: ... has no collections and no sign-in accounts`. هذا الأمر يقرأ فقط.

**توقّف إذا:** ظهر `REFUSED` (مشروع محمي أو مستعمل، أو مفتاح لمشروع آخر) أو `NOT CONFIRMED` (تعذّرت القراءة)، أو طُلبت بطاقة.

## 2. الفهارس والقواعد

من مجلد `Backend` في GMP نفسه، وبالنافذة نفسها:

```powershell
firebase login
firebase deploy --config firebase.render-test.json --only firestore --project $P
```

**النتيجة المتوقعة:** `Deploy complete!`. ينشر الأمر ثلاثة أشياء:

- فهارس GMP الأربعة.
- فهرس collection group للحقل `patients.patientUid`. تحتاجه خدمة DMS لتجد طبيب المريض، وبدونه تفشل قراءة بيانات المريض.
- قواعد GMP التي تمنع كل تطبيق من القراءة والكتابة (deny-all).

ثم افتح **Firestore Database > Indexes** وانتظر حتى تصبح الفهارس الأربعة **Enabled**. افتح أيضًا تبويب الحقول المفردة (**Single field** أو **Automatic**)، وتأكد من وجود `patients` / `patientUid` بنطاق Collection group. قد يستغرق ذلك عدة دقائق، و"Deploy complete" لا تعني أن الفهارس جاهزة.

**ماذا تعني قواعد deny-all لخدمة DMS التجريبية؟**

- **خادم DMS يعمل كالمعتاد،** لأنه يستعمل حساب خدمة (service account)، وهذه القواعد لا تقيّده.
- **تطبيقات DMS لا تعمل مع هذا المشروع.** تطبيق المريض وتطبيق مقدم الرعاية يقرآن Firestore مباشرة، فيُرفض طلبهما. لا يمكن مثلًا تسجيل مريض من التطبيق، ولهذا ننشئ الحسابات بالسكربت في الخطوة 3.
- لذلك لا يكفي هذا المشروع لاختبار الهاتف (R38).

> **لا تشغّل `firebase deploy` من أي مجلد DMS أبدًا.** المشروع الافتراضي هناك هو `dmsa-d5604`، أي المشروع الحي بمرضى حقيقيين.

**توقّف إذا:** ظهر `REFUSED`، أو سأل الأمر عن حذف فهارس، أو بقي فهرس بحالة خطأ.

## 3. ثلاثة حسابات اصطناعية

```powershell
.venv\Scripts\python integration/render_test_accounts.py create --project $P --confirm-dedicated $P
```

يطلب السكربت كلمة مرور لكل حساب مرتين، من 12 حرفًا على الأقل. لا تظهر الكلمة أثناء الكتابة. احفظ الكلمات في مدير كلمات مرور، لأنك ستحتاجها في الخطوة 5.

| الحساب | الدور |
|---|---|
| `gmp-render-patient-1@example.com` | مريض، مرتبط بالطبيب |
| `gmp-render-patient-2@example.com` | مريض، غير مرتبط |
| `gmp-render-doctor@example.com` | طبيب المريض الأول فقط |

**النتيجة المتوقعة:** `CREATED: 2 patients and 1 doctor, linked to gmp-render-patient-1@example.com only.` وتظهر الحسابات الثلاثة في **Authentication > Users**.

**توقّف إذا:** ظهر `REFUSED`. إذا انقطع الأمر وظهر `not completed`، فيمكن تكراره كما هو مرة واحدة.

## 4. الخدمتان على Render

### 4.1 سرّان جديدان

كل أمر ينسخ سرًّا عشوائيًا إلى الحافظة ولا يعرضه. احفظ كل واحد في مدير كلمات المرور فور نسخه.

```powershell
function New-Secret { $b = New-Object byte[] 32; [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($b); ([BitConverter]::ToString($b) -replace '-','').ToLower() | Set-Clipboard }
New-Secret   # SERVICE-SECRET
```

```powershell
New-Secret   # METRICS-TOKEN
```

### 4.2 خدمة DMS أولًا

افتح `https://dashboard.render.com` ثم **New > Web Service > Public Git Repository**. **إذا طُلبت بطاقة دفع، فتوقّف.**

| الحقل | القيمة |
|---|---|
| Repository | `https://github.com/RandRabba/DMS-Backend` |
| Name | `dms-render-test` أو أي اسم متاح |
| Language | `Python 3` |
| Branch | `main` |
| Region | المنطقة نفسها للخدمتين، ولا تتغير لاحقًا |
| Root Directory | `backend` |
| Build Command | السطر الأول أدناه |
| Start Command | السطر الثاني أدناه |
| Instance Type | **Free** |
| Health Check Path | `/health` |
| Auto-Deploy (إن ظهر) | Off |
| Secret File | الاسم `gmp-firebase-key.json`، والمحتوى كل محتوى `key.json` |

```text
pip install -r requirements.txt -c https://raw.githubusercontent.com/RandRabba/GMP/7b72ba71e8041f895d2ad65965f1548063ddfd28/Backend/constraints.txt -c https://raw.githubusercontent.com/RandRabba/GMP/7b72ba71e8041f895d2ad65965f1548063ddfd28/Backend/integration/dms_constraints.txt
uvicorn app.main:app --host 0.0.0.0 --port $PORT
```

ملفا `-c` يثبّتان إصدارات الحزم التي اختُبر بها DMS في CI الخاص بـ GMP.

| متغير البيئة | القيمة | سرّي؟ |
|---|---|---|
| `PYTHON_VERSION` | `3.13.8` | لا |
| `FIREBASE_CREDENTIALS_PATH` | `/etc/secrets/gmp-firebase-key.json` | لا |
| `GMP_SERVICE_SECRET` | SERVICE-SECRET | **نعم** |
| `CORS_ORIGINS` | `[]` | لا |
| `CORS_ORIGIN_REGEX` | `^$` (لا يسمح لأي موقع) | لا |
| `PUSH_NOTIFICATIONS` | `false` | لا |
| Secret File `gmp-firebase-key.json` | المفتاح | **نعم** |

لا تضف أي متغير آخر. اترك `ANTHROPIC_API_KEY` و`USDA_FDC_API_KEY` ومتغيرات ML وكل متغير يبدأ بـ `GMP_ACCEPT` أو `GMP_NUTRITION` غير موجودة.

النشر الأول يبدأ عند إنشاء الخدمة. **تأكد في صفحة Events أن الـ commit هو `b7ad1d5`.** إذا كان غيره، فاختر **Manual Deploy > Deploy a specific commit** واكتب `b7ad1d5b7ea1d4a84821c6e10c793e42a5572df4`. إذا لم تجد هذا الخيار، فتوقّف.

ضع عنوان الخدمة من أعلى صفحتها، بلا `/` في آخره:

```powershell
$DMS = "https://DMS-ADDRESS.onrender.com"
Invoke-RestMethod "$DMS/health" -TimeoutSec 180
Invoke-RestMethod "$DMS/health/firebase" -TimeoutSec 60
```

**النتيجة المتوقعة:** `healthy` ثم `connected`.

**توقّف إذا:** فشل البناء، أو أجاب `/health/firebase` بالخطأ 503 (الخادم لا يصل إلى Firestore).

### 4.3 خدمة GMP بعدها

من جديد: **New > Web Service > Public Git Repository**.

| الحقل | القيمة |
|---|---|
| Repository | `https://github.com/RandRabba/GMP` |
| Name | `gmp-render-test` أو أي اسم متاح |
| Language | `Docker` |
| Branch | `main` |
| Region | منطقة خدمة DMS نفسها |
| Root Directory | فارغ |
| Dockerfile Path | `Backend/Dockerfile` |
| Docker Build Context Directory | `.` |
| Docker Command | فارغ |
| Instance Type | **Free** |
| Health Check Path | `/gmp/health` |
| Auto-Deploy (إن ظهر) | Off |
| Secret File | الاسم `gmp-firebase-key.json`، والمحتوى كل محتوى `key.json` |

| متغير البيئة | القيمة | سرّي؟ |
|---|---|---|
| `DMS_FIREBASE_PROJECT_ID` | معرّف المشروع الجديد | لا |
| `DMS_FIREBASE_CREDENTIALS` | `/etc/secrets/gmp-firebase-key.json` | لا |
| `DMS_SYSTEM_BACKEND_URL` | عنوان خدمة DMS، بلا `/` في آخره | لا |
| `DMS_GMP_SERVICE_SECRET` | SERVICE-SECRET، **القيمة نفسها** في خدمة DMS | **نعم** |
| `DMS_GMP_METRICS_TOKEN` | METRICS-TOKEN، وتختلف عن SERVICE-SECRET | **نعم** |
| `DMS_CORS_ORIGIN_REGEX` | `^$` | لا |
| Secret File `gmp-firebase-key.json` | المفتاح | **نعم** |

لا تضف هذه المتغيرات: `PORT`، `DMS_GMP_PRODUCTION_PROJECT_APPROVED`، `DMS_GMP_RATE_LIMITS`، `DMS_GMP_FOOD_PREFERENCES`، `FIRESTORE_EMULATOR_HOST`، وأي متغير ينتهي بـ `_PATH` أو `_SHA256`.

```powershell
$GMP = "https://GMP-ADDRESS.onrender.com"
Invoke-RestMethod "$GMP/gmp/health" -TimeoutSec 180
```

**النتيجة المتوقعة:** `status` هي `ok`، و`production_inputs_ready` هي `False`. هذا صحيح، لأنه لا يوجد كتالوج معتمد. في السجل (Logs) تظهر `"ok": true` مع بعض التحذيرات (warnings)، وهي متوقعة.

**توقّف إذا:** ظهر في السجل `GMP: not started`. اقرأ أسماء المتغيرات في `errors`. إذا ذُكر `DMS_FIREBASE_CREDENTIALS`، فالخدمة لا تستطيع قراءة ملف المفتاح. **لا تشغّلها كمستخدم root لتجاوز ذلك.**

## 5. الإيقاظ، ثم الفحص، ثم الإيقاف

الخدمة المجانية تنام بعد 15 دقيقة بلا طلبات. لذلك نفّذ 5.1 إلى 5.3 متتابعة دون توقف.

### 5.1 الإعدادات

لا تظهر كلمات المرور أثناء الكتابة. تبقى في هذه النافذة فقط.

```powershell
function Read-Hidden($text) { [Net.NetworkCredential]::new('', (Read-Host $text -AsSecureString)).Password }
$env:GMP_STAGING_URL = $GMP
$env:GMP_STAGING_FIREBASE_PROJECT = $P
$env:GMP_STAGING_PATIENT_EMAIL = "gmp-render-patient-1@example.com"
$env:GMP_STAGING_OTHER_PATIENT_EMAIL = "gmp-render-patient-2@example.com"
$env:GMP_STAGING_DOCTOR_EMAIL = "gmp-render-doctor@example.com"
$env:GMP_STAGING_FIREBASE_API_KEY = Read-Hidden "Web API Key"
$env:GMP_STAGING_METRICS_TOKEN = Read-Hidden "METRICS-TOKEN"
$env:GMP_STAGING_PATIENT_PASSWORD = Read-Hidden "Password of patient 1"
$env:GMP_STAGING_OTHER_PATIENT_PASSWORD = Read-Hidden "Password of patient 2"
$env:GMP_STAGING_DOCTOR_PASSWORD = Read-Hidden "Password of the doctor"
```

### 5.2 الإيقاظ

```powershell
Invoke-RestMethod "$DMS/health/firebase" -TimeoutSec 180
Invoke-RestMethod "$GMP/gmp/health" -TimeoutSec 180
```

**النتيجة المتوقعة:** `connected` ثم `ok`. قد يستغرق كل أمر نحو دقيقة. إذا فشل أحدهما، فكرره مرة واحدة ثم توقّف.

### 5.3 الفحص

```powershell
$REPORT = "$HOME\gmp-render-test\staging-report-$(Get-Date -Format yyyyMMdd-HHmmss).json"
.venv\Scripts\python integration/staging_check.py --synthetic-accounts-only --idle-seconds 70 --report $REPORT
"Exit status: $LASTEXITCODE"
Get-FileHash $REPORT
```

| النتيجة | معناها حسب القاعدة |
|---|---|
| `Exit status: 3`، و15 PASS، و`isolation` وحده NOT RUN | **هذه هي النتيجة المتوقعة اليوم:** 60% (المتحفظ 30%). يحتاج `isolation` إلى إصدار سريري معتمد |
| `Exit status: 0`، و16 PASS | 100%. غير ممكن اليوم بلا إصدار معتمد |
| أي FAIL، أو NOT RUN غير `isolation` | 30% إذا كانت الخدمتان تجيبان عبر https. إذا أجابت خدمة واحدة فقط، يبقى R33 عند 0% |
| `Exit status: 2` | رُفض الفحص قبل أول طلب. لا نتيجة |

اسم `isolation` لا يظهر في النافذة. يظهر هناك السطر `A patient cannot see another patient's plan or hold`، والاسم موجود في التقرير.

**لا تعدّل التقرير ولا تحذفه، حتى لو فشل.** إذا أعدت الفحص، فسيُحفظ في ملف جديد، واحتفظ بالتقارير كلها. اكتب قيمة `Hash` وتاريخ التشغيل ورقمي الـ commit للخدمتين من صفحة Events.

### 5.4 الإيقاف

1. احذف الإعدادات من النافذة:

```powershell
Remove-Item Env:GMP_STAGING_*
```

2. في Render، افتح خدمة **GMP** ثم **Settings > Suspend Web Service**. افعل الشيء نفسه لخدمة **DMS**.

```powershell
foreach ($u in "$GMP/gmp/health", "$DMS/health") { try { Invoke-RestMethod $u -TimeoutSec 30 | Out-Null; "STILL RUNNING: $u" } catch { "stopped: $u" } }
```

**النتيجة المتوقعة:** حالة الخدمتين **Suspended**، والأمر يطبع `stopped` مرتين.

**توقّف إذا:** ظهر `STILL RUNNING`. لا تنتقل إلى التنظيف قبل إيقاف الخدمتين.

## 6. التنظيف

**الترتيب مهم:** احذف الحسابات أولًا، لأن السكربت يحتاج المفتاح، ثم ألغِ المفتاح.

1. احذف الحسابات الثلاثة ووثائقها:

```powershell
.venv\Scripts\python integration/render_test_accounts.py delete --project $P --confirm-dedicated $P
```

**النتيجة المتوقعة:** `DELETED: 3 synthetic account(s)`، وصفحة **Authentication > Users** فارغة. قد يذكر السكربت مجموعات باقية، مثل `gmpServiceAssertions` و`gmp_mealplan_requests`. فيها بيانات اصطناعية فقط، وتُحذف مع حذف المشروع.

2. ألغِ المفتاح: افتح `https://console.cloud.google.com/iam-admin/serviceaccounts`، واختر **المشروع الجديد**، ثم الحساب `firebase-adminsdk-...`، ثم **Keys**، واحذف المفتاح.
3. بعد نحو خمس دقائق، تأكد أن المفتاح لم يعد يعمل:

```powershell
.venv\Scripts\python integration/render_test_accounts.py delete --project $P --confirm-dedicated $P
```

**النتيجة المتوقعة هنا:** `NOT CONFIRMED: not completed (...)`. إذا ظهر `DELETED: 0`، فالمفتاح ما زال يعمل. انتظر ثم كرر، وإذا استمر ذلك فتوقّف وراجع صفحة Keys.

4. احذف ملف المفتاح من الكمبيوتر، ولا تحذف التقرير:

```powershell
Remove-Item "$HOME\gmp-render-test\key.json"
Remove-Item Env:DMS_FIREBASE_CREDENTIALS
```

5. احذف الخدمتين من Render (**Settings > Delete Web Service**)، فتُحذف معهما الأسرار المحفوظة هناك. احذف السرّين وكلمات المرور من مدير كلمات المرور.
6. اختياري، بعد قبول التقرير: احذف مشروع Firebase من **Project settings > General > Delete project**. **اقرأ معرّف المشروع مرتين قبل التأكيد.**

## ما لا يثبته هذا الاختبار

- خطة وجبات لمريض: لا يوجد كتالوج معتمد، والرفض الواضح هو السلوك الصحيح.
- تطبيق المريض على هاتف (R38).
- مشروع الإنتاج، أو العمل المستمر، أو الحمل الكبير.
