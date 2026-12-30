// OPT-IN: the app's REAL screens and clients when the REAL GMP Backend limits a patient's requests (HTTP 429). Started by
// run_dms_integration.py --patient-app, which gives this file a GMP server of its own: DMS_GMP_RATE_LIMITS is not set there,
// so the default limits apply (the servers of the other tests run without limits). Needs GMP_LIMITS_E2E_URL.
//
// Nothing is simulated between the screen and the server: [Recorder] only notes what the real network answered. The limits
// are not shortened, so each test waits for the server's real 60-second window. If a slow computer needs most of that window
// just to use up the limit, the attempt proves nothing: the test waits for a new window and tries again, three times at most.
//
// This file does not use the app's GmpRateLimited class, so it also compiles with an older app and shows what is wrong there.
// Flutter widget tests with synthetic patients: no phone, no hosted server, no real Firebase sign-in.
import 'dart:io';

import 'package:flutter/material.dart';
import 'package:flutter_localizations/flutter_localizations.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:patient_interface/gmp_meal_plan.dart';
import 'package:patient_interface/gmp_meal_plan_screen.dart';
import 'package:patient_interface/l10n.dart';
import 'package:patient_interface/theme.dart';

final String? gmp = Platform.environment['GMP_LIMITS_E2E_URL'];
const zone = 'Asia/Bahrain';
const window = Duration(seconds: 60), assessLimit = 30, generateLimit = 10; // rate_limit.py DEFAULTS, per patient
const enoughLeft = 15; // seconds of waiting that must remain to check the locked screen reliably

/// Today in [zone] (UTC+3 all year), whatever the computer's own date is.
DateTime zoneToday() => DateTime.now().toUtc().add(const Duration(hours: 3));

/// The real HTTP client. It passes everything on unchanged and notes the answers to the requests that count.
class Recorder extends http.BaseClient {
  Recorder(this.counts);
  final bool Function(http.BaseRequest) counts;
  final http.Client _real = http.Client();
  final List<({int status, String? retryAfter})> answers = [];
  int sent = 0;

  @override
  Future<http.StreamedResponse> send(http.BaseRequest request) async {
    if (!counts(request)) return _real.send(request);
    sent++;
    final res = await _real.send(request);
    answers.add((status: res.statusCode, retryAfter: res.headers['retry-after']));
    return res;
  }

  @override
  void close() {} // the screen closes its client when it is left; the test still needs it
}

GmpMealPlanService service(String uid, http.Client client) =>
    GmpMealPlanService(idToken: () async => 'it-$uid', client: client, baseUrl: gmp);

Finder k(String key) => find.byKey(Key(key));
final Finder meals = find.byWidgetPredicate(
    (w) => w is ListTile && w.key is ValueKey<String> && (w.key! as ValueKey<String>).value.startsWith('gmp_rep_meal_'));

extension on WidgetTester {
  Future<T> real<T>(Future<T> Function() work) async => (await runAsync(work)) as T;

  /// The screen's timers follow the real clock, because the server's window is real time.
  Future<void> turn() async {
    final passed = Stopwatch()..start();
    await runAsync(() => Future<void>.delayed(const Duration(milliseconds: 100)));
    await pump(passed.elapsed);
  }

  Future<void> until(bool Function() done, String what, {Duration atMost = const Duration(seconds: 50)}) async {
    final passed = Stopwatch()..start();
    while (!done()) {
      if (passed.elapsed > atMost) fail('not reached within ${atMost.inSeconds} s: $what');
      await turn();
    }
  }

  Future<void> see(Finder f) async {
    await until(() => f.evaluate().isNotEmpty, '$f');
    for (var i = 0; i < 5; i++) {
      await turn(); // page transitions
    }
  }

  Future<void> tapOn(Finder f) async {
    await see(f);
    await ensureVisible(f.first);
    await tap(f.first);
    await pump();
  }

  Future<void> show(GmpMealPlanService s) async {
    view.physicalSize = const Size(500, 6000);
    view.devicePixelRatio = 1;
    addTearDown(view.reset);
    await pumpWidget(MaterialApp(
      key: UniqueKey(),
      theme: buildTheme(Brightness.light),
      locale: const Locale('en'),
      supportedLocales: L10n.supported,
      localizationsDelegates: GlobalMaterialLocalizations.delegates,
      home: GmpMealPlanScreen(service: s, timeZone: () async => zone, today: zoneToday),
    ));
  }

  Future<void> leave() async {
    await pumpWidget(const SizedBox());
    await pump(const Duration(minutes: 2)); // the clients' request timers expire
  }

