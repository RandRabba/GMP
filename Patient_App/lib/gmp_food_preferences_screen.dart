import 'dart:async';

import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';

import 'app_error.dart';
import 'common.dart';
import 'gmp_errors.dart';
import 'gmp_food_preferences.dart';
import 'gmp_patient_info_screen.dart';
import 'l10n.dart';
import 'theme.dart';

/// The patient marks foods as liked or disliked. The GMP Backend stores the choices and orders the meals by them; it
/// decides everything else. The screen says that this is not the place for an allergy and leads to the one that is.
///
/// A failed save never removes a choice from the screen.
class GmpFoodPreferencesScreen extends StatefulWidget {
  const GmpFoodPreferencesScreen({super.key, required this.service, this.patientInfo = GmpPatientInfoScreen.forSession});

  /// Belongs to the caller, who also closes it.
  final GmpFoodPreferencesService service;

  /// The existing patient information screen (allergies and dietary restrictions).
  final Widget Function(BuildContext) patientInfo;

  @override
  State<GmpFoodPreferencesScreen> createState() => _GmpFoodPreferencesScreenState();
}

class _GmpFoodPreferencesScreenState extends State<GmpFoodPreferencesScreen> {
  bool _loading = true, _saving = false, _justSaved = false;
  AppException? _error;
  DateTime? _blockedUntil; // after HTTP 429
  Timer? _unblock;
  List<GmpFood>? _foods; // null until the first answer
  Map<String, GmpTaste> _choices = {}, _stored = const {};
  final _search = TextEditingController();

  @override
  void initState() {
    super.initState();
    _load();
  }

  @override
  void dispose() {
    _unblock?.cancel();
    _search.dispose();
    super.dispose();
  }

