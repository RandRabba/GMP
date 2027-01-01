import 'dart:async';
import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_localizations/flutter_localizations.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:patient_interface/gmp_allergy.dart';
import 'package:patient_interface/gmp_food_preferences.dart';
import 'package:patient_interface/gmp_meal_plan.dart';
import 'package:patient_interface/gmp_meal_plan_screen.dart';
import 'package:patient_interface/gmp_meal_replacement_screen.dart';
import 'package:patient_interface/l10n.dart';
import 'package:patient_interface/theme.dart';

// The allergy notice and the three answers of the GMP Backend about it. SYNTHETIC data, no real backend.

http.Response answer(Object body, [int status = 200]) => http.Response.bytes(utf8.encode(jsonEncode(body)), status);

Map<String, Object?> value(double v) => {'lower': v, 'upper': v, 'exact': true};

Map<String, Object?> plan(String id) => {
  'plan_id': id,
  'duration_days': 7,
  'start_date': '2027-01-04',
  'end_date': '2027-01-10',
  'foods': {'synthetic_test:EGG': {'name_en': 'Test egg', 'name_ar': 'بيض تجريبي'}},
  'days': [
    for (var i = 1; i <= 7; i++)
      {
        'day_index': i,
        'date': '2027-01-${'${3 + i}'.padLeft(2, '0')}',
        'totals': {'energy_kcal': value(500), 'carbohydrate_g': value(50)},
        'slots': [
          {
            'slot_id': 'breakfast',
            'meal_type': 'breakfast',
            'meal': {
              'origin': 'new',
              'totals': {'energy_kcal': value(500), 'carbohydrate_g': value(50)},
              'items': [
                {'food_ref': 'synthetic_test:EGG', 'amount': 100.0, 'unit': 'g', 'portion_origin': 'template'},
              ],
            },
          },
        ],
      },
  ],
  'validation': {'passed': true},
};

const missing = Object(); // the answer has no allergy_check at all

class FakeGmp {
  FakeGmp([this.check = 'unchanged']);
  Object? check; // allergy_check of the active plan
  String active = 'mp-1';
  bool down = false;
  int asked = 0;
  Object? generated, replaced;
  bool refuseReplacement = false; // as the backend answers after a change of the allergies
  Completer<void>? historyWaits;
  Map<String, Object?>? refusal;

  Map<String, Object?> _with(Map<String, Object?> body, Object? check) =>
      {...body, if (!identical(check, missing)) 'allergy_check': check};

  late final client = MockClient((req) async {
    final p = req.url.path;
    if (p == '/gmp/meal-plans/status') {
      return answer({'active_plan_id': active, 'hold': null, 'doctor_evaluation_required': false});
    }
    if (p == '/gmp/meal-plans/active') {
      asked++;
      return down ? answer({}, 503) : answer(_with({'plan': plan(active)}, check));
    }
    if (p == '/gmp/meal-plans/history') {
      await historyWaits?.future;
      return answer({'versions': []});
    }
    if (p == '/gmp/meal-plans/assessment') {
      return answer({'assessment': {'proceed': true}});
    }
    if (p == '/gmp/meal-plans' && req.method == 'POST') {
      return refusal != null
          ? answer({'status': 'refused', 'refusal': refusal})
          : answer(_with({'status': 'generated', 'plan': plan('mp-2')}, generated), 201);
    }
    if (p.endsWith('/replacements/meals')) return answer({'meals': []});
    if (p.endsWith('/replacements/options')) return answer({'chosen': null, 'alternatives': [suitable]});
    if (p.endsWith('/replacements')) {
      if (refuseReplacement) {
        return answer({'status': 'refused', 'refusal': {'reasons': [{'code': 'assessment_invalid'}]}, 'assessment': null});
      }
      return answer(_with({'status': 'replaced', 'plan': plan('mp-3')}, replaced), 201);
    }
    return answer({}, 404);
  });

  late final service = GmpMealPlanService(idToken: () async => 'test-token', client: client, baseUrl: 'http://gmp.test');
}

final suitable = {
  'assessment_id': 'ra-1',
  'assessment': {
    'status': 'suitable', 'day_index': 1, 'slot_id': 'breakfast',
    'template': {'template_id': 'MT-T-B2'}, 'template_name_en': 'Other breakfast',
  },
};

GmpFoodPreferencesService preferences() => GmpFoodPreferencesService(
  idToken: () async => 'test-token',
  client: MockClient((_) async => answer({'liked': [], 'disliked': [], 'foods': []})),
  baseUrl: 'http://gmp.test',
);

