// OPT-IN: the app's REAL GMP screens and clients over HTTP against the REAL GMP Backend code, which reads the patient
// from the REAL DMS System Backend code (both local test instances). Started by run_dms_integration.py --patient-app;
// Patient_App/check_integration.py copies it into a temporary copy of the app (it is not one of the app's files).
// Needs GMP_E2E_URL (integration/gmp_test_server.py) and PI_E2E_URL (integration/dms_test_server.py).
//
// These are Flutter widget tests: real widgets, real taps, real HTTP - but no phone, no operating system and no real
// Firebase sign-in. Meals are entered through the System Backend's API, because the app has no screen that does it
// (its meals screen shows a built-in simulated analysis). Synthetic patients only (integration/scenario_data.py).
import 'dart:convert';
import 'dart:io';
import 'dart:typed_data';

import 'package:flutter/material.dart';
import 'package:flutter_localizations/flutter_localizations.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:patient_interface/gmp_meal_plan.dart';
import 'package:patient_interface/gmp_meal_plan_screen.dart';
import 'package:patient_interface/gmp_patient_info.dart';
import 'package:patient_interface/gmp_patient_info_screen.dart';
import 'package:patient_interface/l10n.dart';
import 'package:patient_interface/theme.dart';

final String? gmp = Platform.environment['GMP_E2E_URL'], dms = Platform.environment['PI_E2E_URL'];
const zone = 'Asia/Bahrain';

/// Today in [zone] (UTC+3 all year). The computer's own date differs from it for some hours of every day.
DateTime zoneToday() => DateTime.now().toUtc().add(const Duration(hours: 3));
const fresh = 'x-std-58', freshNumber = 158; // registered and linked, no information entered (scenario_data.py)

GmpMealPlanService plans(String token) =>
    GmpMealPlanService(idToken: () async => token, client: http.Client(), baseUrl: gmp);
PatientInfoService info(String token, {String? url}) =>
    PatientInfoService(idToken: () async => token, client: http.Client(), baseUrl: url ?? dms);

Future<void> control([String faults = '']) async =>
    expect((await http.post(Uri.parse('$gmp/__e2e__/control?$faults'))).statusCode, 200);

Future<Map<String, dynamic>> api(String method, String path, String uid, {Object? json, List<int>? png}) async {
  final request = http.Request(method, Uri.parse('$dms$path'))
    ..headers['Authorization'] = 'Bearer it-$uid'
    ..headers['Content-Type'] = png == null ? 'application/json' : 'image/png';
  if (png != null) {
    request.bodyBytes = png;
  } else if (json != null) {
    request.body = jsonEncode(json);
  }
  final res = await http.Response.fromStream(await request.send());
  expect(res.statusCode, inInclusiveRange(200, 201), reason: '$method $path: ${res.body}');
  return jsonDecode(res.body) as Map<String, dynamic>;
}

/// A one-colour picture; the test instance's fake recognition answers by colour (scenario_data.PHOTOS).
Uint8List picture(List<int> rgb) {
  int crc(List<int> data) {
    var c = 0xffffffff;
    for (final b in data) {
      c ^= b;
      for (var k = 0; k < 8; k++) {
        c = c & 1 == 1 ? 0xedb88320 ^ (c >> 1) : c >> 1;
      }
    }
    return c ^ 0xffffffff;
  }

  List<int> u32(int v) => [v >> 24 & 255, v >> 16 & 255, v >> 8 & 255, v & 255];
  List<int> chunk(String tag, List<int> data) {
    final body = [...ascii.encode(tag), ...data];
    return [...u32(data.length), ...body, ...u32(crc(body))];
  }

  final row = [0, for (var i = 0; i < 64; i++) ...rgb];
  return Uint8List.fromList([
    137, 80, 78, 71, 13, 10, 26, 10,
    ...chunk('IHDR', [...u32(64), ...u32(64), 8, 2, 0, 0, 0]),
    ...chunk('IDAT', zlib.encode([for (var i = 0; i < 64; i++) ...row])),
    ...chunk('IEND', const []),
  ]);
}

