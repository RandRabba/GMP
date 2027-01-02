// OPT-IN: the WHOLE patient app for using it BY HAND on an Android phone, against the two local test servers. Started by
// run_dms_integration.py --patient-app ... --device <serial> --manual; it is not one of the app's files.
//
// The same test sign-in and the same made-up Firebase settings as gmp_device_test.dart. Synthetic patients only.
import 'package:flutter/material.dart';

import 'gmp_test_session.dart';

const kTestLabel = 'TEST - synthetic data, not medical advice';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  await startMadeUpFirebase();
  runApp(TestLabel(child: testApp()));
}

/// The label stands outside the app, so that no page, dialog or language of the app can cover or change it.
class TestLabel extends StatelessWidget {
  const TestLabel({super.key, required this.child});
  final Widget child;

  @override
  Widget build(BuildContext context) => Directionality(
        textDirection: TextDirection.ltr,
        child: Column(children: [
          const ColoredBox(
            color: Color(0xFFB00020),
            child: SafeArea(
              bottom: false,
              child: SizedBox(
                width: double.infinity,
                child: Padding(
                  padding: EdgeInsets.all(4),
                  child: Text(kTestLabel,
                      textAlign: TextAlign.center,
                      style: TextStyle(color: Color(0xFFFFFFFF), fontSize: 14, fontWeight: FontWeight.bold)),
                ),
              ),
            ),
          ),
          Expanded(child: MediaQuery.removePadding(context: context, removeTop: true, child: child)),
        ]),
      );
}
