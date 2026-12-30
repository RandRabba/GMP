"""Starts the service only after the configuration check has passed (the container's start command).

    python -m app.gmp.meal_plans.serve [--development] [--host 127.0.0.1] [--port N]

Without --port, the port is the variable PORT (hosts such as Render set it), else 8000.

Any error of preflight.py stops the start with exit status 1, before a port is opened; its report names the variables,
never their values. --development applies the development rules of the check (local work, tests)."""
from __future__ import annotations

import argparse
import os
import sys

from . import preflight

KEEP_ALIVE_SECONDS = 75     # longer than apps and common load balancers keep an idle connection (uvicorn's default, 5 s,
#                             breaks a request that is sent on a connection idle for longer: "connection reset")


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(prog="python -m app.gmp.meal_plans.serve")
    p.add_argument("--development", action="store_true")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=os.environ.get("PORT") or "8000")
    a = p.parse_args(argv)
    problem = preflight.main(["--development"] if a.development else [])
    if problem:
        print("GMP: not started, see the errors above", file=sys.stderr)
        return problem
    sys.stdout.flush()
    import uvicorn
    uvicorn.run("app.main:app", host=a.host, port=a.port, timeout_keep_alive=KEEP_ALIVE_SECONDS)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
