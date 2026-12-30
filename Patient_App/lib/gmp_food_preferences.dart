import 'dart:convert';

import 'package:http/http.dart' as http;

import 'app_error.dart';
import 'gmp_meal_plan.dart' show GmpRateLimited, kGmpBackendUrl;

/// Foods the patient likes or dislikes, kept by the GMP Backend (`/gmp/food-preferences`).
///
/// They change the ORDER of the meals GMP may use anyway and nothing else: the backend never lets them admit a food
/// the patient must not eat, refuse a plan or change a portion. An allergy is never entered here.
class GmpFood {
  const GmpFood(this.foodRef, this.nameEn, this.nameAr);
  final String foodRef, nameEn;
  final String? nameAr; // null: this food has no Arabic name; the screen shows the English one
}

enum GmpTaste { like, dislike }

/// What the backend answers: the foods to choose from and the patient's choices among them.
class GmpFoodPreferences {
  const GmpFoodPreferences(this.foods, this.choices);
  final List<GmpFood> foods;
  final Map<String, GmpTaste> choices; // food ref -> choice; a food that is not listed is "not set"

  static GmpFoodPreferences parse(Map j) => GmpFoodPreferences(
    [
      for (final f in j['foods'] as List)
        GmpFood((f as Map)['food_ref'] as String, f['name_en'] as String, f['name_ar'] as String?),
    ],
    {
      for (final r in j['liked'] as List) r as String: GmpTaste.like,
      for (final r in j['disliked'] as List) r as String: GmpTaste.dislike,
    },
  );
}

/// The function is switched off in the GMP Backend (HTTP 404).
class GmpPreferencesOff extends AppException {
  const GmpPreferencesOff() : super('error_generic');
}

/// The backend refused these choices (HTTP 409 or 422), e.g. because its list of foods has changed. Nothing was stored.
class GmpPreferencesRefused extends AppException {
  const GmpPreferencesRefused() : super('error_generic');
}

/// Client of the GMP Backend's food preferences (Firebase ID token of the signed-in patient).
class GmpFoodPreferencesService {
  GmpFoodPreferencesService({
    required this.idToken,
    http.Client? client,
    String? baseUrl,
    this.timeout = const Duration(seconds: 30),
  }) : _client = client ?? http.Client(),
       baseUrl = baseUrl ?? kGmpBackendUrl;

  final Future<String?> Function() idToken;
  final String baseUrl;
  final Duration timeout;
  final http.Client _client;

  void close() => _client.close();

  Uri get _url => Uri.parse('$baseUrl/gmp/food-preferences');

  Future<GmpFoodPreferences> load() => _send((h) => _client.get(_url, headers: h));

  /// Replaces everything the backend stored; no choices at all delete it.
  Future<GmpFoodPreferences> save(Map<String, GmpTaste> choices) {
    List<String> refs(GmpTaste t) => [for (final e in choices.entries) if (e.value == t) e.key]..sort();
    final body = jsonEncode({'liked': refs(GmpTaste.like), 'disliked': refs(GmpTaste.dislike)});
    return _send((h) => _client.put(_url, headers: h, body: body));
  }

  Future<GmpFoodPreferences> _send(Future<http.Response> Function(Map<String, String> headers) call) async {
    final String? token;
    try {
      token = await idToken();
    } catch (e) {
      throw AppException.of(e);
    }
    if (token == null) throw const AppException('session_expired');
    final http.Response res;
    try {
      res = await call({'Authorization': 'Bearer $token', 'Content-Type': 'application/json'}).timeout(timeout);
    } catch (_) {
      throw const AppException('error_network');
    }
    switch (res.statusCode) {
      case 200:
        try {
          return GmpFoodPreferences.parse(jsonDecode(utf8.decode(res.bodyBytes)) as Map);
        } catch (_) {
          throw const AppException('error_generic');
        }
      case 401:
        throw const AppException('session_expired');
      case 404:
        throw const GmpPreferencesOff();
      case 409 || 422:
        throw const GmpPreferencesRefused();
      case 429:
        throw GmpRateLimited(GmpRateLimited.parseRetryAfter(res.headers['retry-after']));
      default:
        throw AppException(res.statusCode >= 500 ? 'error_server' : 'error_generic');
    }
  }
}