  /// Also used to fetch a changed list of foods: choices that were not saved stay, for foods that are still on it.
  Future<void> _load() async {
    final unsaved = _changed ? _choices : null;
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final got = await widget.service.load();
      if (!mounted) return;
      final refs = {for (final f in got.foods) f.foodRef};
      setState(() {
        _foods = got.foods;
        _stored = got.choices;
        _choices = {for (final e in (unsaved ?? got.choices).entries) if (refs.contains(e.key)) e.key: e.value};
      });
    } on AppException catch (e) {
      if (mounted) _showError(e);
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _save() async {
    setState(() {
      _saving = true;
      _justSaved = false;
      _error = null;
    });
    try {
      final got = await widget.service.save(_choices);
      if (!mounted) return;
      setState(() {
        _foods = got.foods;
        _stored = got.choices;
        _choices = {...got.choices};
        _justSaved = true;
      });
    } on AppException catch (e) {
      if (mounted) _showError(e);
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  void _showError(AppException e) {
    final until = gmpBlockedUntil(e, DateTime.now());
    setState(() {
      _error = e;
      _blockedUntil = until;
    });
    _unblock?.cancel();
    if (until != null) {
      _unblock = Timer(until.difference(DateTime.now()), () {
        if (mounted) setState(() => _blockedUntil = null);
      });
    }
  }

  void _choose(String ref, GmpTaste? taste) => setState(() {
    _choices = {..._choices}..remove(ref);
    if (taste != null) _choices[ref] = taste;
    _justSaved = false;
  });

  bool get _changed => !mapEquals(_choices, _stored);

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: pageBar(context, gmpPreferenceText(context, 'title')),
    body: SafeArea(child: _body(context)),
    bottomNavigationBar: _foods == null || _foods!.isEmpty ? null : _saveBar(context),
  );

  Widget _body(BuildContext context) {
    final foods = _foods;
    if (foods == null) {
      if (_loading) {
        return Center(
          child: CircularProgressIndicator(semanticsLabel: gmpPreferenceText(context, 'loading')),
        );
      }
      return ListView(
        key: const Key('gmp_pref_load_error'),
        padding: const EdgeInsets.all(Gap.page),
        children: [
          Semantics(liveRegion: true, child: Text(_errorText(context), key: const Key('gmp_pref_message'))),
          const SizedBox(height: Gap.lg),
          if (_error is! GmpPreferencesOff)
            SoftButton(context.tr('retry'), key: const Key('gmp_pref_retry'), icon: Icons.refresh_rounded,
                onPressed: _blockedUntil != null ? null : _load),
        ],
      );
    }
    final shown = _shown(context, foods);
    final head = <Widget>[
      Text(gmpPreferenceText(context, 'order_only'), key: const Key('gmp_pref_order_only'), style: context.text.titleMedium),
      const SizedBox(height: Gap.sm),
      SoftButton(gmpPreferenceText(context, 'patient_info'), key: const Key('gmp_pref_patient_info'),
          icon: Icons.medical_information_rounded,
          onPressed: () => Navigator.of(context).push(MaterialPageRoute<void>(builder: widget.patientInfo))),
      const SizedBox(height: Gap.lg),
      if (foods.isEmpty)
        EmptyState(
          key: const Key('gmp_pref_empty'),
          icon: Icons.restaurant_menu_rounded,
          title: gmpPreferenceText(context, 'empty'),
          message: gmpPreferenceText(context, 'empty_body'),
        )
      else ...[
        Text(gmpPreferenceText(context, 'how')),
        const SizedBox(height: Gap.md),
        TextField(
          key: const Key('gmp_pref_search'),
          controller: _search,
          textInputAction: TextInputAction.search,
          decoration: InputDecoration(
            labelText: gmpPreferenceText(context, 'search'),
            prefixIcon: const Icon(Icons.search_rounded),
            suffixIcon: _search.text.isEmpty
                ? null
                : IconButton(
                    key: const Key('gmp_pref_search_clear'),
                    tooltip: gmpPreferenceText(context, 'search_clear'),
                    icon: const Icon(Icons.close_rounded),
                    onPressed: () => setState(_search.clear),
                  ),
          ),
          onChanged: (_) => setState(() {}),
        ),
        const SizedBox(height: Gap.md),
        Text(
          gmpPreferenceText(context, 'count', {
            'liked': _choices.values.where((t) => t == GmpTaste.like).length,
            'disliked': _choices.values.where((t) => t == GmpTaste.dislike).length,
          }),
          key: const Key('gmp_pref_count'),
        ),
        const SizedBox(height: Gap.sm),
        SoftButton(gmpPreferenceText(context, 'clear_all'), key: const Key('gmp_pref_clear_all'),
            icon: Icons.clear_all_rounded,
            onPressed: _choices.isEmpty || _saving
                ? null
                : () => setState(() {
                    _choices = {};
                    _justSaved = false;
                  })),
        const SizedBox(height: Gap.md),
        if (shown.isEmpty)
          Semantics(
            liveRegion: true,
            child: Text(gmpPreferenceText(context, 'no_match'), key: const Key('gmp_pref_no_match')),
          ),
      ],
    ];
    return ListView.builder(
      key: const Key('gmp_pref_list'),
      padding: const EdgeInsets.all(Gap.page),
      itemCount: head.length + shown.length,
      itemBuilder: (context, i) => i < head.length ? head[i] : _foodRow(context, shown[i - head.length]),
    );
  }

  Widget _foodRow(BuildContext context, GmpFood food) {
    final name = _name(context, food), chosen = _choices[food.foodRef];
    Widget chip(GmpTaste taste, String key, IconData icon, IconData chosenIcon) {
      final label = gmpPreferenceText(context, key);
      return ChoiceChip(
        key: Key('gmp_pref_${key}_${food.foodRef}'),
        avatar: Icon(chosen == taste ? chosenIcon : icon, size: 18), // not only the colour changes
        showCheckmark: false,
        // read out of context by a screen reader, "Like" alone would not say which food
        label: Text(label, semanticsLabel: '$label: $name'),
        selected: chosen == taste,
        onSelected: _saving ? null : (on) => _choose(food.foodRef, on ? taste : null),
      );
    }

    return Padding(
      key: Key('gmp_pref_food_${food.foodRef}'),
      padding: const EdgeInsets.only(bottom: Gap.md),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Divider(),
          Text(name, style: context.text.titleSmall),
          const SizedBox(height: Gap.xs),
          Wrap(
            spacing: Gap.sm,
            runSpacing: Gap.xs,
            children: [
              chip(GmpTaste.like, 'like', Icons.thumb_up_alt_outlined, Icons.thumb_up_alt_rounded),
              chip(GmpTaste.dislike, 'dislike', Icons.thumb_down_alt_outlined, Icons.thumb_down_alt_rounded),
            ],
          ),
        ],
      ),
    );
  }

