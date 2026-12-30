import 'package:flutter/widgets.dart';

import 'app_error.dart';
import 'gmp_meal_plan.dart';
import 'l10n.dart';

/// The patient-facing text of a GMP error. A rate limit says how long to wait when the server said so.
String gmpErrorText(BuildContext context, AppException e) {
  if (e is GmpRateLimited) {
    final wait = e.retryAfter;
    return wait == null
        ? context.tr('gmp_rate_limited_wait')
        : context.tr('gmp_rate_limited', {'s': wait.inSeconds});
  }
  return context.tr(e.key);
}

/// When a rate limit ends (null = not limited). Without a server value a short default pause prevents re-sending.
DateTime? gmpBlockedUntil(AppException e, DateTime now) {
  if (e is! GmpRateLimited) return null;
  return now.add(e.retryAfter ?? const Duration(seconds: 10));
}
