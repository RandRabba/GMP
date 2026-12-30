"""The container image without Docker: what the Dockerfile puts into it is put into a folder here, and the service runs from
that folder alone. A module, data file or package that the image would lack fails here, not at the first deployment.

NOT covered: the build itself, the Linux packages' behaviour and the base image. The CI job "Container image" does that."""
from __future__ import annotations

import fnmatch
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import pytest

from test_gmp_preflight import _prod

BACKEND = Path(__file__).resolve().parents[1]
REPOSITORY = BACKEND.parent                                                        # the folder the image is built from
DOCKERFILE = (BACKEND / "Dockerfile").read_text(encoding="utf-8").replace("\\\n", " ")
LOCK = (BACKEND / "requirements.lock.txt").read_text(encoding="utf-8").replace("\\\n", " ")
IGNORE = [line for line in (REPOSITORY / ".dockerignore").read_text(encoding="utf-8").splitlines()
          if line and not line.startswith("#")]


def _name(text: str) -> str:
    return re.sub(r"[-_.]+", "-", text).lower()


def _locked() -> dict[str, tuple[str, list[str]]]:
    out = {}
    for line in LOCK.splitlines():
        if line and not line.startswith("#"):
            name, version, rest = re.fullmatch(r"([a-z0-9-]+)==(\S+)((?:\s+--hash=sha256:[0-9a-f]{64})+)\s*", line).groups()
            assert name not in out, name
            out[name] = (version, rest.split())
    return out


def _sent(path: str) -> bool:
    """Is this file of the repository sent to the build? (.dockerignore: the last matching line decides; a line also matches
    everything below a folder)"""
    parts, sent = path.split("/"), True
    for line in IGNORE:
        keep, pattern = line.startswith("!"), line.lstrip("!")
        above = ["/".join(parts[:n]) for n in range(1, len(parts) + 1)]
        if pattern.startswith("**/"):
            hit = any(fnmatch.fnmatchcase(p, pattern[3:]) for p in parts)
        else:
            hit = any(a.count("/") == pattern.count("/") and all(
                map(fnmatch.fnmatchcase, a.split("/"), pattern.split("/"))) for a in above)
        if hit:
            sent = keep
    return sent


def _copies(dockerfile: str) -> list[tuple[list[str], str]]:
    lines = [args.split() for args in re.findall(r"^COPY (.+)$", dockerfile, re.M)]
    assert not [w for words in lines for w in words if w.startswith("--")]            # no option this file does not know
    return [(words[:-1], words[-1]) for words in lines]


def _build(root: Path, context: Path = REPOSITORY, dockerfile: str = DOCKERFILE, sent=_sent):
    """The folders of the image, made from the COPY lines. -> (root, working folder, PYTHONPATH inside the root)"""
    inside = lambda p: root / p.lstrip("/")                                                          # noqa: E731
    workdir = inside(re.search(r"^WORKDIR (\S+)$", DOCKERFILE, re.M)[1])
    workdir.mkdir(parents=True)
    for names, target in _copies(dockerfile):
        to = inside(target) if target.startswith("/") else workdir / target
        for name in names:
            found = context / name
            assert found.exists(), f"the Dockerfile copies {name}, which does not exist"
            if found.is_dir():
                def skip(folder, entries):
                    rel = Path(folder).relative_to(context)
                    return [e for e in entries if (Path(folder) / e).is_file() and not sent((rel / e).as_posix())]
                shutil.copytree(found, to, ignore=skip, dirs_exist_ok=True)
            else:
                assert sent(name), f"{name} is copied by the Dockerfile but excluded by .dockerignore"
                shutil.copy(found, to)
    return root, workdir, inside(re.search(r"^ENV PYTHONPATH=(\S+)$", DOCKERFILE, re.M)[1])


@pytest.fixture(scope="module")
def image(tmp_path_factory):
    return _build(tmp_path_factory.mktemp("image"))


def _run(image, args, settings=None, **kw):
    _, workdir, python_path = image
    env = {k: v for k, v in os.environ.items() if not k.startswith(("DMS_", "GMP_", "FIRESTORE_", "PYTHON"))
           and k != "PORT"}
    return subprocess.Popen([sys.executable, *args], cwd=workdir, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                            env={**env, "PYTHONPATH": str(python_path), "PYTHONDONTWRITEBYTECODE": "1", **(settings or {})},
                            **kw)