  Widget _saveBar(BuildContext context) {
    final message = _error != null
        ? _errorText(context)
        : _saving
        ? gmpPreferenceText(context, 'saving')
        : _justSaved
        ? gmpPreferenceText(context, 'saved')
        : _changed
        ? gmpPreferenceText(context, 'unsaved')
        : null;
    final details = [
      if (message != null)
        Semantics(
          liveRegion: true, // screen readers announce the result of saving
          child: Text(message, key: Key(_justSaved ? 'gmp_pref_saved' : 'gmp_pref_message')),
        ),
      if (_error is GmpPreferencesRefused)
        Padding(
          padding: const EdgeInsets.only(top: Gap.sm),
          child: SoftButton(gmpPreferenceText(context, 'reload'), key: const Key('gmp_pref_reload'),
              icon: Icons.refresh_rounded, onPressed: _loading ? null : _load),
        ),
    ];
    return SafeArea(
      child: ConstrainedBox(
        // with very large text the foods stay reachable: a long message scrolls, "Save" is always visible
        constraints: BoxConstraints(maxHeight: MediaQuery.sizeOf(context).height / 2),
        child: Padding(
          padding: const EdgeInsets.symmetric(horizontal: Gap.page, vertical: Gap.sm),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              if (_loading || _saving) const LinearProgressIndicator(),
              if (details.isNotEmpty)
                Flexible(
                  child: SingleChildScrollView(
                    padding: const EdgeInsets.only(bottom: Gap.sm),
                    child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: details),
                  ),
                ),
              PrimaryButton(context.tr('save'), key: const Key('gmp_pref_save'),
                  onPressed: !_changed || _saving || _loading || _blockedUntil != null ? null : _save),
            ],
          ),
        ),
      ),
    );
  }

  String _errorText(BuildContext context) {
    final e = _error;
    final reason = switch (e) {
      null => '',
      GmpPreferencesOff() => gmpPreferenceText(context, 'off'),
      GmpPreferencesRefused() => gmpPreferenceText(context, 'refused'),
      _ => gmpErrorText(context, e),
    };
    // after a failed save: the choices are still here
    return _foods != null && _changed ? '$reason ${gmpPreferenceText(context, 'kept')}' : reason;
  }

  /// The foods that match the search in either language, by the name that is shown.
  List<GmpFood> _shown(BuildContext context, List<GmpFood> foods) {
    final wanted = _plain(_search.text);
    return [
      for (final f in foods)
        if (_plain(f.nameEn).contains(wanted) || _plain(f.nameAr ?? '').contains(wanted)) f,
    ]..sort((a, b) => _plain(_name(context, a)).compareTo(_plain(_name(context, b))));
  }
}

String _name(BuildContext context, GmpFood f) =>
    Localizations.localeOf(context).languageCode == 'ar' ? f.nameAr ?? f.nameEn : f.nameEn;

/// For searching: no capitals, no vowel marks, and one form for the letters people type differently.
String _plain(String text) => text
    .trim()
    .toLowerCase()
    .replaceAll(RegExp('[\u064b-\u0652\u0640]'), '')
    .replaceAll(RegExp('[أإآ]'), 'ا')
    .replaceAll('ة', 'ه')
    .replaceAll('ى', 'ي');

/// The texts of this function. They are kept here and not in l10n.dart, which is a shared file of the DMS app.
String gmpPreferenceText(BuildContext context, String key, [Map<String, Object> args = const {}]) {
  final (en, ar) = gmpPreferenceTexts[key]!;
  var text = Localizations.localeOf(context).languageCode == 'ar' ? ar : en;
  for (final a in args.entries) {
    text = text.replaceAll('{${a.key}}', '${a.value}');
  }
  return text;
}

@visibleForTesting
const gmpPreferenceTexts = <String, (String, String)>{
  'title': ('Foods I like or dislike', 'أطعمة أحبها أو لا أحبها'),
  'loading': ('Loading the list of foods', 'جارٍ تحميل قائمة الأطعمة'),
  'order_only': (
    'This changes the order of meals only. It does not record an allergy.',
    'هذا يغيّر ترتيب الوجبات فقط، ولا يسجّل أي حساسية.',
  ),
  'patient_info': ('Enter allergies and dietary restrictions', 'إدخال الحساسية والقيود الغذائية'),
  'how': (
    'Choose Like or Dislike for a food. Tap the same choice again to remove it.',
    'اختر «أحبه» أو «لا أحبه» لكل طعام. اضغط الاختيار نفسه مرة أخرى لإزالته.',
  ),
  'search': ('Search for a food', 'البحث عن طعام'),
  'search_clear': ('Clear the search', 'مسح البحث'),
  'no_match': ('No food matches your search.', 'لا يوجد طعام يطابق بحثك.'),
  'like': ('Like', 'أحبه'),
  'dislike': ('Dislike', 'لا أحبه'),
  'count': ('Liked: {liked} · Disliked: {disliked}', 'أحبها: {liked} · لا أحبها: {disliked}'),
  'clear_all': ('Clear all choices', 'مسح كل الاختيارات'),
  'saving': ('Saving…', 'جارٍ الحفظ…'),
  'saved': (
    'Saved. GMP uses your choices the next time it makes a plan or suggests a meal.',
    'تم الحفظ. ستُستخدم اختياراتك عند إعداد خطتك القادمة أو اقتراح وجبة.',
  ),
  'unsaved': ('Your changes are not saved yet.', 'لم تُحفظ تغييراتك بعد.'),
  'kept': ('Your choices were not saved. They are still on this screen.', 'لم تُحفظ اختياراتك، وما زالت على هذه الشاشة.'),
  'refused': ('The list of foods may have changed.', 'ربما تغيّرت قائمة الأطعمة.'),
  'reload': ('Load the list again', 'إعادة تحميل القائمة'),
  'off': ('This function is not available at the moment.', 'هذه الميزة غير متاحة حالياً.'),
  'empty': ('No foods to choose from yet', 'لا توجد أطعمة للاختيار بعد'),
  'empty_body': ('The list appears here as soon as GMP offers foods.', 'ستظهر القائمة هنا عندما يوفّر GMP أطعمة للاختيار.'),
};