  /// Uses up a limit of [limit] requests, sends one more with [oneMore] on the screen, and checks that only this one is
  /// refused. [prepare] opens the screen, uses the limit and says how many requests the screen itself sent.
  /// -> the seconds of the server's Retry-After.
  Future<int> reachLimit(Recorder net, int limit, Future<void> Function() prepare, Finder oneMore) async {
    for (var attempt = 1; attempt <= 3; attempt++) {
      net.answers.clear();
      net.sent = 0;
      final passed = Stopwatch()..start(); // starts before the server's window does
      await prepare();
      expect(net.answers.map((a) => a.status), hasLength(limit), reason: 'the test must use exactly the limit');
      await tapOn(oneMore);
      await until(() => net.answers.length > limit, 'an answer to request ${limit + 1}');
      final took = passed.elapsed, last = net.answers.last, wait = int.tryParse(last.retryAfter ?? '');
      final early = net.answers.take(limit).map((a) => a.status);
      debugPrint('attempt $attempt: $limit requests answered ${early.toSet()}, request ${limit + 1} answered ${last.status}, '
          'Retry-After ${last.retryAfter}, after ${(took.inMilliseconds / 1000).toStringAsFixed(1)} s');
      expect(early, everyElement(anyOf(200, 201)), reason: 'requests up to the limit are accepted');
      if (last.status != 429) {
        expect(took, greaterThanOrEqualTo(window), reason: 'request ${limit + 1} within one window must be refused');
      } else {
        expect(wait, isNotNull, reason: 'the refusal must state Retry-After in seconds');
        expect(wait, inInclusiveRange(1, window.inSeconds + 1));
        if (wait! >= enoughLeft) return wait;
      }
      debugPrint('this computer needed most of the window; waiting for a new one');
      await leave();
      await real(() => Future<void>.delayed(window + const Duration(seconds: 2)));
    }
    fail('this computer is too slow: three attempts used most of the 60-second window');
  }

  /// The message with the server's seconds, then the lock, until the server's wait has really passed.
  Future<void> waitOut(Recorder net, int wait, Finder message, Finder lockedControl, bool Function() locked) async {
    final passed = Stopwatch()..start();
    await until(() => message.evaluate().isNotEmpty, 'a message about the refused request');
    expect(widget<Text>(message).data, 'Too many requests right now. Please wait $wait seconds and try again.');
    expect(locked(), isTrue, reason: 'locked while the limit lasts');
    final before = net.sent;
    await tap(lockedControl.first, warnIfMissed: false);
    await turn();
    expect(net.sent, before, reason: 'a tap on a locked button sends nothing');
    await until(() => !locked(), 'the buttons work again', atMost: Duration(seconds: wait + 30));
    expect(passed.elapsed.inSeconds, greaterThanOrEqualTo(wait - 3), reason: 'locked for the whole wait');
    debugPrint('unlocked after ${passed.elapsed.inSeconds} s (server: $wait s)');
  }
}

void main() {
  if (gmp == null) {
    test('GMP rate limits, live (set GMP_LIMITS_E2E_URL to run)', () {}, skip: 'GMP_LIMITS_E2E_URL is not set');
    return;
  }
  setUpAll(() => HttpOverrides.global = null); // the real network, to the LOCAL test instance only
  tearDown(() => HttpOverrides.global = null);
  const long = Timeout(Duration(minutes: 9));

  testWidgets('meal replacement: check 31 in a minute is refused, explained and possible again after the wait', (t) async {
    const uid = 'ui-past', slot = 'lunch';
    final net = Recorder((r) => r.url.path.endsWith('/replacements/assess') || r.url.path.endsWith('/replacements/options'));
    final app = service(uid, net);
    final made = await t.real(() => app.requestPlan(
        requestId: newGmpRequestId(), durationDays: 7, startDate: zoneToday(), timeZone: zone));
    final plan = (made as GmpGenerated).plan;
    final other = (await t.real(() => app.replacementMeals(plan.planId, 1, slot))).firstWhere((m) => !m.current);

    final wait = await t.reachLimit(net, assessLimit, () async {
      await t.show(app);
      await t.tapOn(k('gmp_replace_$slot')); // the screen asks for suggestions: the first request that counts
      await t.see(meals);
      await t.real(() async {
        while (net.answers.length < assessLimit) {
          await app.assessReplacement(plan.planId, 1, slot, other.templateId);
        }
      });
    }, meals);
    await t.waitOut(net, wait, k('gmp_rep_message'), meals, () => t.widgetList<ListTile>(meals).every((m) => m.onTap == null));

    await t.tapOn(meals);
    await t.see(k('gmp_rep_name')); // the checked meal
    expect(net.answers.last.status, 200);
    expect(net.answers, hasLength(assessLimit + 2));
    expect(k('gmp_rep_message'), findsNothing);
    await t.leave();
  }, timeout: long);

  testWidgets('plan request: number 11 in a minute is refused, explained and possible again after the wait', (t) async {
    const uid = 'ui-down';
    final net = Recorder((r) => r.method == 'POST' && r.url.path.endsWith('/gmp/meal-plans'));
    final app = service(uid, net);
    final button = find.descendant(of: k('gmp_generate'), matching: find.byWidgetPredicate((w) => w is ButtonStyleButton));

    final wait = await t.reachLimit(net, generateLimit, () async {
      await t.real(() async {
        final id = newGmpRequestId(); // the same request repeated, as after a lost answer: each one counts
        while (net.answers.length < generateLimit) {
          expect(await app.requestPlan(requestId: id, durationDays: 7, startDate: zoneToday(), timeZone: zone),
              isA<GmpGenerated>());
        }
      });
      await t.show(app);
      await t.tapOn(k('gmp_duration_7'));
      await t.see(k('gmp_assessment_ok'));
    }, button);
    final before = (await t.real(app.activePlan))!.planId;
    await t.waitOut(net, wait, k('gmp_error'), button, () => t.widget<ButtonStyleButton>(button).onPressed == null);

    await t.tapOn(button);
    await t.until(() => net.answers.length == generateLimit + 2, 'an answer to the new request');
    expect(net.answers.last.status, anyOf(200, 201));
    await t.until(() => k('gmp_error').evaluate().isEmpty, 'the message disappears');
    expect((await t.real(app.activePlan))!.planId, isNot(before)); // a new plan was really made
    await t.leave();
  }, timeout: long);
}