def test_the_base_image_and_every_package_are_fixed():
    assert re.findall(r"^FROM (\S+)$", DOCKERFILE, re.M) and all(
        re.fullmatch(r"python:3\.12\S*@sha256:[0-9a-f]{64}", f) for f in re.findall(r"^FROM (\S+)", DOCKERFILE, re.M))
    installs = re.findall(r"pip install (.+?)(?:&&|$)", DOCKERFILE, re.M)
    assert len(installs) == 1 and installs[0].split() == [
        "--no-cache-dir", "--no-deps", "--only-binary=:all:", "--require-hashes", "-r", "requirements.lock.txt"]


def test_the_image_has_the_tested_versions_and_no_test_tools():
    tested = dict(line.split("==") for line in (BACKEND / "constraints.txt").read_text(encoding="utf-8").splitlines()
                  if line and not line.startswith("#"))
    tested = {_name(k): v for k, v in tested.items()}
    locked = _locked()
    assert {n: v for n, (v, _) in locked.items()} == {n: tested.get(n) for n in locked}
    runtime, _, tests = (BACKEND / "requirements.txt").read_text(encoding="utf-8").partition("\n# tests")
    names = lambda text: {_name(m) for m in re.findall(r"^([A-Za-z][\w-]*)", text, re.M)}                 # noqa: E731
    assert names(runtime) and names(runtime) <= set(locked)
    assert names(tests) == {"pytest"} and not {"pytest", "colorama"} & set(locked)


def test_every_package_the_locked_ones_need_on_linux_is_locked_too():
    """pip runs with --no-deps: a missing one would only be noticed in the image. Read from the packages installed here."""
    from importlib.metadata import requires
    from packaging.requirements import Requirement
    linux = {"sys_platform": "linux", "platform_system": "Linux", "os_name": "posix", "python_version": "3.12",
             "python_full_version": "3.12.16", "platform_python_implementation": "CPython",
             "implementation_name": "cpython", "platform_machine": "x86_64"}
    locked, todo, seen = _locked(), [], set()
    todo = [(name, ("",)) for name in locked]
    while todo:
        name, extras = todo.pop()
        if (name, extras) in seen:
            continue
        seen.add((name, extras))
        assert name in locked, f"{name} is needed but not in requirements.lock.txt"
        for text in requires(name) or []:
            r = Requirement(text)
            if r.marker is None or any(r.marker.evaluate({**linux, "extra": e}) for e in extras):
                assert r.specifier.contains(locked.get(_name(r.name), ("0", 0))[0], prereleases=True), text
                todo.append((_name(r.name), ("", *sorted(r.extras))))


def test_local_secrets_and_databases_never_reach_the_image():
    for path in (".env", ".jwt_secret", "dms.sqlite", "key.json", "tests/conftest.py", "app/.env", "app/.env.local",
                 "app/gmp/.jwt_secret", "app/x.sqlite3", "app/my-service-account.json", "app/gmp/server.pem",
                 "app/a-firebase-adminsdk-b.json", "app/__pycache__/main.cpython-312.pyc", "app/gmp-firebase-key.json"):
        assert not _sent(f"Backend/{path}"), path
    for path in (".env", "gmp-firebase-key.json", "any-other-name", ".git/config", "ML/key.json", "ML/dms_ml/.env",
                 "Patient_App/pubspec.yaml", "Backend/requirements.lock.txt.bak"):
        assert not _sent(path), path
    ours = [p.relative_to(REPOSITORY).as_posix() for folder in (BACKEND / "app", REPOSITORY / "ML" / "dms_ml")
            for p in folder.rglob("*") if p.is_file() and "__pycache__" not in p.parts]
    assert len(ours) > 50 and "Backend/app/gmp/contracts/config/clinical_safety_config.json" in ours
    assert [p for p in ours if not _sent(p)] == []                                # and nothing of the app is left out