Future<void> confirmedMeal(String uid, String id, List<int> colour, String type) async {
  await api('POST', '/meals/analyses?clientRequestId=$id', uid, png: picture(colour));
  final eaten = DateTime.now().toUtc().subtract(const Duration(hours: 5)).toIso8601String();
  final done = await api('PUT', '/meals/analyses/$id/confirmation', uid, json: {'meal_type': type, 'eaten_at': eaten});
  expect(done['status'], 'confirmed');
}

Finder k(String key) => find.byKey(Key(key));
Finder prefix(String start) => find.byWidgetPredicate((w) => w.key is ValueKey<String> && (w.key! as ValueKey<String>).value.startsWith(start));

extension on WidgetTester {
  Future<T> real<T>(Future<T> Function() work) async => (await runAsync(work)) as T;

  Future<void> show(Widget screen, {String language = 'en'}) async {
    view.physicalSize = const Size(500, 6000);
    view.devicePixelRatio = 1;
    addTearDown(view.reset);
    await pumpWidget(MaterialApp(
      key: UniqueKey(),
      theme: buildTheme(Brightness.light),
      locale: Locale(language),
      supportedLocales: L10n.supported,
      localizationsDelegates: GlobalMaterialLocalizations.delegates,
      home: screen,
    ));
  }

  /// Lets the real network answer until the widget is there.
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

  Future<void> generate(int days) async {
    await tapOn(k('gmp_duration_$days'));
    await see(k('gmp_assessment_ok'));
    await tapOn(k('gmp_generate'));
  }

  Future<void> leave() async {
    await pumpWidget(const SizedBox());
    await pump(const Duration(minutes: 2)); // the clients' request timers expire
  }
}

Widget planScreen(String token) => GmpMealPlanScreen(service: plans(token), timeZone: () async => zone, today: zoneToday);
Finder retryIn(Finder f) => find.descendant(of: f, matching: find.byIcon(Icons.refresh_rounded));

