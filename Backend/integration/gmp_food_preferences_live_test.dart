// OPT-IN: the app's food preferences screen over HTTP against the REAL GMP Backend code, which reads the patient from the
// REAL DMS System Backend code. Started by run_dms_integration.py --patient-app, which gives this file a GMP server of its
// own: DMS_GMP_FOOD_PREFERENCES=on (off everywhere else) and a release with SYNTHETIC settings that carries the project's
// own Arabic names. Needs GMP_PREFERENCES_E2E_URL and PI_E2E_URL.
//
// Flutter widget tests with synthetic patients: no phone, no hosted server, no real Firebase sign-in.
import 'dart:io';

import 'package:flutter/material.dart';
import 'package:flutter_localizations/flutter_localizations.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:patient_interface/gmp_food_preferences.dart';
import 'package:patient_interface/gmp_meal_plan.dart';
import 'package:patient_interface/gmp_meal_plan_screen.dart';
import 'package:patient_interface/l10n.dart';
import 'package:patient_interface/theme.dart';

import 'gmp_live_screens_test.dart' show api, confirmedMeal, dms, info, k, zone, zoneToday;

final String? gmp = Platform.environment['GMP_PREFERENCES_E2E_URL'];
const salmon = 'usda_fdc:2684440', salmonMeal = 'MT-RCP-0304';
const fishNumber = 213; // scenario_data.ui_seq_of("ui-fish")

GmpMealPlanService plans(String uid) =>
    GmpMealPlanService(idToken: () async => 'it-$uid', client: http.Client(), baseUrl: gmp);
GmpFoodPreferencesService tastes(String uid) =>
    GmpFoodPreferencesService(idToken: () async => 'it-$uid', client: http.Client(), baseUrl: gmp);

int uses(GmpPlan plan, String food) =>
    [for (final d in plan.days) for (final m in d.meals) for (final i in m.items) if (i.foodRef == food) i].length;

extension on WidgetTester {
  Future<T> real<T>(Future<T> Function() work) async => (await runAsync(work)) as T;

  Future<void> show(String uid, {String language = 'en'}) async {
    view.physicalSize = const Size(500, 8000); // every food is on the screen
    view.devicePixelRatio = 1;
    addTearDown(view.reset);
    await pumpWidget(MaterialApp(
      key: UniqueKey(),
      theme: buildTheme(Brightness.light),
      locale: Locale(language),
      supportedLocales: L10n.supported,
      localizationsDelegates: GlobalMaterialLocalizations.delegates,
      home: GmpMealPlanScreen(service: plans(uid), preferences: tastes(uid), timeZone: () async => zone, today: zoneToday),
    ));
  }

  Future<void> see(Finder f) async {
    for (var i = 0; i < 200 && f.evaluate().isEmpty; i++) {
      await runAsync(() => Future<void>.delayed(const Duration(milliseconds: 50)));
      await pump(const Duration(milliseconds: 50));
    }
    expect(f, findsWidgets);
    await pump(const Duration(milliseconds: 400)); // page transitions
  }

  Future<void> tapOn(Finder f) async {
    await see(f);
    await ensureVisible(f.first);
    await tap(f.first);
    await pump();
  }

  /// From the meal plan screen to the preferences, one choice for each of [foods], and "Save".
  Future<void> choose(String uid, String choice, Iterable<String> foods) async {
    await show(uid);
    await tapOn(k('gmp_food_preferences'));
    for (final ref in foods) {
      await tapOn(k('gmp_pref_${choice}_$ref'));
    }
    await tapOn(k('gmp_pref_save'));
    await see(k('gmp_pref_saved'));
    await leave();
  }

  /// A new 7-day plan, asked for on the screen.
  Future<GmpPlan> plan(String uid) async {
    final before = (await real(() => plans(uid).activePlan()))?.planId;
    await show(uid);
    await tapOn(k('gmp_duration_7'));
    await see(k('gmp_assessment_ok'));
    await tapOn(k('gmp_generate'));
    await see(before == null ? k('gmp_plan') : k('gmp_replaced'));
    expect(k('gmp_refusal'), findsNothing);
    final made = (await real(() => plans(uid).activePlan()))!;
    expect(made.planId, isNot(before));
    expect(made.validated, isTrue);
    await leave();
    return made;
  }

