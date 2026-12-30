import 'dart:async';
import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_localizations/flutter_localizations.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:patient_interface/app_error.dart';
import 'package:patient_interface/gmp_food_preferences.dart';
import 'package:patient_interface/gmp_food_preferences_screen.dart';
import 'package:patient_interface/gmp_meal_plan.dart';
import 'package:patient_interface/gmp_meal_plan_screen.dart';
import 'package:patient_interface/l10n.dart';
import 'package:patient_interface/theme.dart';

// SYNTHETIC test data only: a fake GMP Backend answering through MockClient. No real backend or patient data.

const apple = 'synthetic_test:APPLE', bread = 'synthetic_test:BREAD', egg = 'synthetic_test:EGG';
const noteEn = 'This changes the order of meals only. It does not record an allergy.';
const noteAr = 'هذا يغيّر ترتيب الوجبات فقط، ولا يسجّل أي حساسية.';

http.Response answer(int status, Object body, [Map<String, String> headers = const {}]) =>
    http.Response.bytes(utf8.encode(jsonEncode(body)), status, headers: {'content-type': 'application/json', ...headers});

/// A tiny fake of the two routes. [failWith] makes the next requests fail.
class FakePreferences {
  List<String> liked = [], disliked = [];
  List<Map<String, Object?>> foods = [
    {'food_ref': egg, 'name_en': 'Test egg', 'name_ar': 'بيض تجريبي'},
    {'food_ref': apple, 'name_en': 'Test apple', 'name_ar': 'تفّاحة تجريبية'},
    {'food_ref': bread, 'name_en': 'Test bread', 'name_ar': null},
  ];
  http.Response? failWith;
  bool offline = false;
  Completer<void>? wait;
  final saved = <Map<String, Object?>>[];
  int loads = 0;

  Map<String, Object?> get body => {'liked': liked, 'disliked': disliked, 'foods': foods};

  MockClient get client => MockClient((req) async {
    expect(req.headers['Authorization'], 'Bearer test-token');
    expect(req.url.path, '/gmp/food-preferences');
    if (wait != null) await wait!.future;
    if (offline) throw http.ClientException('offline');
    if (failWith != null) return failWith!;
    if (req.method == 'GET') {
      loads++;
    } else {
      expect(req.method, 'PUT');
      final sent = (jsonDecode(req.body) as Map).cast<String, Object?>();
      saved.add(sent);
      liked = [...sent['liked']! as List];
      disliked = [...sent['disliked']! as List];
    }
    return answer(200, body);
  });
}

GmpFoodPreferencesService service(FakePreferences f) =>
    GmpFoodPreferencesService(idToken: () async => 'test-token', client: f.client, baseUrl: 'http://gmp.test');

Finder k(String key) => find.byKey(Key(key));

extension on WidgetTester {
  Future<void> show(FakePreferences f, {String language = 'en', double text = 1, Size size = const Size(400, 1600)}) async {
    view.physicalSize = size;
    view.devicePixelRatio = 1;
    addTearDown(view.reset);
    await pumpWidget(MaterialApp(
      theme: buildTheme(Brightness.light),
      locale: Locale(language),
      supportedLocales: L10n.supported,
      localizationsDelegates: GlobalMaterialLocalizations.delegates,
      builder: (context, child) => MediaQuery(
        data: MediaQuery.of(context).copyWith(textScaler: TextScaler.linear(text)),
        child: child!,
      ),
      home: GmpFoodPreferencesScreen(service: service(f), patientInfo: (_) => const Text('PATIENT INFORMATION')),
    ));
  }

  Future<void> open(FakePreferences f, {String language = 'en'}) async {
    await show(f, language: language);
    await pumpAndSettle();
  }

  Future<void> tapKey(String key) async {
    await ensureVisible(k(key));
    await pumpAndSettle();
    await tap(k(key));
    await pumpAndSettle();
  }

  bool selected(String key) => widget<ChoiceChip>(k(key)).selected;

  bool enabled(String key) =>
      widget<ButtonStyleButton>(find.descendant(of: k(key), matching: find.byWidgetPredicate((w) => w is ButtonStyleButton)))
          .onPressed !=
      null;
}

