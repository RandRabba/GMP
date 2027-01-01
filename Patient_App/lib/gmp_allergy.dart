import 'package:flutter/material.dart';

import 'common.dart';
import 'gmp_meal_plan.dart';
import 'theme.dart';

// What the patient reads about allergies next to a meal plan. DRAFT texts: a doctor has to review them, and also that
// the meals are hidden after a change (Patient_App/README.md in the GMP repository).
//
// The GMP Backend compares the allergy information; the app only shows its answer and never judges a food.

/// The notice, which cannot be closed, and above it a warning unless the backend confirmed that nothing changed.
/// Goes above a plan and above the meals offered as a replacement.
class GmpAllergyNotice extends StatelessWidget {
  const GmpAllergyNotice(this.check, {super.key});
  final GmpAllergyCheck check;

  @override
  Widget build(BuildContext context) {
    final error = Theme.of(context).colorScheme.error;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        switch (check) {
          GmpAllergyCheck.unchanged => const SizedBox.shrink(),
          GmpAllergyCheck.changed => _card(context, 'changed', Icons.error_rounded, error, announce: true),
          GmpAllergyCheck.notChecked => _card(context, 'not_checked', Icons.warning_rounded, error, announce: true),
        },
        _card(context, 'notice', Icons.info_rounded, Theme.of(context).colorScheme.primary),
      ],
    );
  }

  Widget _card(BuildContext context, String text, IconData icon, Color color, {bool announce = false}) => Semantics(
    container: true,
    liveRegion: announce, // screen readers announce a warning as it appears
    child: AppCard(
      key: Key('gmp_allergy_$text'),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Icon(icon, color: color),
          const SizedBox(width: Gap.sm),
          Expanded(child: Text(gmpAllergyText(context, text))),
        ],
      ),
    ),
  );
}

/// The texts of this function. They are kept here and not in l10n.dart, which is a shared file of the DMS app.
String gmpAllergyText(BuildContext context, String key) {
  final (en, ar) = gmpAllergyTexts[key]!;
  return Localizations.localeOf(context).languageCode == 'ar' ? ar : en;
}

@visibleForTesting
const gmpAllergyTexts = <String, (String, String)>{
  'notice': (
    'This plan uses only the allergy information that was recorded in your account when the plan was made. If you have '
        'an allergy that was not recorded then, do not follow this plan. Update your information, speak to your '
        'doctor, and make a new plan. Always check the ingredients of each meal.',
    'تعتمد هذه الخطة فقط على معلومات الحساسية التي كانت مسجلة في حسابك عند إنشائها. إذا كانت لديك حساسية لم تكن مسجلة '
        'حينها، فلا تتبع هذه الخطة. حدّث معلوماتك، واستشر طبيبك، وأنشئ خطة جديدة. راجع مكونات كل وجبة دائمًا.',
  ),
  'changed': (
    'Your allergy information has changed since this plan was made. Do not follow this plan. Speak to your doctor, then '
        'make a new plan.',
    'تغيّرت معلومات الحساسية لديك بعد إنشاء هذه الخطة. لا تتبع هذه الخطة. استشر طبيبك، ثم أنشئ خطة جديدة.',
  ),
  'not_checked': (
    'We could not check whether your allergy information has changed since this plan was made. If it has changed, do not '
        'follow this plan.',
    'تعذّر التحقق مما إذا كانت معلومات الحساسية لديك قد تغيّرت بعد إنشاء هذه الخطة. إذا تغيّرت، فلا تتبع هذه الخطة.',
  ),
  'missing': (
    "Your allergy information is missing or is waiting for your doctor's review. Please check it in the app and speak "
        'to your doctor.',
    'معلومات الحساسية لديك ناقصة أو بانتظار مراجعة طبيبك. يرجى التحقق منها في التطبيق واستشارة طبيبك.',
  ),
};
