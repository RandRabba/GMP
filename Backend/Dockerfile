# GMP Backend container (platform-neutral; not deployed - see DEPLOYMENT.md). From the repository folder:
#   docker build --build-context ml=ML -t gmp-backend Backend
# Base image fixed by digest (Python 3.12.16, Debian trixie, read on 2026-12-30): the same build gives the same system. It
# therefore gets no security updates by itself: DEPLOYMENT.md, section 3, says how to renew it.
FROM python:3.12-slim@sha256:df5f432ededef71dda688441d1e57f631b2427541ac6cce5cf65da41745d3f76

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /srv/app

# Exactly the versions the tests ran with, without the test tools; pip refuses any file with another SHA-256
COPY requirements.lock.txt ./
RUN pip install --no-cache-dir --no-deps --only-binary=:all: --require-hashes -r requirements.lock.txt && pip check

# The meal-plan library (dms_ml) from the authoritative ML repository, imported in-process.
COPY --from=ml dms_ml /srv/ml/dms_ml
ENV PYTHONPATH=/srv/ml

COPY app ./app

RUN useradd --create-home --uid 10001 gmp && chown -R gmp /srv
USER gmp

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/gmp/health', timeout=4).status == 200 else 1)"

# Checks the production configuration first and does not start when it is missing or invalid.
CMD ["python", "-m", "app.gmp.meal_plans.serve", "--host", "0.0.0.0", "--port", "8000"]