Widget host(Widget home, String language, [double scale = 1]) => MaterialApp(
  theme: buildTheme(Brightness.light),
  locale: Locale(language),
  supportedLocales: L10n.supported,
  localizationsDelegates: GlobalMaterialLocalizations.delegates,
  builder: (context, child) => MediaQuery(
    data: MediaQuery.of(context).copyWith(textScaler: TextScaler.linear(scale)), child: child!),
  home: home,
);

const size = Size(1200, 6000);

Future<void> open(WidgetTester t, Widget home, {String language = 'en', Size size = size, double scale = 1}) async {
  t.view.physicalSize = size;
  t.view.devicePixelRatio = 1;
  addTearDown(t.view.reset);
  await t.pumpWidget(host(home, language, scale));
  await t.pumpAndSettle();
}

Widget planScreen(FakeGmp gmp) => GmpMealPlanScreen(
  service: gmp.service, preferences: preferences(), timeZone: () async => 'Asia/Bahrain', today: () => DateTime(2027, 1, 4));

const meal = GmpMeal(slotId: 'breakfast', mealType: 'breakfast', origin: 'new', items: [], totals: {});

Widget replacementScreen(FakeGmp gmp, GmpAllergyCheck check) =>
    GmpMealReplacementScreen(service: gmp.service, planId: 'mp-1', dayIndex: 1, meal: meal, allergyCheck: check);

Finder k(String key) => find.byKey(Key(key));
final notice = k('gmp_allergy_notice'), changed = k('gmp_allergy_changed'), notChecked = k('gmp_allergy_not_checked');
String text(String key, String language) => language == 'ar' ? gmpAllergyTexts[key]!.$2 : gmpAllergyTexts[key]!.$1;

void mealsAre(Matcher shown) {
  for (final f in [k('gmp_plan'), k('gmp_day_0'), k('gmp_meal_breakfast'), k('gmp_replace_breakfast'), k('gmp_day_total')]) {
    expect(f, shown);
  }
}

