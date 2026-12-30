import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_localizations/flutter_localizations.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:patient_interface/app_error.dart';
import 'package:patient_interface/gmp_errors.dart';
import 'package:patient_interface/gmp_meal_plan.dart';
import 'package:patient_interface/gmp_meal_plan_screen.dart';
import 'package:patient_interface/l10n.dart';
import 'package:patient_interface/theme.dart';

import 'gmp_meal_replacement_test.dart' as rep;

// SYNTHETIC test data only: the GMP Backend answers HTTP 429 (per-user rate limit) through MockClient.

http.Response json429([String? retryAfter]) => http.Response.bytes(
  utf8.encode(jsonEncode({'detail': 'Too many requests; please wait and try again'})),
  429,
  headers: {'content-type': 'application/json', 'retry-after': ?retryAfter},
);

GmpMealPlanService svc(MockClient c) =>
    GmpMealPlanService(idToken: () async => 'test-token', client: c, baseUrl: 'http://gmp.test');

void main() {
  test('Retry-After is read as whole seconds; anything else is ignored safely', () {
    expect(GmpRateLimited.parseRetryAfter('30'), const Duration(seconds: 30));
    expect(GmpRateLimited.parseRetryAfter(' 5 '), const Duration(seconds: 5));
    for (final bad in [null, '', 'soon', '-3', '0', '99999', 'Wed, 21 Oct 2027 07:28:00 GMT']) {
      expect(GmpRateLimited.parseRetryAfter(bad), isNull, reason: '$bad');
    }
  });

  test('every GMP call turns HTTP 429 into GmpRateLimited (not a generic error)', () async {
    final s = svc(MockClient((_) async => json429('12')));
    Future<void> expectLimited(Future<Object?> Function() call) async {
      try {
        await call();
        fail('expected GmpRateLimited');
      } on GmpRateLimited catch (e) {
        expect(e.retryAfter, const Duration(seconds: 12));
        expect(e.key, 'gmp_rate_limited');
      }
    }

    await expectLimited(() => s.requestPlan(requestId: 'app-1', durationDays: 7, startDate: DateTime(2027, 1, 4),
        timeZone: 'Asia/Bahrain'));
    await expectLimited(() => s.assessReplacement('mp-1', 2, 'breakfast', 'MT-T-B2'));
    await expectLimited(() => s.replacementOptions('mp-1', 2, 'breakfast'));
    await expectLimited(() => s.confirmReplacement('mp-1', 'app-2', 'ra-${'a' * 32}'));
    await expectLimited(() => s.replacementMeals('mp-1', 2, 'breakfast'));
    await expectLimited(() => s.activePlan());
  });

  test('other failures keep their existing meaning', () async {
    Future<String> keyFor(int code) async {
      try {
        await svc(MockClient((_) async => http.Response('{}', code))).activePlan();
        return 'none';
      } on AppException catch (e) {
        return e.key;
      }
    }

    expect(await keyFor(401), 'session_expired');
    expect(await keyFor(500), 'error_server');
    expect(await keyFor(400), 'error_generic');
  });

  testWidgets('a rate-limited plan request explains the wait and disables Generate', (tester) async {
    final client = MockClient((req) async {
      final p = req.url.path;
      if (p == '/gmp/meal-plans/status') {
        return rep.jsonResponse(200, {'active_plan_id': null, 'hold': null, 'doctor_evaluation_required': false});
      }
      if (p == '/gmp/meal-plans/active') return rep.jsonResponse(404, {'detail': 'none'});
      if (p == '/gmp/meal-plans/history') return rep.jsonResponse(200, {'versions': []});
      if (p == '/gmp/meal-plans/assessment') {
        return rep.jsonResponse(200, {'assessment': {'proceed': true, 'items': [], 'blocking_issues': [],
            'warnings': [], 'requirements': []}});
      }
      if (req.method == 'POST' && p == '/gmp/meal-plans') return json429('30');
      return rep.jsonResponse(404, {});
    });
    await tester.pumpWidget(MaterialApp(
      theme: buildTheme(Brightness.light),
      supportedLocales: L10n.supported,
      localizationsDelegates: GlobalMaterialLocalizations.delegates,
      home: GmpMealPlanScreen(service: svc(client), timeZone: () async => 'Asia/Bahrain',
          today: () => DateTime(2027, 1, 4)),
    ));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('gmp_duration_7')));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('gmp_generate')));
    await tester.pumpAndSettle();
    expect(find.text('Too many requests right now. Please wait 30 seconds and try again.'), findsOneWidget);
    final button = tester.widget<ButtonStyleButton>(
        find.descendant(of: find.byKey(const Key('gmp_generate')), matching: find.byWidgetPredicate(
            (w) => w is ButtonStyleButton)));
    expect(button.onPressed, isNull);                                // no repeated submission while limited
    await tester.pump(const Duration(seconds: 31));                   // the server's wait has passed
    final again = tester.widget<ButtonStyleButton>(
        find.descendant(of: find.byKey(const Key('gmp_generate')), matching: find.byWidgetPredicate(
            (w) => w is ButtonStyleButton)));
    expect(again.onPressed, isNotNull);
  });

  testWidgets('a rate-limited replacement check without Retry-After asks to wait a moment and locks the list',
      (tester) async {
    final gmp = rep.FakeGmp()..onAssess = (b) => json429();
    await rep.openReplace(tester, gmp);
    await tester.tap(find.byKey(const Key('gmp_rep_meal_MT-T-B2')));
    await tester.pumpAndSettle();
    expect(find.text('Too many requests right now. Please wait a moment and try again.'), findsOneWidget);
    final tile = tester.widget<ListTile>(find.byKey(const Key('gmp_rep_meal_MT-T-BBIG')));
    expect(tile.onTap, isNull);                                       // locked during the default pause
    await tester.pump(const Duration(seconds: 11));
    expect(tester.widget<ListTile>(find.byKey(const Key('gmp_rep_meal_MT-T-BBIG'))).onTap, isNotNull);
  });

  testWidgets('the rate-limit message is shown in Arabic', (tester) async {
    final gmp = rep.FakeGmp()..onAssess = (b) => json429('7');
    await rep.openReplace(tester, gmp, locale: const Locale('ar'));
    await tester.tap(find.byKey(const Key('gmp_rep_meal_MT-T-B2')));
    await tester.pumpAndSettle();
    expect(find.textContaining('7 ثانية'), findsOneWidget);
    await tester.pump(const Duration(seconds: 8));
  });

  test('the pause ends at the server time, or after 10 s without one; other errors never pause', () {
    final now = DateTime(2027, 1, 4, 8);
    expect(gmpBlockedUntil(GmpRateLimited(const Duration(seconds: 42)), now), now.add(const Duration(seconds: 42)));
    expect(gmpBlockedUntil(GmpRateLimited(null), now), now.add(const Duration(seconds: 10)));
    expect(gmpBlockedUntil(const AppException('error_server'), now), isNull);
  });

  testWidgets('the wait message is a live region, and closing the screen while paused leaves no pending timer', (tester) async {
    final gmp = rep.FakeGmp()..onAssess = (b) => json429('60');
    await rep.openReplace(tester, gmp);
    await tester.tap(find.byKey(const Key('gmp_rep_meal_MT-T-B2')));
    await tester.pumpAndSettle();
    final handle = tester.ensureSemantics();
    expect(tester.getSemantics(find.byKey(const Key('gmp_rep_message'))), isSemantics(isLiveRegion: true));
    handle.dispose();
    expect(tester.widget<ListTile>(find.byKey(const Key('gmp_rep_meal_MT-T-BBIG'))).onTap, isNull);
    await tester.pumpWidget(const SizedBox());                         // leave while still paused (60 s)
    await tester.pump(const Duration(seconds: 61));                    // no setState-after-dispose, no timer left
    expect(tester.takeException(), isNull);
  });
}