/// Every failure the backend or the network can give, with what the patient reads.
final failures = <String, (void Function(FakePreferences), String en, String ar)>{
  '401': ((f) => f.failWith = answer(401, {}), 'Your session has ended. Please sign in again.', 'انتهت جلستك'),
  '404': ((f) => f.failWith = answer(404, {}), 'This function is not available at the moment.', 'هذه الميزة غير متاحة'),
  '409': ((f) => f.failWith = answer(409, {}), 'The list of foods may have changed.', 'ربما تغيّرت قائمة الأطعمة'),
  '422': ((f) => f.failWith = answer(422, {}), 'The list of foods may have changed.', 'ربما تغيّرت قائمة الأطعمة'),
  '429': ((f) => f.failWith = answer(429, {}, {'retry-after': '30'}),
      'Too many requests right now. Please wait 30 seconds and try again.', '30 ثانية'),
  '503': ((f) => f.failWith = answer(503, {'detail': 'TECHNICAL DETAIL'}), 'The server had a problem.', 'حدثت مشكلة في الخادم'),
  'offline': ((f) => f.offline = true, 'Can’t reach the DMS server.', 'تعذّر الوصول'),
};

void main() {
  test('the client reads foods and choices, and sends only food references', () async {
    final f = FakePreferences()..liked = [egg];
    final got = await service(f).load();
    expect(got.foods.map((x) => (x.foodRef, x.nameEn, x.nameAr)).last, (bread, 'Test bread', null));
    expect(got.choices, {egg: GmpTaste.like});
    await service(f).save({egg: GmpTaste.dislike, apple: GmpTaste.like, bread: GmpTaste.dislike});
    expect(f.saved.single, {'liked': [apple], 'disliked': [bread, egg]});
  });

  test('without a session nothing is sent, and an unreadable answer is an error', () async {
    final none = GmpFoodPreferencesService(idToken: () async => null, client: MockClient((_) async => fail('sent')));
    await expectLater(none.load(), throwsA(isA<AppException>().having((e) => e.key, 'key', 'session_expired')));
    for (final body in ['no json', '[]', '{"liked": []}']) {
      final s = GmpFoodPreferencesService(idToken: () async => 't', client: MockClient((_) async => http.Response(body, 200)));
      await expectLater(s.load(), throwsA(isA<AppException>().having((e) => e.key, 'key', 'error_generic')), reason: body);
    }
  });

  testWidgets('while loading the screen says so to a screen reader', (t) async {
    final f = FakePreferences()..wait = Completer();
    await t.show(f);
    await t.pump();
    expect(find.bySemanticsLabel('Loading the list of foods'), findsOneWidget);
    expect(k('gmp_pref_save'), findsNothing);
    f.wait!.complete();
    await t.pumpAndSettle();
    expect(k('gmp_pref_food_$egg'), findsOneWidget);
  });

  testWidgets('each food is liked, disliked or not set; saving sends all choices and confirms', (t) async {
    final f = FakePreferences()..disliked = [bread];
    await t.open(f);
    expect(find.text(noteEn), findsOneWidget);
    expect(t.selected('gmp_pref_dislike_$bread'), isTrue);
    expect(t.enabled('gmp_pref_save'), isFalse); // nothing changed
    await t.tapKey('gmp_pref_like_$egg');
    await t.tapKey('gmp_pref_dislike_$apple');
    await t.tapKey('gmp_pref_like_$apple'); // the other choice replaces the first
    await t.tapKey('gmp_pref_dislike_$bread'); // the same choice again: not set
    expect(t.selected('gmp_pref_dislike_$apple'), isFalse);
    expect(find.byIcon(Icons.thumb_up_alt_rounded), findsNWidgets(2)); // a choice is not shown by its colour alone
    expect(find.text('Liked: 2 · Disliked: 0'), findsOneWidget);
    expect(find.text('Your changes are not saved yet.'), findsOneWidget);
    expect(f.saved, isEmpty);
    await t.tapKey('gmp_pref_save');
    expect(f.saved.single, {'liked': [apple, egg], 'disliked': <String>[]});
    expect(k('gmp_pref_saved'), findsOneWidget);
    expect(t.enabled('gmp_pref_save'), isFalse);
    await t.tapKey('gmp_pref_dislike_$egg');
    expect(k('gmp_pref_saved'), findsNothing); // "saved" is not said about a new change
  });

  testWidgets('while saving nothing can be changed or sent twice', (t) async {
    final f = FakePreferences();
    await t.open(f);
    await t.tapKey('gmp_pref_like_$egg');
    f.wait = Completer();
    await t.tap(k('gmp_pref_save'));
    await t.pump();
    expect(find.text('Saving…'), findsOneWidget);
    expect(t.enabled('gmp_pref_save'), isFalse);
    expect(t.widget<ChoiceChip>(k('gmp_pref_like_$egg')).onSelected, isNull);
    f.wait!.complete();
    await t.pumpAndSettle();
    expect(f.saved, hasLength(1));
  });

  testWidgets('clear all removes every choice, and saving that deletes them', (t) async {
    final f = FakePreferences()
      ..liked = [egg]
      ..disliked = [bread];
    await t.open(f);
    await t.tapKey('gmp_pref_clear_all');
    expect(find.text('Liked: 0 · Disliked: 0'), findsOneWidget);
    expect(t.enabled('gmp_pref_clear_all'), isFalse);
    expect(f.saved, isEmpty); // only after "Save"
    await t.tapKey('gmp_pref_save');
    expect(f.saved.single, {'liked': <String>[], 'disliked': <String>[]});
  });

  testWidgets('the search finds a food by its name in either language and keeps the other choices', (t) async {
    final f = FakePreferences();
    await t.open(f);
    await t.tapKey('gmp_pref_like_$egg');
    for (final (typed, found) in [(' APPLE ', apple), ('تفاحه', apple), ('بيض', egg), ('bread', bread)]) {
      await t.enterText(k('gmp_pref_search'), typed);
      await t.pumpAndSettle();
      for (final ref in [apple, egg, bread]) {
        expect(k('gmp_pref_food_$ref'), ref == found ? findsOneWidget : findsNothing, reason: '$typed $ref');
      }
    }
    await t.enterText(k('gmp_pref_search'), 'nothing like this');
    await t.pumpAndSettle();
    expect(k('gmp_pref_no_match'), findsOneWidget);
    await t.tapKey('gmp_pref_search_clear');
    expect(k('gmp_pref_no_match'), findsNothing);
    expect(t.selected('gmp_pref_like_$egg'), isTrue);
  });

  testWidgets('in Arabic the screen is right to left with Arabic names; a food without one stays English', (t) async {
    await t.open(FakePreferences(), language: 'ar');
    expect(Directionality.of(t.element(k('gmp_pref_list'))), TextDirection.rtl);
    expect(find.text(noteAr), findsOneWidget);
    expect(find.text('بيض تجريبي'), findsOneWidget);
    expect(find.text('Test egg'), findsNothing);
    expect(find.text('Test bread'), findsOneWidget);
    expect(t.getCenter(k('gmp_pref_like_$egg')).dx, greaterThan(t.getCenter(k('gmp_pref_dislike_$egg')).dx));
    await t.tapKey('gmp_pref_like_$egg');
    await t.tapKey('gmp_pref_save');
    expect(find.textContaining('تم الحفظ'), findsOneWidget);
  });

  test('every text exists in both languages and never calls a food safe', () {
    for (final MapEntry(:key, value: (en, ar)) in gmpPreferenceTexts.entries) {
      expect(en.trim(), isNotEmpty, reason: key);
      expect(RegExp('[\u0621-\u064a]').hasMatch(ar), isTrue, reason: key);
      expect(RegExp(r'\{\w+\}').allMatches(en).map((m) => m[0]).toSet(),
          RegExp(r'\{\w+\}').allMatches(ar).map((m) => m[0]).toSet(), reason: key);
      expect('$en $ar', isNot(matches(RegExp('safe|آمن', caseSensitive: false))), reason: key);
    }
  });

  testWidgets('a screen reader hears which food a choice belongs to, whether it is chosen, and the result', (t) async {
    final handle = t.ensureSemantics();
    await t.open(FakePreferences());
    await t.tapKey('gmp_pref_like_$egg');
    final like = find.bySemanticsLabel('Like: Test egg');
    expect(like, findsOneWidget);
    expect(t.getSemantics(like), isSemantics(isSelected: true, isButton: true, hasTapAction: true));
    expect(t.getSemantics(find.bySemanticsLabel('Dislike: Test egg')), isSemantics(isSelected: false));
    await t.tapKey('gmp_pref_save');
    expect(t.getSemantics(k('gmp_pref_saved')), isSemantics(isLiveRegion: true));
    await expectLater(t, meetsGuideline(labeledTapTargetGuideline));
    await expectLater(t, meetsGuideline(androidTapTargetGuideline));
    handle.dispose();
  });

  for (final language in ['en', 'ar']) {
    testWidgets('with very large text on a small phone nothing overflows and saving works ($language)', (t) async {
      final f = FakePreferences();
      await t.show(f, language: language, text: 2.5, size: const Size(320, 568));
      await t.pumpAndSettle();
      expect(t.takeException(), isNull);
      await t.scrollUntilVisible(k('gmp_pref_like_$egg'), 150,
          scrollable: find.descendant(of: k('gmp_pref_list'), matching: find.byType(Scrollable)).first);
      await t.tapKey('gmp_pref_like_$egg');
      f.failWith = answer(422, {}); // the longest message, with a second button
      await t.tapKey('gmp_pref_save');
      expect(t.takeException(), isNull);
      expect(k('gmp_pref_save').hitTestable(), findsOneWidget); // never pushed off the screen by the message
      f.failWith = null;
      await t.tapKey('gmp_pref_save');
      expect(f.saved, hasLength(1));
      expect(t.takeException(), isNull);
    });
  }

  testWidgets('without released foods the list is empty: said so, and nothing can be saved', (t) async {
    await t.open(FakePreferences()..foods = []);
    expect(k('gmp_pref_empty'), findsOneWidget);
    expect(k('gmp_pref_save'), findsNothing);
    expect(k('gmp_pref_search'), findsNothing);
    expect(k('gmp_pref_patient_info'), findsOneWidget);
  });

  testWidgets('the patient information screen can be opened, and the choices are still there afterwards', (t) async {
    await t.open(FakePreferences());
    await t.tapKey('gmp_pref_like_$egg');
    await t.tapKey('gmp_pref_patient_info');
    expect(find.text('PATIENT INFORMATION'), findsOneWidget);
    t.state<NavigatorState>(find.byType(Navigator)).pop();
    await t.pumpAndSettle();
    expect(t.selected('gmp_pref_like_$egg'), isTrue);
  });

  for (final MapEntry(key: name, value: (cause, en, ar)) in failures.entries) {
    testWidgets('$name while loading: the reason and, where it can help, another try', (t) async {
      final f = FakePreferences();
      cause(f);
      await t.open(f);
      expect(find.textContaining(en), findsOneWidget);
      expect(find.textContaining('TECHNICAL'), findsNothing);
      expect(k('gmp_pref_save'), findsNothing);
      if (name == '404') {
        expect(k('gmp_pref_retry'), findsNothing);
        return;
      }
      f
        ..failWith = null
        ..offline = false;
      if (name == '429') {
        expect(t.enabled('gmp_pref_retry'), isFalse);
        await t.pump(const Duration(seconds: 31));
      }
      await t.tapKey('gmp_pref_retry');
      expect(k('gmp_pref_food_$egg'), findsOneWidget);
    });

    testWidgets('$name while saving: the choices stay on the screen and can be saved again', (t) async {
      final f = FakePreferences()..disliked = [bread];
      await t.open(f);
      await t.tapKey('gmp_pref_like_$egg');
      cause(f);
      await t.tapKey('gmp_pref_save');
      expect(find.textContaining(en), findsOneWidget);
      expect(find.textContaining('Your choices were not saved. They are still on this screen.'), findsOneWidget);
      expect(k('gmp_pref_saved'), findsNothing);
      expect(t.selected('gmp_pref_like_$egg'), isTrue);
      expect(t.selected('gmp_pref_dislike_$bread'), isTrue);
      expect(f.saved, isEmpty);
      f
        ..failWith = null
        ..offline = false;
      if (name == '429') {
        expect(t.enabled('gmp_pref_save'), isFalse); // until the server's waiting time is over
        await t.pump(const Duration(seconds: 31));
      }
      await t.tapKey('gmp_pref_save');
      expect(f.saved.single, {'liked': [egg], 'disliked': [bread]});
      expect(k('gmp_pref_saved'), findsOneWidget);
    });

    testWidgets('$name in Arabic', (t) async {
      final f = FakePreferences();
      await t.open(f, language: 'ar');
      await t.tapKey('gmp_pref_like_$egg');
      cause(f);
      await t.tapKey('gmp_pref_save');
      expect(find.textContaining(ar), findsOneWidget);
      expect(find.textContaining('ما زالت على هذه الشاشة'), findsOneWidget);
      await t.pumpWidget(const SizedBox()); // leaving while limited leaves no timer behind
    });
  }

  testWidgets('when the list has changed it can be loaded again without losing the other choices', (t) async {
    final f = FakePreferences();
    await t.open(f);
    await t.tapKey('gmp_pref_like_$egg');
    await t.tapKey('gmp_pref_dislike_$bread');
    f.failWith = answer(422, {});
    await t.tapKey('gmp_pref_save');
    f
      ..failWith = null
      ..foods = [for (final x in f.foods) if (x['food_ref'] != bread) x];
    await t.tapKey('gmp_pref_reload');
    expect(k('gmp_pref_food_$bread'), findsNothing);
    expect(t.selected('gmp_pref_like_$egg'), isTrue);
    await t.tapKey('gmp_pref_save');
    expect(f.saved.single, {'liked': [egg], 'disliked': <String>[]});
  });

  group('the entry on the meal plan screen', () {
    Future<void> openPlans(WidgetTester t, FakePreferences? f) async {
      final plans = GmpMealPlanService(
        idToken: () async => 'test-token',
        baseUrl: 'http://gmp.test',
        client: MockClient((req) async => switch (req.url.path) {
          '/gmp/meal-plans/status' => answer(200, {'active_plan_id': null, 'hold': null, 'doctor_evaluation_required': false}),
          '/gmp/meal-plans/history' => answer(200, {'versions': <Object>[]}),
          _ => answer(404, {}),
        }),
      );
      await t.pumpWidget(MaterialApp(
        theme: buildTheme(Brightness.light),
        supportedLocales: L10n.supported,
        localizationsDelegates: GlobalMaterialLocalizations.delegates,
        home: GmpMealPlanScreen(service: plans, preferences: f == null ? null : service(f)),
      ));
      await t.pumpAndSettle();
      expect(k('gmp_generate'), findsOneWidget); // the screen itself works in every case
    }

    testWidgets('is shown when the function is on, and opens the screen', (t) async {
      await openPlans(t, FakePreferences());
      await t.tapKey('gmp_food_preferences');
      expect(find.byType(GmpFoodPreferencesScreen), findsOneWidget);
      expect(find.text(noteEn), findsOneWidget);
    });

    testWidgets('is shown when only the request limit was reached', (t) async {
      await openPlans(t, FakePreferences()..failWith = answer(429, {}, {'retry-after': '5'}));
      expect(k('gmp_food_preferences'), findsOneWidget);
    });

    for (final name in ['404', '401', '503', 'offline']) {
      testWidgets('is hidden after $name', (t) async {
        final f = FakePreferences();
        failures[name]!.$1(f);
        await openPlans(t, f);
        expect(k('gmp_food_preferences'), findsNothing);
      });
    }

    testWidgets('is hidden without a client for it (the demo)', (t) async {
      await openPlans(t, null);
      expect(k('gmp_food_preferences'), findsNothing);
    });
  });
}