def test_a_secret_file_the_host_puts_into_the_build_folder_is_not_in_the_image(tmp_path):
    """Render copies the secret files of a service into the root of the build folder. Here with a DUMMY file."""
    assert _copies(DOCKERFILE) == [(["Backend/requirements.lock.txt"], "./"), (["ML/dms_ml"], "/srv/ml/dms_ml"),
                                   (["Backend/app"], "./app")]                    # named paths only
    assert not re.search(r"^ADD |type=secret|/etc/secrets/\w", DOCKERFILE, re.M)
    context, dummy = tmp_path / "context", "DUMMY-SECRET-NOT-A-REAL-KEY"
    for name in ("Backend/requirements.lock.txt", "Backend/app/main.py", "ML/dms_ml/__init__.py"):
        (context / name).parent.mkdir(parents=True)
        (context / name).write_text("# ordinary file", encoding="utf-8")
    for name in ("gmp-firebase-key.json", ".env", "a-name-nobody-thought-of", "Backend/app/gmp-firebase-key.json",
                 "ML/dms_ml/.env"):
        (context / name).write_text(dummy, encoding="utf-8")

    def leaked(name, **kw):
        root = _build(tmp_path / name, context, **kw)[0]
        files = [p for p in root.rglob("*") if p.is_file()]
        assert len(files) >= 3
        return {p.name for p in files if dummy in p.read_text(encoding="utf-8")}

    assert leaked("image") == set()
    everything = re.sub(r"^COPY Backend/app .*$", "COPY . ./app", DOCKERFILE, flags=re.M)
    assert leaked("careless copy", dockerfile=everything) == set()                # .dockerignore alone is enough here too
    assert "a-name-nobody-thought-of" in leaked("no protection", dockerfile=everything, sent=lambda p: True)


def test_the_service_user_is_not_root_and_may_read_the_secret_files_of_the_host():
    assert re.findall(r"^USER (\S+)$", DOCKERFILE, re.M) == ["gmp"]
    assert "groupadd --gid 1000 " in DOCKERFILE and re.search(r"useradd .*--uid 10001 --groups 1000 gmp ", DOCKERFILE)


def test_every_module_can_be_imported_from_the_image_alone(image):
    code = ("import importlib, json, pkgutil, sys, app, dms_ml\n"
            "names = [m.name for p in (app, dms_ml) for m in pkgutil.walk_packages(p.__path__, p.__name__ + '.')]\n"
            "[importlib.import_module(n) for n in names if not n.endswith('__main__')]\n"
            "print(json.dumps([names, [m.__file__ for n, m in sys.modules.items() "
            "if n.split('.')[0] in ('app', 'dms_ml') and getattr(m, '__file__', None)]]))")
    p = _run(image, ["-c", code], {"DMS_JWT_SECRET": "synthetic-jwt-secret-for-the-image-test-only"})
    out, err = p.communicate(timeout=120)
    assert p.returncode == 0, err
    names, files = json.loads(out.splitlines()[-1])
    assert len(names) > 60 and files and all(Path(f).resolve().is_relative_to(image[0].resolve()) for f in files)


@pytest.mark.parametrize("production", [True, False], ids=["production", "development"])
def test_the_image_starts_with_its_own_command_and_is_healthy(image, tmp_path, production):
    command = json.loads(re.search(r"^CMD (\[.*\])$", DOCKERFILE, re.M)[1])
    health = re.search(r"HEALTHCHECK.*? CMD python -c \"(.+)\"$", DOCKERFILE, re.M)[1]
    assert command[0] == "python" and "--port" not in command and "(os.environ.get('PORT') or '8000')" in health
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = str(s.getsockname()[1])                                             # 8000 may be in use on this computer
    settings = _prod(tmp_path) if production else {"DMS_SQLITE_PATH": str(tmp_path / "x.sqlite")}
    p = _run(image, [*command[1:], *([] if production else ["--development"])],
             {**settings, "PORT": port, "DMS_JWT_SECRET": "synthetic-jwt-secret-for-the-image-test-only"})
    try:
        for _ in range(150):
            assert p.poll() is None, p.communicate()
            check = _run(image, ["-c", health], {"PORT": port})
            check.communicate(timeout=30)
            if check.returncode == 0:
                break
            time.sleep(0.2)
        assert check.returncode == 0                                               # the image's own health check
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/gmp/health", timeout=10) as r:
            assert json.loads(r.read())["production_inputs_ready"] is False
    finally:
        p.terminate()
        p.communicate(timeout=30)


def test_the_image_does_not_start_without_a_configuration(image):
    p = _run(image, json.loads(re.search(r"^CMD (\[.*\])$", DOCKERFILE, re.M)[1])[1:])
    out, err = p.communicate(timeout=60)
    assert p.returncode == 1 and "not started" in err and json.loads(out)["ok"] is False
