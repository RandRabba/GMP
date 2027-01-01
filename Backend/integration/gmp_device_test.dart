// OPT-IN: the WHOLE patient app, installed and running on an Android device or virtual device, against the REAL GMP
// Backend code and the REAL DMS System Backend code (both local test instances). Started by
// run_dms_integration.py --patient-app ... --device <serial>; it is not one of the app's files.
//
// Real: Android, the app's start widget, login page, navigation, GMP screens and clients, the phone's time zone, HTTP.
// Not real: the Firebase sign-in (TestSession gives test tokens; Firebase starts with made-up settings and its network is
// switched off) and the app's data
// that GMP does not use (the app's own demo repositories). Synthetic patients only (integration/scenario_data.py).
import 'dart:convert';

import 'package:cloud_firestore/cloud_firestore.dart';
import 'package:firebase_core/firebase_core.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:integration_test/integration_test.dart';
import 'package:patient_interface/app_error.dart';
import 'package:patient_interface/auth.dart';
import 'package:patient_interface/demo_data.dart';
import 'package:patient_interface/gmp_meal_plan.dart';
import 'package:patient_interface/main.dart';
import 'package:patient_interface/models.dart';
import 'package:patient_interface/notifications.dart';

/// Signs in the synthetic patient named before the "@"; remembers nothing between starts of the app.
class TestSession extends AuthSession {
  TestSession([this.uid]);
  String? uid;

  void _update() {
    user = uid == null ? null : AppUser(id: uid!, role: 'patient', email: '$uid@example.test', fullName: 'Synthetic Patient');
    status = uid == null ? AuthStatus.signedOut : AuthStatus.signedIn;
    notifyListeners();
  }

  @override
  Future<void> restore() async => _update();
  @override
  Future<void> signIn(String email, String password) async {
    if (password != 'synthetic-password') throw const AppException('err_cred');
    uid = email.split('@').first;
    _update();
  }

  @override
  Future<String?> idToken() async => uid == null ? null : 'it-$uid';
}

Finder k(String key) => find.byKey(Key(key));
Finder prefix(String start) => find.byWidgetPredicate((w) => w.key is ValueKey<String> && (w.key! as ValueKey<String>).value.startsWith(start));

GmpMealPlanService plans(String uid) => GmpMealPlanService(idToken: () async => 'it-$uid', client: http.Client());

Future<Map> post(String url, {String? as, Object? json}) async {
  final r = await http.post(Uri.parse(url),
      headers: {if (as != null) 'Authorization': 'Bearer it-$as', 'Content-Type': 'application/json'},
      body: json == null ? null : jsonEncode(json));
  expect(r.statusCode, inInclusiveRange(200, 201), reason: '$url: ${r.body}');
  return jsonDecode(r.body) as Map;
}

extension on WidgetTester {
  /// The page the patient is looking at.
  ScrollPosition get page {
    final lists = find.byType(Scrollable).hitTestable().evaluate().map((e) => (e as StatefulElement).state as ScrollableState);
    return lists.where((s) => axisDirectionToAxis(s.axisDirection) == Axis.vertical).last.position;
  }

  Future<void> scrollToTop() async {
    page.jumpTo(0);
    await pump(const Duration(milliseconds: 400));
  }

  /// Waits for the widget. A phone builds only the visible part of a page, so the page is scrolled through as well.
  Future<void> see(Finder f, {int seconds = 25}) async {
    final end = DateTime.now().add(Duration(seconds: seconds));
    while (f.evaluate().isEmpty && DateTime.now().isBefore(end)) {
      await pump(const Duration(milliseconds: 200));
      if (f.evaluate().isNotEmpty || find.byType(Scrollable).hitTestable().evaluate().isEmpty) continue;
      final p = page;
      if (!p.hasContentDimensions) continue;
      p.jumpTo(p.pixels >= p.maxScrollExtent ? 0 : (p.pixels + p.viewportDimension / 2).clamp(0, p.maxScrollExtent));
      await pump(const Duration(milliseconds: 100));
    }
    if (f.evaluate().isEmpty) {
      final shown = find.byType(Text).evaluate().map((e) => (e.widget as Text).data).whereType<String>().join(' | ');
      fail('not on the page: ${f.describeMatch(Plurality.one)}. Shown: $shown');
    }
    await pump(const Duration(milliseconds: 500));                               // page transitions
  }

