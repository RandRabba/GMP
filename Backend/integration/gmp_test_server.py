"""LOCAL TEST INSTANCE of the GMP Backend for the browser and Dart end-to-end tests. NEVER for real data.
run_dms_integration.py starts it (options --dashboard and --patient-app).

Real: the GMP app and every route, the engine, SQLite storage, and SystemBackendClient (HTTP, signed service requests)
talking to the DMS test instance. Not real, and nothing else is replaced:
  Firebase check     test tokens, the same on both sides (scenario_data.token_uid)
  released inputs    a SYNTHETIC release registered in this process only (synthetic_release.py). The production
                     registries are empty: without it every plan is refused, which "broken_engine" below shows.
                     With --manual that release treats all candidate foods as approved, so that the local meals appear.
  /__e2e__/ routes   exist only here. They cause failures and stand in for the sender of glucose events, because the
                     System Backend does not send any:
    POST /__e2e__/control?source_unavailable=&broken_engine=&fail_commit=&store_down=     (a missing one = off)
    POST /__e2e__/critical/{uid}?event_id=    one "critical" event measured one second ago, handled at once
Binds 127.0.0.1 only; refuses to start without DMS_GMP_INTEGRATION_TEST=1, a service secret and a local System Backend.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from datetime import timedelta
from pathlib import Path
from urllib.parse import urlsplit

GMP_DIR = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(GMP_DIR), str(GMP_DIR / "integration")]

import scenario_data  # noqa: E402
import synthetic_release  # noqa: E402

RELEASE_VARS = [f"DMS_GMP_{n}_{k}" for n in ("CATALOGUE", "TEMPLATE_REGISTRY", "POLICY") for k in ("PATH", "SHA256")]


def refuse(msg: str) -> None:
    print(f"REFUSED: {msg}", flush=True)
    sys.exit(2)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, required=True)
    ap.add_argument("--project-names", action="store_true", help="the project's own Arabic names instead of made-up ones")
    ap.add_argument("--manual", action="store_true", help="for the phone used by hand: the project's names, and a SYNTHETIC "
                                                          "release that treats all candidate foods as approved")
    a = ap.parse_args()
    if os.environ.get("DMS_GMP_INTEGRATION_TEST") != "1":
        refuse("set DMS_GMP_INTEGRATION_TEST=1 (local integration test only)")
    if len(os.environ.get("DMS_GMP_SERVICE_SECRET", "")) < 32:
        refuse("DMS_GMP_SERVICE_SECRET (>= 32 characters) must come from the process environment")
    if urlsplit(os.environ.get("DMS_SYSTEM_BACKEND_URL", "")).hostname != "127.0.0.1":
        refuse("DMS_SYSTEM_BACKEND_URL must be the local DMS test instance")

    import uvicorn

    from app.gmp.meal_plans import orchestrator, plan_store
    from app.gmp.meal_plans.state import GlucoseEvent
    from app.gmp.meal_plans.data_source import SystemBackendClient
    from app.gmp.meal_plans.identity import InvalidIdentity, VerifiedIdentity
    from app.main import app
    from app.routers import gmp_meal_plans as r
    from app.store import SqliteStore, StoreUnavailable, get_store

    faults = dict.fromkeys(("source_unavailable", "fail_commit", "store_down"), False)

    class Verifier:
        def verify(self, token):
            uid = scenario_data.token_uid(token)
            if uid is None:
                raise InvalidIdentity("invalid or expired token")
            return VerifiedIdentity(uid=uid, token=token)

    class Store(SqliteStore):
        """The real store; it only fails on request."""

        def _check(self):
            if faults["store_down"]:
                raise StoreUnavailable("test: storage unavailable")

        def get(self, *args):
            self._check()
            return super().get(*args)

        def query(self, *args, **kw):
            self._check()
            return super().query(*args, **kw)

        def create(self, coll, *args):
            self._check()
            if faults["fail_commit"] and coll == plan_store.STATES:
                raise StoreUnavailable("test: the plan could not be committed")
            return super().create(coll, *args)

    with tempfile.TemporaryDirectory(prefix="gmp_test_server_", ignore_cleanup_errors=True) as tmp:
        names = True
        if a.project_names or a.manual:                       # only the names; every setting of the release stays synthetic
            import dms_ml
            form = Path(dms_ml.__file__).resolve().parents[1] / "data/release/gmp_release_settings_v1.json"
            names = json.loads(form.read_text(encoding="utf-8"))["arabic_names"]
        files = synthetic_release.release_files(Path(tmp), arabic_names=names, treat_all_foods_as_approved=a.manual, **{
            "preservation.enabled": True, "preservation.accept_estimated_portions": True,
            "preservation.max_history_meals_per_type": 3, "variety.max_uses_in_window": 7})
        synthetic_release.register(files, os.environ.__setitem__, lambda table, k, v: table.__setitem__(k, v))
        released = {n: os.environ[n] for n in RELEASE_VARS}

        store = Store(str(Path(tmp) / "gmp.db"))
        source, nowhere = SystemBackendClient(), SystemBackendClient("http://127.0.0.1:9", timeout=1.0)
        app.dependency_overrides.update({
            get_store: lambda: store, r.get_token_verifier: lambda: Verifier(),
            r.get_data_source: lambda: nowhere if faults["source_unavailable"] else source,
            r.get_doctor_authority: lambda: nowhere if faults["source_unavailable"] else source})

        @app.post("/__e2e__/control")
        def control(source_unavailable: bool = False, broken_engine: bool = False, fail_commit: bool = False,
                    store_down: bool = False):
            faults.update(source_unavailable=source_unavailable, fail_commit=fail_commit, store_down=store_down)
            for name in RELEASE_VARS:             # "broken": no released inputs, as in the repository today
                os.environ.pop(name, None)
            if not broken_engine:
                os.environ.update(released)
            return faults

        @app.post("/__e2e__/critical/{uid}")
        def critical(uid: str, event_id: str):
            now = r.clock()
            out = orchestrator.handle_glucose_event(
                store, now=now, engine=orchestrator.production_engine_config(),
                bundle=source.fetch_bundle(VerifiedIdentity(uid=uid, token=f"it-{uid}")),
                event=GlucoseEvent(event_id=event_id, patient_id=uid, reading_id=f"rd-{event_id}",
                                   measured_at=now - timedelta(seconds=1), classification="critical",
                                   classification_source="SYNTHETIC classifier"))
            return {"kind": out.kind, "action": out.extra.get("action"), "detail": out.detail}

        if a.manual:
            print("SYNTHETIC RELEASE: all candidate foods are treated as approved. Nobody approved them.", flush=True)
        print(f"GMP TEST INSTANCE READY http://127.0.0.1:{a.port}", flush=True)
        uvicorn.run(app, host="127.0.0.1", port=a.port, log_level="warning")


if __name__ == "__main__":
    main()