void main() {
  test('the approved texts, word for word', () {
    expect(gmpAllergyTexts, {
      'notice': (
        'This plan uses only the allergy information that was recorded in your account when the plan was made. If you have an allergy that was not recorded then, do not follow this plan. Update your information, speak to your doctor, and make a new plan. Always check the ingredients of each meal.',
        'تعتمد هذه الخطة فقط على معلومات الحساسية التي كانت مسجلة في حسابك عند إنشائها. إذا كانت لديك حساسية لم تكن مسجلة حينها، فلا تتبع هذه الخطة. حدّث معلوماتك، واستشر طبيبك، وأنشئ خطة جديدة. راجع مكونات كل وجبة دائمًا.',
      ),
      'changed': (
        'Your allergy information has changed since this plan was made. Do not follow this plan. Speak to your doctor, then make a new plan.',
        'تغيّرت معلومات الحساسية لديك بعد إنشاء هذه الخطة. لا تتبع هذه الخطة. استشر طبيبك، ثم أنشئ خطة جديدة.',
      ),
      'not_checked': (
        'We could not check whether your allergy information has changed since this plan was made. If it has changed, do not follow this plan.',
        'تعذّر التحقق مما إذا كانت معلومات الحساسية لديك قد تغيّرت بعد إنشاء هذه الخطة. إذا تغيّرت، فلا تتبع هذه الخطة.',
      ),
      'missing': (
        "Your allergy information is missing or is waiting for your doctor's review. Please check it in the app and speak to your doctor.",
        'معلومات الحساسية لديك ناقصة أو بانتظار مراجعة طبيبك. يرجى التحقق منها في التطبيق واستشارة طبيبك.',
      ),
    });
  });

  for (final language in ['en', 'ar']) {
    group('plan screen, $language:', () {
      testWidgets('unchanged: the notice above the whole plan, and no warning', (t) async {
        await open(t, planScreen(FakeGmp()), language: language);
        expect(find.descendant(of: notice, matching: find.text(text('notice', language))), findsOneWidget);
        expect(changed, findsNothing);
        expect(notChecked, findsNothing);
        mealsAre(findsOneWidget);
        expect(t.getBottomLeft(notice).dy, lessThanOrEqualTo(t.getTopLeft(k('gmp_plan')).dy));
        expect(find.descendant(of: notice, matching: find.byWidgetPredicate((w) => w is ButtonStyleButton || w is IconButton)),
            findsNothing); // nothing to close it with
      });

      testWidgets('changed: no meals and nothing to replace', (t) async {
        await open(t, planScreen(FakeGmp('changed')), language: language);
        expect(find.text(text('changed', language)), findsOneWidget);
        expect(find.text(text('notice', language)), findsOneWidget);
        expect(notChecked, findsNothing);
        mealsAre(findsNothing);
        expect(find.textContaining(language == 'ar' ? 'بيض تجريبي' : 'Test egg'), findsNothing);
        expect(k('gmp_generate'), findsOneWidget); // a new plan can be made
      });

      for (final (name, answer) in [('not_checked', 'not_checked'), ('a missing field', missing),
          ('an unknown answer', 'perhaps'), ('null', null), ('a wrong type', true)]) {
        testWidgets('$name: the plan with the warning', (t) async {
          await open(t, planScreen(FakeGmp(answer)), language: language);
          expect(find.text(text('not_checked', language)), findsOneWidget);
          expect(find.text(text('notice', language)), findsOneWidget);
          expect(changed, findsNothing);
          mealsAre(findsOneWidget);
        });
      }

      testWidgets('a refusal because of the allergy information says so, and only once', (t) async {
        final gmp = FakeGmp()
          ..refusal = {
            'stage': 'eligibility',
            'reasons': [{'code': 'allergy_information_missing', 'detail': 'TECHNICAL'}],
            'missing_information': [{'field': 'allergies', 'effect': 'TECHNICAL'}],
          };
        await open(t, planScreen(gmp), language: language);
        await t.tap(k('gmp_duration_7'));
        await t.pumpAndSettle();
        await t.tap(k('gmp_generate'));
        await t.pumpAndSettle();
        expect(find.descendant(of: k('gmp_refusal'), matching: find.text('• ${text('missing', language)}')), findsOneWidget);
        expect(find.descendant(of: k('gmp_refusal'), matching: find.textContaining('•')), findsOneWidget);
        expect(find.textContaining('TECHNICAL'), findsNothing);
      });
    });

    group('replacement screen, $language:', () {
      testWidgets('unchanged and not checked: the notice stays above the meals and above a result', (t) async {
        for (final check in [GmpAllergyCheck.unchanged, GmpAllergyCheck.notChecked]) {
          await t.pumpWidget(const SizedBox());
          await open(t, replacementScreen(FakeGmp(), check), language: language);
          final offered = k('gmp_rep_suggested_MT-T-B2');
          expect(t.getBottomLeft(notice).dy, lessThan(t.getTopLeft(offered).dy));
          expect(find.text(text('not_checked', language)), check == GmpAllergyCheck.unchanged ? findsNothing : findsOneWidget);
          await t.tap(offered);
          await t.pumpAndSettle();
          expect(k('gmp_rep_confirm'), findsOneWidget);
          expect(find.text(text('notice', language)), findsOneWidget);
        }
      });

      testWidgets('changed: no meal is offered', (t) async {
        await open(t, replacementScreen(FakeGmp(), GmpAllergyCheck.changed), language: language);
        expect(find.text(text('changed', language)), findsOneWidget);
        expect(find.text(text('notice', language)), findsOneWidget);
        expect(find.byType(ListTile), findsNothing);
        expect(k('gmp_rep_confirm'), findsNothing);
      });
    });

    for (final check in ['unchanged', 'changed', 'not_checked']) {
      testWidgets('$check, $language: small screen with very large text', (t) async {
        await open(t, planScreen(FakeGmp(check)), language: language, size: const Size(320, 480), scale: 2);
        final list = find.byType(Scrollable).first;
        if (check != 'unchanged') await t.scrollUntilVisible(k('gmp_allergy_$check'), 100, scrollable: list);
        await t.scrollUntilVisible(notice, 100, scrollable: list);
        expect(find.text(text('notice', language)), findsOneWidget);
        expect(t.takeException(), isNull); // nothing overflows

        await t.pumpWidget(const SizedBox());
        await open(t, replacementScreen(FakeGmp(), GmpAllergyCheck.parse(check)),
            language: language, size: const Size(320, 480), scale: 2);
        await t.scrollUntilVisible(notice, 100, scrollable: find.byType(Scrollable).first);
        expect(t.takeException(), isNull);
      });
    }

    testWidgets('screen reader, $language: every text is read as a whole; only the warnings are announced', (t) async {
      final semantics = t.ensureSemantics();
      for (final check in ['changed', 'not_checked']) {
        await t.pumpWidget(const SizedBox());
        await open(t, planScreen(FakeGmp(check)), language: language);
        expect(t.getSemantics(find.text(text(check, language))),
            isSemantics(label: text(check, language), isLiveRegion: true));
        expect(t.getSemantics(find.text(text('notice', language))),
            isSemantics(label: text('notice', language), isLiveRegion: false));
      }
      semantics.dispose();
    });
  }

  testWidgets('the other refusals keep the general message', (t) async {
    final gmp = FakeGmp()
      ..refusal = {
        'stage': 'search',
        'reasons': [{'code': 'no_valid_day'}, {'code': 'no_candidate_for_slot'}],
      };
    await open(t, planScreen(gmp));
    await t.tap(k('gmp_duration_7'));
    await t.pumpAndSettle();
    await t.tap(k('gmp_generate'));
    await t.pumpAndSettle();
    expect(find.descendant(of: k('gmp_refusal'), matching: find.textContaining('•')), findsOneWidget);
    expect(find.descendant(of: k('gmp_refusal'), matching: find.textContaining('llerg')), findsNothing);
  });

  testWidgets('a replacement that is stopped by the allergy information says so', (t) async {
    late List<String> said;
    await open(t, Builder(builder: (context) {
      said = reasonMessages(context, const [GmpReplacementReason('patient_allergy_information_missing', null, null, null, [], null)]);
      return const SizedBox();
    }));
    expect(said, [text('missing', 'en')]);
  });

  testWidgets('a new plan and a replaced meal bring their own answer', (t) async {
    final gmp = FakeGmp('changed')
      ..generated = 'unchanged'
      ..replaced = 'changed';
    await open(t, planScreen(gmp));
    mealsAre(findsNothing);
    await t.tap(k('gmp_duration_7'));
    await t.pumpAndSettle();
    await t.tap(k('gmp_generate'));
    await t.pumpAndSettle();
    expect(changed, findsNothing);
    mealsAre(findsOneWidget);
    await t.tap(k('gmp_replace_breakfast'));
    await t.pumpAndSettle();
    await t.tap(k('gmp_rep_suggested_MT-T-B2'));
    await t.pumpAndSettle();
    await t.tap(k('gmp_rep_confirm'));
    await t.pumpAndSettle();
    expect(changed, findsOneWidget);
    mealsAre(findsNothing);
  });

  group('the app comes back from the background', () {
    void leaveAndReturn(WidgetTester t, void Function() meanwhile) {
      for (final s in [AppLifecycleState.inactive, AppLifecycleState.hidden, AppLifecycleState.paused]) {
        t.binding.handleAppLifecycleStateChanged(s);
      }
      meanwhile();
      for (final s in [AppLifecycleState.hidden, AppLifecycleState.inactive, AppLifecycleState.resumed]) {
        t.binding.handleAppLifecycleStateChanged(s);
      }
    }

    testWidgets('the allergies changed meanwhile: the meals are hidden', (t) async {
      final gmp = FakeGmp();
      await open(t, planScreen(gmp));
      mealsAre(findsOneWidget);
      leaveAndReturn(t, () => gmp.check = 'changed');
      await t.pumpAndSettle();
      expect(gmp.asked, 2);
      expect(changed, findsOneWidget);
      mealsAre(findsNothing);
    });

    testWidgets('nothing changed: the plan without a warning', (t) async {
      final gmp = FakeGmp();
      await open(t, planScreen(gmp));
      leaveAndReturn(t, () {});
      await t.pumpAndSettle();
      expect(gmp.asked, 2);
      expect(notChecked, findsNothing);
      mealsAre(findsOneWidget);
    });

    testWidgets('without a connection: the warning', (t) async {
      final gmp = FakeGmp();
      await open(t, planScreen(gmp));
      leaveAndReturn(t, () => gmp.down = true);
      await t.pumpAndSettle();
      expect(notChecked, findsOneWidget);
      mealsAre(findsOneWidget);
    });

    testWidgets('a change that is already known stays shown without a connection', (t) async {
      final gmp = FakeGmp('changed');
      await open(t, planScreen(gmp));
      leaveAndReturn(t, () => gmp.down = true);
      await t.pumpAndSettle();
      expect(changed, findsOneWidget);
      expect(notChecked, findsNothing);
      mealsAre(findsNothing);
    });

    testWidgets('while the plan is still loading: its older answer is checked again', (t) async {
      final gmp = FakeGmp()..historyWaits = Completer<void>();
      await t.pumpWidget(host(planScreen(gmp), 'en'));
      for (var i = 0; i < 10; i++) {
        await t.pump();
      }
      expect(gmp.asked, 1); // "unchanged" was answered before the app left
      leaveAndReturn(t, () => gmp.check = 'changed');
      gmp.historyWaits!.complete();
      await t.pumpAndSettle();
      expect(gmp.asked, 2);
      expect(changed, findsOneWidget);
      mealsAre(findsNothing);
    });

    testWidgets('on the replacement screen: the backend refuses the meal, and the plan behind it is hidden', (t) async {
      final gmp = FakeGmp();
      await open(t, planScreen(gmp));
      await t.tap(k('gmp_replace_breakfast'));
      await t.pumpAndSettle();
      await t.tap(k('gmp_rep_suggested_MT-T-B2'));
      await t.pumpAndSettle();
      leaveAndReturn(t, () => gmp
        ..check = 'changed'
        ..refuseReplacement = true);
      await t.pumpAndSettle();
      await t.tap(k('gmp_rep_confirm'));
      await t.pumpAndSettle();
      expect(k('gmp_rep_message'), findsOneWidget);
      expect(k('gmp_rep_confirm'), findsNothing);
      expect(k('gmp_meal_replaced'), findsNothing);
      await t.pageBack();
      await t.pumpAndSettle();
      expect(changed, findsOneWidget);
      mealsAre(findsNothing);
    });

    testWidgets('after the screen is closed nothing is asked any more', (t) async {
      final gmp = FakeGmp();
      await open(t, planScreen(gmp));
      await t.pumpWidget(const SizedBox());
      leaveAndReturn(t, () {});
      await t.pump();
      expect(gmp.asked, 1);
    });
  });

  group('the patient comes back to the plan', () {
    Future<void> visitAnotherScreen(WidgetTester t, void Function() meanwhile, {String entry = 'gmp_food_preferences'}) async {
      await t.ensureVisible(k(entry));
      await t.tap(k(entry));
      await t.pumpAndSettle();
      meanwhile();
      t.state<NavigatorState>(find.byType(Navigator).first).pop();
      await t.pumpAndSettle();
    }

    for (final entry in ['gmp_food_preferences', 'gmp_replace_breakfast']) {
      testWidgets('from $entry: the allergies are checked again', (t) async {
        final gmp = FakeGmp();
        await open(t, planScreen(gmp));
        expect(gmp.asked, 1);
        await visitAnotherScreen(t, () => gmp.check = 'changed', entry: entry);
        expect(gmp.asked, 2);
        expect(changed, findsOneWidget);
        mealsAre(findsNothing);
      });
    }

    testWidgets('the check fails: "unchanged" is not kept', (t) async {
      final gmp = FakeGmp();
      await open(t, planScreen(gmp));
      await visitAnotherScreen(t, () => gmp.down = true);
      expect(notChecked, findsOneWidget);
      mealsAre(findsOneWidget);
    });

    testWidgets('a known change stays until the backend says something else', (t) async {
      final gmp = FakeGmp('changed');
      await open(t, planScreen(gmp));
      await visitAnotherScreen(t, () => gmp.down = true);
      expect(changed, findsOneWidget);
      await visitAnotherScreen(t, () => gmp
        ..down = false
        ..check = 'not_checked');
      expect(changed, findsOneWidget);
      mealsAre(findsNothing);
      await visitAnotherScreen(t, () => gmp.check = 'unchanged');
      expect(changed, findsNothing);
      mealsAre(findsOneWidget);
    });

    testWidgets('another plan became active: that one is shown, with its own answer', (t) async {
      final gmp = FakeGmp('changed');
      await open(t, planScreen(gmp));
      await visitAnotherScreen(t, () => gmp
        ..active = 'mp-9'
        ..check = 'not_checked');
      expect(changed, findsNothing);
      expect(notChecked, findsOneWidget);
      mealsAre(findsOneWidget);
    });

    testWidgets('refreshing fails while a plan is shown: "unchanged" is not kept', (t) async {
      final gmp = FakeGmp();
      await open(t, planScreen(gmp));
      gmp.down = true;
      await t.widget<RefreshIndicator>(find.byType(RefreshIndicator)).onRefresh();
      await t.pumpAndSettle();
      expect(notChecked, findsOneWidget);
      mealsAre(findsOneWidget);
    });
  });
}