  Future<void> leave() async {
    await pumpWidget(const SizedBox());
    await pump(const Duration(minutes: 2)); // the clients' request timers expire
  }
}

void main() {
  if (gmp == null || dms == null) {
    test('GMP food preferences, live (set GMP_PREFERENCES_E2E_URL and PI_E2E_URL to run)', () {}, skip: 'servers not set');
    return;
  }
  setUpAll(() => HttpOverrides.global = null); // the real network, to the LOCAL test instances only
  tearDown(() => HttpOverrides.global = null);

  testWidgets('a choice made in the app is stored, the next plan follows it, and another patient does not see it', (t) async {
    await t.choose('ui-likes', 'like', [salmon]);
    expect(uses(await t.plan('ui-likes'), salmon), greaterThan(0));

    await t.show('ui-likes');
    await t.tapOn(k('gmp_food_preferences'));
    await t.see(k('gmp_pref_like_$salmon'));
    expect(t.widget<ChoiceChip>(k('gmp_pref_like_$salmon')).selected, isTrue); // read back from the backend
    await t.leave();

    await t.choose('ui-likes', 'dislike', [salmon]);
    expect((await t.real(() => tastes('ui-likes').load())).choices, {salmon: GmpTaste.dislike});
    expect(uses(await t.plan('ui-likes'), salmon), 0);

    await t.show('ui-other');
    await t.tapOn(k('gmp_food_preferences'));
    await t.see(find.text('Liked: 0 · Disliked: 0'));
    await t.leave();
    expect((await t.real(() => tastes('ui-other').load())).choices, isEmpty);
    await t.choose('ui-other', 'like', [salmon]); // and changes nothing for the first patient
    expect((await t.real(() => tastes('ui-likes').load())).choices, {salmon: GmpTaste.dislike});
  });

  testWidgets('disliking every food refuses nothing: a complete, validated plan is made', (t) async {
    final foods = (await t.real(() => tastes('ui-all').load())).foods;
    expect(foods, hasLength(39));
    final before = await t.plan('ui-all');
    await t.choose('ui-all', 'dislike', [for (final f in foods) f.foodRef]);
    expect((await t.real(() => tastes('ui-all').load())).choices, hasLength(39));
    final after = await t.plan('ui-all');
    List<String> slots(GmpPlan p) => [for (final d in p.days) for (final m in d.meals) '${d.index} ${m.slotId}'];
    expect(slots(after), slots(before));
  });

  testWidgets('a liked food that the patient is allergic to is never planned, suggested or accepted', (t) async {
    const uid = 'ui-fish';
    await t.choose(uid, 'like', [salmon]);
    expect(uses(await t.plan(uid), salmon), greaterThan(0)); // before the allergy is known, it is offered

    await t.real(() async {
      final s = info('it-$uid');
      await s.saveAllergies(confirmedNone: false, allergens: [(code: 'fish', details: '')]);
      s.close();
      final data = await api('GET', '/me/patient-info', uid);
      await api('POST', '/patients/$fishNumber/patient-info/allergies/review', 'doc1',
          json: {'supplied_at': ((data['sections'] as Map)['allergies'] as Map)['supplied_at']});
      // with an allergy the synthetic release alone has too few verified meals: some confirmed meals of single foods
      await confirmedMeal(uid, 'live-fish-1', [120, 0, 60], 'lunch'); // salmon and rice: must not be kept either
      await confirmedMeal(uid, 'live-fish-2', [0, 90, 120], 'lunch'); // eggs and rice
      await confirmedMeal(uid, 'live-fish-3', [200, 40, 40], 'breakfast'); // eggs and banana
      await confirmedMeal(uid, 'live-fish-4', [40, 200, 40], 'breakfast'); // eggs and apple
    });
    expect((await t.real(() => tastes(uid).load())).choices, {salmon: GmpTaste.like}); // still liked
    final plan = await t.plan(uid);
    expect(uses(plan, salmon), 0);
    await t.real(() async {
      final s = plans(uid);
      final offered = await s.replacementOptions(plan.planId, 1, 'dinner');
      expect([for (final a in offered.alternatives) a.assessment.templateId], isNot(contains(salmonMeal)));
      final chosen = (await s.assessReplacement(plan.planId, 1, 'dinner', salmonMeal)).chosen!;
      expect(chosen.assessment.suitable, isFalse);
      expect(chosen.assessmentId, isNull);
      expect(chosen.assessment.reasons.map((r) => r.code), contains('contains_patient_allergen'));
      s.close();
    });
  });

  testWidgets('a plan and the list of foods show the project\'s Arabic names in Arabic and English names in English', (t) async {
    const uid = 'ui-likes'; // has the plan made above
    final plan = (await t.real(() => plans(uid).activePlan()))!, foods = (await t.real(() => tastes(uid).load())).foods;
    final arabic = RegExp('[\u0621-\u064a]');
    expect(foods.where((f) => arabic.hasMatch(f.nameAr ?? '') && !arabic.hasMatch(f.nameEn)), hasLength(39));
    // two names written out here, so that the test does not only compare the server with itself
    expect(foods.firstWhere((f) => f.foodRef == salmon).nameAr, 'سمك سلمون أحمر (سوكاي) بري، نيء');
    expect(foods.firstWhere((f) => f.foodRef == 'usda_fdc:2644283').nameAr, 'عدس جاف');
    final meals = plan.days.first.meals;
    expect(meals, isNotEmpty);
    for (final language in ['ar', 'en']) {
      final ar = language == 'ar';
      await t.show(uid, language: language);
      await t.see(k('gmp_plan'));
      expect(Directionality.of(t.element(k('gmp_plan'))), ar ? TextDirection.rtl : TextDirection.ltr);
      for (final m in meals) {
        expect(arabic.hasMatch(m.nameAr!), isTrue);
        expect(find.text(ar ? m.nameAr! : m.nameEn!), findsWidgets);
        expect(find.text(ar ? m.nameEn! : m.nameAr!), findsNothing);
        for (final i in m.items) {
          expect(find.textContaining(ar ? i.nameAr! : i.nameEn), findsWidgets);
          expect(find.textContaining(ar ? i.nameEn : i.nameAr!), findsNothing);
        }
      }
      await t.tapOn(k('gmp_food_preferences'));
      await t.see(k('gmp_pref_list'));
      for (final f in foods) {
        expect(find.text(ar ? f.nameAr! : f.nameEn), findsOneWidget, reason: f.foodRef);
      }
      await t.leave();
    }
  });

  testWidgets('a refused choice and an ended session change nothing that is stored', (t) async {
    await t.real(() async {
      final before = (await tastes('ui-likes').load()).choices;
      await expectLater(tastes('ui-likes').save({'usda_fdc:1': GmpTaste.like}), throwsA(isA<GmpPreferencesRefused>()));
      await expectLater(tastes('expired-ui-likes').load(), throwsA(anything));
      expect((await tastes('ui-likes').load()).choices, before);
      expect((await http.get(Uri.parse('$gmp/gmp/food-preferences'))).statusCode, 401);
    });
    await t.show('expired-ui-likes');
    await t.see(find.text('Your session has ended. Please sign in again.'));
    expect(k('gmp_food_preferences'), findsNothing);
    await t.leave();
    // where the function is off (the server of the other live tests) there is no entry
    final off = Platform.environment['GMP_E2E_URL'];
    final s = GmpFoodPreferencesService(idToken: () async => 'it-ui-likes', client: http.Client(), baseUrl: off);
    await t.real(() => expectLater(s.load(), throwsA(isA<GmpPreferencesOff>())));
  });
}