void main() {
  if (gmp == null || dms == null) {
    test('GMP live screens (set GMP_E2E_URL and PI_E2E_URL to run)', () {}, skip: 'GMP_E2E_URL / PI_E2E_URL not set');
    return;
  }
  setUpAll(() => HttpOverrides.global = null); // the real network, to the LOCAL test instances only
  tearDown(() => HttpOverrides.global = null);

  testWidgets('missing information blocks the plan; once entered in the app and reviewed, a plan is made', (t) async {
    await t.show(planScreen('it-$fresh'));
    await t.tapOn(k('gmp_duration_7'));
    await t.see(k('gmp_assessment_blocked'));
    await t.tapOn(k('gmp_generate')); // disabled: nothing happens
    expect(k('gmp_plan'), findsNothing);
    await t.leave();

    // the patient enters everything with the app's own client; the information screen shows it as not reviewed yet
    await t.real(() async {
      final s = info('it-$fresh');
      expect((await s.load()).allergies, isNull);
      await s.saveAllergies(confirmedNone: true);
      await s.saveRestrictions(confirmedNone: true);
      await s.saveSex('female');
      final today = DateTime.now().toUtc(); // the System Backend refuses a date later than its own UTC date
      await s.addMeasurement(kind: 'height', value: 170, measuredOn: today);
      await s.addMeasurement(kind: 'weight', value: 75.5, measuredOn: today);
      s.close();
    });
    await t.show(GmpPatientInfoScreen(service: info('it-$fresh')));
    await t.see(k('pi_card_allergies'));
    expect(find.text('No known allergies'), findsOneWidget);
    expect(find.text('Waiting for doctor review'), findsWidgets);
    expect(find.text('170 cm'), findsOneWidget);
    await t.leave();
    final refused = await t.real(() => plans('it-$fresh').requestPlan(
        requestId: newGmpRequestId(), durationDays: 7, startDate: zoneToday(), timeZone: zone));
    expect(refused, isA<GmpRefused>()); // not reviewed yet, no targets
    expect(await t.real(() => plans('it-$fresh').activePlan()), isNull);

    // the doctor's side of the System Backend (its own existing workflow, not part of GMP)
    await t.real(() async {
      final data = await api('GET', '/me/patient-info', fresh);
      for (final (path, key) in [('allergies', 'allergies'), ('dietary-restrictions', 'dietary_restrictions')]) {
        await api('POST', '/patients/$freshNumber/patient-info/$path/review', 'doc1',
            json: {'supplied_at': ((data['sections'] as Map)[key] as Map)['supplied_at']});
      }
      Map r(num lo, num hi, String unit) => {'minimum': lo, 'maximum': hi, 'unit': unit};
      Map slot(num a, num b, num c, num d) => {'energy_kcal': r(a, b, 'kcal'), 'carbohydrate_g': r(c, d, 'g')};
      final made = await api('POST', '/patients/$freshNumber/nutrition-targets', 'doc1', json: {
        'daily': slot(1000, 2300, 90, 300), // SYNTHETIC test numbers - not clinical values
        'per_slot': {'breakfast': slot(250, 500, 20, 70), 'lunch': slot(300, 750, 25, 90), 'dinner': slot(300, 750, 25, 90)},
        'effective_from': DateTime.now().subtract(const Duration(days: 2)).toIso8601String().substring(0, 10),
        'notes': 'SYNTHETIC integration-test targets',
      });
      await api('POST', '/patients/$freshNumber/nutrition-targets/${made['id']}/submit', 'doc1');
    });
    await t.show(planScreen('it-$fresh'));
    await t.generate(7);
    await t.see(k('gmp_plan'));
    expect(k('gmp_meal_breakfast'), findsOneWidget);
    expect(k('gmp_meal_snack_1'), findsNothing); // no snack targets, no snack
    expect((await t.real(() => plans('it-$fresh').activePlan()))!.days, hasLength(7));
    await t.leave();
  });

  testWidgets('the patient\'s own breakfast and snack appear in the plan; one lunch is replaced', (t) async {
    const uid = 'ui-snack';
    await t.real(() async {
      await confirmedMeal(uid, 'live-breakfast', [200, 40, 40], 'breakfast'); // eggs and banana
      await confirmedMeal(uid, 'live-snack-1', [40, 200, 200], 'snack'); // apple
      await confirmedMeal(uid, 'live-snack-2', [120, 120, 120], 'snack'); // banana
    });
    await t.show(planScreen('it-$uid'));
    await t.generate(7);
    await t.see(k('gmp_plan'));
    expect(k('gmp_meal_snack_1'), findsOneWidget);
    final before = (await t.real(() => plans('it-$uid').activePlan()))!;
    final all = [for (final d in before.days) ...d.meals];
    for (final slot in ['breakfast', 'snack_1']) {
      expect(all.where((m) => m.slotId == slot && m.origin == 'preserved'), isNotEmpty, reason: slot);
    }
    final day = before.days.indexWhere((d) => d.meals.any((m) => m.slotId == 'snack_1' && m.origin == 'preserved'));
    await t.tapOn(k('gmp_day_$day'));
    expect(find.descendant(of: k('gmp_meal_snack_1'), matching: find.text('Your meal')), findsOneWidget);

    await t.tapOn(k('gmp_replace_lunch'));
    await t.tapOn(prefix('gmp_rep_suggested_'));
    await t.see(k('gmp_rep_fits'));
    await t.tapOn(k('gmp_rep_confirm'));
    await t.see(k('gmp_meal_replaced'));
    expect(find.descendant(of: k('gmp_meal_lunch'), matching: find.text('Replaced at your request')), findsOneWidget);
    final after = (await t.real(() => plans('it-$uid').activePlan()))!;
    expect(after.planId, isNot(before.planId));
    String foods(GmpMeal m) => m.items.map((i) => '${i.nameEn} ${i.amount}').join(', ');
    final changed = [
      for (var d = 0; d < 7; d++)
        for (var s = 0; s < 4; s++)
          if (foods(before.days[d].meals[s]) != foods(after.days[d].meals[s])) (d, after.days[d].meals[s].slotId),
    ];
    expect(changed, [(day, 'lunch')]);
    await t.leave();
  });

  testWidgets('a storage or System Backend failure is shown, and trying again makes exactly one plan', (t) async {
    const uid = 'ui-plan';
    addTearDown(() => t.runAsync(control));
    await t.show(planScreen('it-$uid'));
    await t.tapOn(k('gmp_duration_7'));
    await t.see(k('gmp_assessment_ok'));
    for (final fault in ['fail_commit=true', 'source_unavailable=true']) {
      await t.real(() => control(fault));
      await t.tapOn(fault.startsWith('fail') ? k('gmp_generate') : retryIn(k('gmp_retry_later')));
      await t.see(k('gmp_retry_later'));
      expect(k('gmp_plan'), findsNothing, reason: fault);
      expect(await t.real(() => plans('it-$uid').activePlan()), isNull, reason: fault);
    }
    await t.real(control);
    await t.tapOn(retryIn(k('gmp_retry_later')));
    await t.see(k('gmp_plan'));
    expect(k('gmp_retry_later'), findsNothing);
    expect(await t.real(() => plans('it-$uid').history()), hasLength(1));
    await t.leave();

    await t.real(() => control('store_down=true')); // the plan cannot be loaded: an error, not "no plan"
    await t.show(planScreen('it-$uid'));
    await t.see(find.text('Try again'));
    expect(find.byType(ChoiceChip), findsNothing);
    await t.real(control);
    await t.tapOn(find.text('Try again'));
    await t.see(k('gmp_plan'));
    await t.leave();
  });

  testWidgets('the same plan shows its Arabic meal and food names in Arabic, and English ones in English', (t) async {
    const uid = 'ui-plan'; // has the plan made above
    final meal = find.textContaining('وجبة تجريبية'), food = find.textContaining('طعام تجريبي'); // SYNTHETIC names
    final first = (await t.real(() => plans('it-$uid').activePlan()))!.days.first.meals.first;
    await t.show(planScreen('it-$uid'), language: 'ar');
    await t.see(k('gmp_plan'));
    expect(Directionality.of(t.element(k('gmp_plan'))), TextDirection.rtl);
    expect(meal, findsWidgets);
    expect(food, findsWidgets);
    expect(find.text(first.nameEn!), findsNothing);
    await t.leave();
    await t.show(planScreen('it-$uid'));
    await t.see(k('gmp_plan'));
    expect(find.text(first.nameEn!), findsWidgets);
    expect(meal, findsNothing);
    expect(food, findsNothing);
    await t.leave();
  });

  testWidgets('an allergy entered after the plan hides its meals; without the System Backend there is a warning', (t) async {
    addTearDown(() => t.runAsync(control));
    await t.show(planScreen('it-$fresh')); // has the plan made in the first test
    await t.see(k('gmp_plan'));
    expect(k('gmp_allergy_notice'), findsOneWidget);
    expect(k('gmp_allergy_changed'), findsNothing);
    expect(k('gmp_allergy_not_checked'), findsNothing);
    await t.leave();

    await t.real(() => control('source_unavailable=true'));
    await t.show(planScreen('it-$fresh'));
    await t.see(k('gmp_allergy_not_checked'));
    expect(k('gmp_plan'), findsOneWidget);
    await t.leave();
    await t.real(control);

    await t.real(() async {
      final s = info('it-$fresh');
      await s.saveAllergies(confirmedNone: false, allergens: const [(code: 'milk', details: '')]);
      s.close();
    });
    await t.show(planScreen('it-$fresh'));
    await t.see(k('gmp_allergy_changed'));
    expect(k('gmp_allergy_notice'), findsOneWidget);
    expect(k('gmp_plan'), findsNothing);
    expect(prefix('gmp_meal_'), findsNothing);
    expect(prefix('gmp_replace_'), findsNothing);
    await t.leave();
  });

  testWidgets('an expired session and other accounts get no information, plan or replacement', (t) async {
    const ended = 'Your session has ended. Please sign in again.';
    await t.show(planScreen('it-expired-ui-snack'));
    await t.see(find.text(ended));
    expect(k('gmp_plan'), findsNothing);
    await t.leave();
    await t.show(GmpPatientInfoScreen(service: info('it-expired-ui-snack')));
    await t.see(k('pi_error'));
    expect(find.text(ended), findsOneWidget);
    await t.leave();
    await t.real(() async {
      final plan = (await plans('it-ui-snack').activePlan())!.planId;
      for (final uid in ['ui-plan', 'doc1', 'care1']) {
        final h = {'Authorization': 'Bearer it-$uid', 'Content-Type': 'application/json'};
        expect((await http.get(Uri.parse('$gmp/gmp/meal-plans/$plan'), headers: h)).statusCode, 404, reason: uid);
        final meals = await http.get(Uri.parse('$gmp/gmp/meal-plans/$plan/replacements/meals?day_index=1&slot_id=lunch'), headers: h);
        expect(meals.statusCode, 409, reason: uid);
        expect((jsonDecode(meals.body) as Map).keys, unorderedEquals(['status', 'detail']));
      }
      for (final uid in ['doc1', 'care1']) {
        expect(await failure(() => info('it-$uid').load()), 'pi_err_forbidden');
      }
    });
  });

  testWidgets('an unreachable System Backend is shown as an error on the information screen, not as missing answers', (t) async {
    await t.show(GmpPatientInfoScreen(service: info('it-ui-nohold', url: 'http://127.0.0.1:9'))); // nothing there
    await t.see(k('pi_error'));
    expect(k('pi_card_allergies'), findsNothing);
    await t.leave();
    await t.show(GmpPatientInfoScreen(service: info('it-ui-nohold')));
    await t.see(k('pi_card_allergies'));
    expect(k('pi_error'), findsNothing);
    await t.leave();
  });

  testWidgets('a hold stops new plans on the screen until the linked doctor clears it', (t) async {
    const uid = 'ui-nohold';
    await t.show(planScreen('it-$uid'));
    await t.generate(7);
    await t.see(k('gmp_plan'));
    await t.leave();
    await t.real(() async {
      for (final n in [1, 2]) {
        final r = await http.post(Uri.parse('$gmp/__e2e__/critical/$uid?event_id=live-hold-$n'));
        expect((jsonDecode(r.body) as Map)['action'], n == 1 ? 'regenerated' : 'hold_set');
        await Future<void>.delayed(const Duration(milliseconds: 1500));
      }
    });
    await t.show(planScreen('it-$uid'));
    await t.see(k('gmp_hold'));
    expect(k('gmp_plan'), findsOneWidget); // the current plan stays visible
    expect(k('gmp_replace_lunch'), findsNothing);
    expect(t.widget<ChoiceChip>(k('gmp_duration_7')).onSelected, isNull);
    await t.leave();
    await t.real(() async {
      final r = await http.post(Uri.parse('$gmp/gmp/meal-plans/holds/clear'),
          headers: {'Authorization': 'Bearer it-doc1', 'Content-Type': 'application/json'},
          body: jsonEncode({'patient_uid': uid, 'decision_reference': 'SYNTHETIC live test'}));
      expect(r.statusCode, 200);
    });
    await t.show(planScreen('it-$uid'));
    await t.see(k('gmp_plan'));
    expect(k('gmp_hold'), findsNothing);
    await t.generate(14);
    await t.see(find.textContaining('14'));
    await t.leave();
  });
}

Future<String> failure(Future<void> Function() action) async {
  try {
    await action();
  } catch (e) {
    return (e as dynamic).key as String;
  }
  return 'no error';
}