  /// Scrolls until the widget can be tapped, then taps it.
  Future<void> tapOn(Finder f) async {
    await see(f);
    await Scrollable.ensureVisible(element(f.first), alignment: 0.5);
    await pump(const Duration(milliseconds: 400));
    await tap(f.first);
    await pump(const Duration(milliseconds: 400));
  }

  /// Starts the app from nothing, as after closing it. [uid]: the patient is still signed in.
  Future<void> start([String? uid]) async {
    await pumpWidget(const SizedBox());
    await pump(const Duration(milliseconds: 300));
    await pumpWidget(CgmApp(
        key: UniqueKey(), auth: TestSession(uid), repos: demoRepositories(), scheduler: NoopReminderScheduler()));
    await see(uid == null ? find.byType(TextFormField) : k('nav-1'));
  }

  Future<void> openPlans({String button = 'Generate Next Plan'}) async {
    await tapOn(k('nav-1'));                                                     // Summary
    await tapOn(find.text(button));
    await see(prefix('gmp_duration_'));
    await pump(const Duration(seconds: 1));
  }

  /// The phone's back button, until the menu is there again.
  Future<void> backToMenu() async {
    for (var i = 0; i < 5 && k('nav-1').hitTestable().evaluate().isEmpty; i++) {
      await binding.handlePopRoute();
      await pump(const Duration(seconds: 1));
    }
    expect(k('nav-1').hitTestable(), findsOneWidget);
  }

  /// Every "gmp_..." key on the whole page: a phone builds only the visible part, so the page is scrolled through.
  Future<Set<String>> gmpKeys() async {
    final found = <String>{};
    await scrollToTop();
    while (true) {
      found.addAll([for (final e in prefix('gmp_').evaluate()) (e.widget.key! as ValueKey<String>).value]);
      final p = page;
      if (p.pixels >= p.maxScrollExtent) return found;
      p.jumpTo((p.pixels + p.viewportDimension / 2).clamp(0, p.maxScrollExtent));
      await pump(const Duration(milliseconds: 200));
    }
  }

  /// Puts [f] at the top of the page, and waits so that the computer can take a picture ("adb exec-out screencap").
  Future<void> picture(String name, Finder f) async {
    await see(f);
    await Scrollable.ensureVisible(element(f));
    await pump(const Duration(milliseconds: 500));
    expect(takeException(), isNull); // for example a text that does not fit
    debugPrint('SCREENSHOT $name');
    await pump(const Duration(seconds: 5));
  }

  Future<void> generate(int days) async {
    await tapOn(k('gmp_duration_$days'));
    await see(k('gmp_assessment_ok'));
    await tapOn(k('gmp_generate'));
  }
}

