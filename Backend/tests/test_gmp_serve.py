"""The start command of the container (app/gmp/meal_plans/serve.py), as a real process on this computer: it refuses to
start with a wrong production configuration and serves with a right one. SYNTHETIC values only."""
from __future__ import annotations

import json
import os
import re
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import pytest

pytest.importorskip("dms_ml.meal_plan", reason="the ML meal-plan library is not on the path")

from test_gmp_preflight import _prod  # noqa: E402

BACKEND = Path(__file__).resolve().parents[1]


def _environment(settings):
    """This process's environment without any DMS setting, plus ``settings``."""
    import dms_ml
    env = {k: v for k, v in os.environ.items() if not k.startswith(("DMS_", "GMP_", "FIRESTORE_"))}
    return {**env, "PYTHONPATH": str(Path(dms_ml.__file__).resolve().parents[1]), **settings}


def _start(settings, *options):
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    return port, subprocess.Popen([sys.executable, "-m", "app.gmp.meal_plans.serve", "--port", str(port), *options],
                                  cwd=BACKEND, env=_environment(settings), stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE, text=True)


@pytest.mark.parametrize("over, named", [
    (None, "DMS_FIREBASE_PROJECT_ID"),                                           # nothing configured at all
    ({"DMS_GMP_DEMO_MODE": "1"}, "DMS_GMP_DEMO_MODE"),
    ({"DMS_GMP_SERVICE_SECRET": "short-secret-value"}, "DMS_GMP_SERVICE_SECRET"),
    ({"DMS_FIREBASE_PROJECT_ID": "dmsa-d5604"}, "DMS_GMP_PRODUCTION_PROJECT_APPROVED"),
    ({"FIRESTORE_EMULATOR_HOST": "127.0.0.1:8085"}, "FIRESTORE_EMULATOR_HOST"),
    ({"DMS_GMP_POLICY_PATH": "missing.json", "DMS_GMP_POLICY_SHA256": "0" * 64}, "POLICY"),
])
def test_production_does_not_start_with_a_missing_or_invalid_configuration(tmp_path, over, named):
    _, process = _start({} if over is None else _prod(tmp_path, **over))
    out, err = process.communicate(timeout=60)                                   # it ends by itself
    assert process.returncode == 1 and "not started" in err and "Uvicorn running" not in err
    report = json.loads(out)
    assert report["mode"] == "production" and any(named in e for e in report["errors"])
    assert "short-secret-value" not in out + err


@pytest.mark.parametrize("options", [[], ["--development"]], ids=["production", "development"])
def test_it_serves_with_a_complete_configuration_and_nothing_is_released(tmp_path, options):
    port, process = _start({} if options else _prod(tmp_path), *options)
    try:
        for _ in range(150):
            assert process.poll() is None, process.communicate()
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/gmp/health", timeout=5) as r:
                    health = json.loads(r.read())
                break
            except OSError:
                time.sleep(0.2)
        assert health["status"] == "ok" and health["production_inputs_ready"] is False
        # an oversized request over real HTTP, without a declared length: refused, and the service goes on
        import http.client
        c = http.client.HTTPConnection("127.0.0.1", port, timeout=30)
        try:
            c.request("POST", "/gmp/internal/glucose-events", body=(b"x" * 100_000 for _ in range(55)),
                      headers={"Content-Type": "application/json"}, encode_chunked=True)
            assert c.getresponse().status == 413
        except ConnectionError:
            pass                                      # it stopped reading and closed the connection: also a refusal
        finally:
            c.close()
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/gmp/health", timeout=5) as r:
            assert r.status == 200
    finally:
        process.terminate()
        process.communicate(timeout=30)


def test_the_container_uses_this_start_command_with_the_production_rules():
    commands = re.findall(r"^CMD (\[.*\])$", (BACKEND / "Dockerfile").read_text(encoding="utf-8"), re.M)
    assert [json.loads(c) for c in commands] == [
        ["python", "-m", "app.gmp.meal_plans.serve", "--host", "0.0.0.0"]]


@pytest.mark.parametrize("variable, options, port", [
    (None, [], 8000), ("", [], 8000), ("10000", [], 10000), ("10000", ["--port", "8123"], 8123)])
def test_the_port_is_the_one_the_host_expects(monkeypatch, variable, options, port):
    import uvicorn
    from app.gmp.meal_plans import serve
    monkeypatch.delenv("PORT", raising=False)
    if variable is not None:
        monkeypatch.setenv("PORT", variable)
    started = []
    monkeypatch.setattr(uvicorn, "run", lambda *a, **kw: started.append((kw["host"], kw["port"])))
    assert serve.main(["--development", "--host", "0.0.0.0", *options]) == 0
    assert started == [("0.0.0.0", port)]


def test_a_port_that_is_not_a_number_stops_the_start():
    process = subprocess.run([sys.executable, "-m", "app.gmp.meal_plans.serve", "--development"], cwd=BACKEND,
                             env=_environment({"PORT": "tcp://10.0.0.1:80"}), capture_output=True, text=True, timeout=60)
    assert process.returncode == 2 and "--port" in process.stderr
