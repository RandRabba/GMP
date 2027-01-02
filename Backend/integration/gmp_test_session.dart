// The TEST sign-in of the patient app, shared by gmp_device_test.dart and gmp_manual_app.dart. Not one of the app's files.
// Synthetic patients only; no Firebase project is ever contacted.
import 'package:cloud_firestore/cloud_firestore.dart';
import 'package:firebase_core/firebase_core.dart';
import 'package:flutter/foundation.dart';
import 'package:patient_interface/app_error.dart';
import 'package:patient_interface/auth.dart';
import 'package:patient_interface/demo_data.dart';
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

/// Firebase with the made-up settings of the app's temporary copy, and without a network.
Future<void> startMadeUpFirebase() async {
  await Firebase.initializeApp();
  await FirebaseFirestore.instance.disableNetwork();
}

/// The whole app with the test sign-in and the app's own demo data. [uid]: the patient is still signed in.
CgmApp testApp([String? uid]) =>
    CgmApp(key: UniqueKey(), auth: TestSession(uid), repos: demoRepositories(), scheduler: NoopReminderScheduler());