void main() {
  final binding = IntegrationTestWidgetsFlutterBinding.ensureInitialized();
  setUpAll(() async {
    await Firebase.initializeApp();                                              // the made-up settings of the copy
    await FirebaseFirestore.instance.disableNetwork();
  });
  binding.framePolicy = LiveTestWidgetsFlutterBindingFramePolicy.fullyLive;

  testWidgets('sign in, open the plans from the menu, get a plan, replace one lunch; it is there after a restart', (t) async {
    await t.start();
    await t.enterText(find.byType(TextFormField).at(0), 'ui-plan@example.test');
    await t.enterText(find.byType(TextFormField).at(1), 'wrong');
    await t.tapOn(find.text('Sign in').last);
    expect(k('nav-1'), findsNothing);
    await t.enterText(find.byType(TextFormField).at(1), 'synthetic-password');
    await t.tapOn(find.text('Sign in').last);
    await t.see(k('nav-1'));
    await t.openPlans();
    expect(k('gmp_plan'), findsNothing);
    await t.generate(7);
    await t.see(k('gmp_plan'));
    final before = (await plans('ui-plan').activePlan())!;
    expect(before.days, hasLength(7));

    await t.tapOn(k('gmp_replace_lunch'));
    await t.tapOn(prefix('gmp_rep_suggested_'));
    await t.see(k('gmp_rep_fits'));
    await t.tapOn(k('gmp_rep_confirm'));
    await t.see(k('gmp_meal_replaced'));
    final after = (await plans('ui-plan').activePlan())!;
    expect(after.planId, isNot(before.planId));

    await t.start('ui-plan');
    await t.openPlans();
    await t.see(k('gmp_plan'));
    final name = after.days.first.meals.firstWhere((m) => m.slotId == 'lunch').nameEn!;
    await t.see(find.descendant(of: k('gmp_meal_lunch'), matching: find.text(name)));
    expect((await plans('ui-plan').activePlan())!.planId, after.planId);
  });

  testWidgets('information entered on the phone reaches the plan request, which waits for the review', (t) async {
    const uid = 'x-std-59'; // registered and linked, nothing entered
    await t.start(uid);
    await t.tapOn(k('nav-3')); // Profile
    await t.tapOn(find.text('Information for meal plans'));
    await t.see(k('pi_card_allergies'));
    await t.tapOn(k('pi_edit_allergies'));
    await t.tapOn(_none);
    await t.tapOn(k('pi_save'));
    await t.see(find.text('No known allergies'));
    await t.see(find.text('Waiting for doctor review'));

    await t.start(uid);
    await t.openPlans();
    await t.tapOn(k('gmp_duration_7'));
    await t.see(k('gmp_assessment_blocked'));
    expect(await plans(uid).activePlan(), isNull);
  });

  testWidgets('the same plan in Arabic, after changing the language in the app', (t) async {
    await t.start('ui-plan');
    await t.tapOn(k('nav-3'));
    await t.tapOn(find.text('Language'));
    await t.tapOn(find.text('العربية'));
    await t.see(find.text('حسابي'));
    await t.openPlans(button: 'إنشاء الخطة التالية');
    await t.see(k('gmp_plan'));
    expect(Directionality.of(t.element(k('gmp_plan'))), TextDirection.rtl);
    await t.see(find.textContaining('وجبة تجريبية'));                   // SYNTHETIC names
  });

  testWidgets('a failure is shown and repeating it makes one plan; a hold stops plans until the doctor clears it', (t) async {
    const uid = 'ui-nohold';
    await t.start(uid);
    await t.openPlans();
    await t.tapOn(k('gmp_duration_7'));
    await t.see(k('gmp_assessment_ok'));
    await post('$kGmpBackendUrl/__e2e__/control?fail_commit=true');
    addTearDown(() => post('$kGmpBackendUrl/__e2e__/control'));
    await t.tapOn(k('gmp_generate'));
    await t.see(k('gmp_retry_later'));
    expect(k('gmp_plan'), findsNothing);
    await post('$kGmpBackendUrl/__e2e__/control');
    await t.tapOn(find.descendant(of: k('gmp_retry_later'), matching: find.byIcon(Icons.refresh_rounded)));
    await t.see(k('gmp_plan'));
    expect(await plans(uid).history(), hasLength(1));

    for (final n in [1, 2]) {
      final r = await post('$kGmpBackendUrl/__e2e__/critical/$uid?event_id=device-hold-$n');
      expect(r['action'], n == 1 ? 'regenerated' : 'hold_set');
      await Future<void>.delayed(const Duration(milliseconds: 1500));
    }
    await t.start(uid);
    await t.openPlans();
    await t.see(k('gmp_hold'));
    await t.see(k('gmp_plan'));                                                  // the earlier plan stays readable
    expect(k('gmp_replace_lunch'), findsNothing);
    await t.see(k('gmp_duration_7'));
    expect(t.widget<ChoiceChip>(k('gmp_duration_7')).onSelected, isNull);
    await post('$kGmpBackendUrl/gmp/meal-plans/holds/clear',
        as: 'doc1', json: {'patient_uid': uid, 'decision_reference': 'SYNTHETIC device test'});
    await t.start(uid);
    await t.openPlans();
    await t.see(k('gmp_plan'));
    await t.scrollToTop();
    expect(k('gmp_hold'), findsNothing);
  });

  testWidgets('the allergy notice stands above the plan; an allergy entered later hides the meals, also in Arabic', (t) async {
    const uid = 'ui-allergy';
    const plan = {'gmp_plan', 'gmp_meal_breakfast', 'gmp_meal_lunch', 'gmp_meal_dinner', 'gmp_replace_lunch'};
    final notice = k('gmp_allergy_notice'), changed = k('gmp_allergy_changed'), notChecked = k('gmp_allergy_not_checked');
    Finder says(Finder card, String text) => find.descendant(of: card, matching: find.textContaining(text));
    void noMeals(Set<String> keys) => expect(
        keys.where((x) => x == 'gmp_plan' || x == 'gmp_day_total' || x.startsWith('gmp_meal_') || x.startsWith('gmp_replace_')),
        isEmpty);

    await t.start(uid);
    await t.openPlans();
    await t.generate(7);
    await t.picture('1_notice_and_plan_en', notice);
    debugPrint('TEXT SIZE of the phone: ${MediaQuery.textScalerOf(t.element(notice)).scale(100).round()}%');
    expect(says(notice, 'do not follow this plan. Update your information'), findsOneWidget);
    expect(t.getBottomLeft(notice).dy, lessThanOrEqualTo(t.getTopLeft(k('gmp_plan')).dy));
    var keys = await t.gmpKeys();
    expect(keys, containsAll(plan));
    expect(keys.where((x) => x.startsWith('gmp_allergy_')), ['gmp_allergy_notice']);
    final made = (await plans(uid).activePlan())!;

    // GMP gets no answer from the System Backend: the plan stays, with a warning
    await t.backToMenu();
    await post('$kGmpBackendUrl/__e2e__/control?source_unavailable=true');
    addTearDown(() => post('$kGmpBackendUrl/__e2e__/control'));
    await t.openPlans();
    await t.picture('2_not_checked_en', notChecked);
    expect(says(notChecked, 'We could not check whether your allergy information has changed'), findsOneWidget);
    keys = await t.gmpKeys();
    expect(keys, containsAll({...plan, 'gmp_allergy_notice'}));
    expect(keys, isNot(contains('gmp_allergy_changed')));
    await post('$kGmpBackendUrl/__e2e__/control');

    // the patient enters an allergy in the app, which the System Backend stores, and comes back to the plan
    await t.backToMenu();
    await t.tapOn(k('nav-3'));
    await t.tapOn(find.text('Information for meal plans'));
    await t.tapOn(k('pi_edit_allergies'));
    await t.tapOn(k('pi_allergies_some'));
    await t.tapOn(k('pi_code_milk'));
    await t.tapOn(k('pi_save'));
    await t.see(find.text('Waiting for doctor review'));
    await t.backToMenu();
    await t.openPlans();
    await t.picture('3_changed_en', changed);
    expect(says(changed, 'Do not follow this plan.'), findsOneWidget);
    keys = await t.gmpKeys();
    expect(keys, containsAll({'gmp_allergy_changed', 'gmp_allergy_notice'}));
    expect(keys, isNot(contains('gmp_allergy_not_checked')));
    noMeals(keys);

    await t.backToMenu();
    await t.tapOn(k('nav-3'));
    await t.tapOn(find.text('Language'));
    await t.tapOn(find.text('العربية'));
    await t.see(find.text('حسابي'));
    await t.openPlans(button: 'إنشاء الخطة التالية');
    await t.picture('4_changed_ar', changed);
    expect(says(changed, 'لا تتبع هذه الخطة.'), findsOneWidget);
    await t.see(says(notice, 'راجع مكونات كل وجبة دائمًا.'));
    for (final card in [changed, notice]) {
      expect(Directionality.of(t.element(card)), TextDirection.rtl);
    }
    noMeals(await t.gmpKeys());
    expect(t.takeException(), isNull);

    final now = (await plans(uid).activePlan())!; // the plan itself was not changed
    expect((now.planId, now.allergyCheck), (made.planId, GmpAllergyCheck.changed));
    expect(await plans(uid).history(), hasLength(1));
  });
}

Finder get _none => find.byWidgetPredicate((w) =>
    w.key is ValueKey<String> && RegExp(r'^pi_.*_none$').hasMatch((w.key! as ValueKey<String>).value));
