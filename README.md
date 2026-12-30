# slo-api

[![CI](https://github.com/ahmedabidi450/slo-api/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/ahmedabidi450/slo-api/actions/workflows/ci.yml)

A small REST API that computes SRE **error budgets** and the yearly cost of **risks**, built to practice a full DevOps chain: tests, CI, Docker, observability, Kubernetes, security scans and delivery.

The topic comes from the *Introduction to DevOps* course (SLI / SLO / SLA, risk analysis).

## What it does

| Route | Purpose |
| --- | --- |
| `POST /error-budget` | `slo_percent` and `period_days` → allowed minutes of downtime |
| `POST /risks/assess` | an SLO and a list of risks → bad minutes per year, yearly budget, `within_budget` |
| `GET /healthz` | liveness probe |
| `GET /readyz` | readiness probe |
| `GET /metrics` | Prometheus metrics |
| `GET /debug/fail` | returns 500 **only** when `ENABLE_DEBUG_FAIL=true`, otherwise 404 (demo feature flag) |

Formulas:

- error budget (minutes) = `period_days × 1440 × (1 − slo_percent / 100)`
- bad minutes per year = `(TTD + TTR) × frequency per year × % users affected`

The API is **stateless** (no database, nothing kept in memory), so any replica can answer any request. All the Python in `app/` stays under 150 lines, and the CI checks it.

## Architecture

```
                         GitHub Actions (every PR and every push to main)
  lint + tests ─┐
  Bandit + pip-audit ─┼─► build image ─► temporary kind cluster ─► smoke test ─► OWASP ZAP ─► push to ghcr.io
  gitleaks ─────┘         (tag = commit SHA)                                                    (main only)

  Local run with Docker Compose                     Local run with kind (Kubernetes)
  ┌─────────┐ scrape /metrics ┌────────────┐        Namespace slo-api
  │   api   │◄────────────────│ Prometheus │        Service (ClusterIP :80)
  │  :8000  │                 │ + alerts   │            │
  └────┬────┘                 └─────┬──────┘        ┌───┴────┐
       │ OTLP traces                │               Pod      Pod      (Deployment, 2 replicas,
       ▼                            ▼                                  rolling update, probes,
  ┌─────────┐                 ┌─────────┐                              non-root, read-only FS)
  │ Jaeger  │◄────────────────│ Grafana │
  └─────────┘                 └─────────┘
```

| Folder / file | Content |
| --- | --- |
| `app/main.py` | routes, input models (Pydantic), calculations, security headers |
| `app/observability.py` | Prometheus metrics, JSON logs, OpenTelemetry traces |
| `tests/` | unit tests, route tests, observability tests (pytest) |
| `Dockerfile`, `.dockerignore` | slim, non-root image |
| `docker-compose.yml`, `observability/` | API + Prometheus + Grafana + Jaeger, alert rules, provisioned dashboard |
| `k8s/` | Namespace, Deployment, Service |
| `.github/workflows/ci.yml` | the CI/CD pipeline |
| `.pre-commit-config.yaml` | ruff and gitleaks hooks |
| `scripts/traffic.py` | traffic generator (errors included) |
| `docs/` | report, presentation plan, security results, evidence |

## Requirements

Git, Python 3.14, Docker (with Compose), kind and kubectl. Commands are written for PowerShell on Windows; on Linux or macOS use `.venv/bin/` instead of `.venv\Scripts\`.

## Run locally with Python

```powershell
git clone https://github.com/ahmedabidi450/slo-api.git
cd slo-api
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest --cov=app
.\.venv\Scripts\python.exe -m uvicorn app.main:app --port 8000
```

Interactive documentation: http://localhost:8000/docs

## Example requests

In a second terminal (`curl.exe` is the real curl on Windows):

```powershell
curl.exe -s -X POST localhost:8000/error-budget -H "Content-Type: application/json" -d '{\"slo_percent\": 99.9, \"period_days\": 365}'
# {"slo_percent":99.9,"period_days":365.0,"error_budget_minutes":525.6}

curl.exe -s -X POST localhost:8000/risks/assess -H "Content-Type: application/json" -d '{\"slo_percent\": 99.9, \"risks\": [{\"name\": \"bad deploy\", \"ttd_minutes\": 5, \"ttr_minutes\": 30, \"frequency_per_year\": 12, \"users_affected_percent\": 50}]}'
# {"bad_minutes_per_year":210.0,"yearly_budget_minutes":525.6,"within_budget":true}

curl.exe -s -o NUL -w "%{http_code}`n" -X POST localhost:8000/error-budget -H "Content-Type: application/json" -d '{\"slo_percent\": 150, \"period_days\": 30}'
# 422  (invalid input)

curl.exe -s localhost:8000/healthz
# {"status":"ok"}
```

## Run with Docker

```powershell
docker build -t slo-api:local .
docker run --rm -p 8000:8000 slo-api:local
```

## Run the observability stack (Docker Compose)

```powershell
docker compose up -d --build
.\.venv\Scripts\python.exe scripts\traffic.py --seconds 150 --error-ratio 0.15
```

| Tool | URL | What to look at |
| --- | --- | --- |
| Grafana | http://localhost:3000 → Dashboards → slo-api | requests/s, 5xx ratio, p95 latency |
| Prometheus | http://localhost:9090/alerts | `HighHttpErrorRateDemo` fires after about 2 minutes |
| Jaeger | http://localhost:16686 → service `slo-api` | a `POST /error-budget` trace with its `compute_error_budget` span |
| API logs | `docker compose logs api` | one JSON line per request, with the same `trace_id` as in Jaeger |

Grafana needs about a minute on its first start before it answers. `ENABLE_DEBUG_FAIL=true` is set in the Compose file only, so the traffic script can create 500 errors. Stop everything with `docker compose down`.

## Deploy to Kubernetes (kind)

```powershell
kind create cluster --name slo-api
docker build -t slo-api:local .
kind load docker-image slo-api:local --name slo-api
kubectl apply -f k8s/namespace.yaml
kubectl apply -f k8s/
kubectl -n slo-api rollout status deployment/slo-api
kubectl -n slo-api port-forward svc/slo-api 18080:80
```

Then, in another terminal:

```powershell
curl.exe -s -X POST localhost:18080/error-budget -H "Content-Type: application/json" -d '{\"slo_percent\": 99.9, \"period_days\": 365}'
```

After rebuilding the image under the same `slo-api:local` tag, `kubectl apply` reports `unchanged`: load the image again and run `kubectl -n slo-api rollout restart deployment/slo-api` so the pods use it.

Remove the cluster with `kind delete cluster --name slo-api`.

## CI/CD and image

- Pipeline: [`.github/workflows/ci.yml`](.github/workflows/ci.yml), runs on every pull request and on `main`. The four jobs (`lint-test`, `sast`, `gitleaks`, `deploy-dast`) are required before a merge.
- Security results and the reason for every accepted alert: [`docs/security.md`](docs/security.md).
- Image: on `main`, a separate `publish` job pushes the image that was just tested and scanned to GitHub Container Registry, tagged with the commit SHA. It is the only job with `packages: write`, and it logs in with the automatic `GITHUB_TOKEN`.
- The image is public, no account needed:

```powershell
$sha = git rev-parse origin/main      # the image tag is the commit SHA
docker pull "ghcr.io/ahmedabidi450/slo-api:$sha"
docker run --rm -p 8000:8000 "ghcr.io/ahmedabidi450/slo-api:$sha"
```

## Documentation

- [Report](docs/report.md)
- [Report (PDF)](docs/report.pdf)
- [Slides](docs/presentation.pptx) and [presentation plan](docs/presentation.md)
- [Security results](docs/security.md)
- Evidence in [`docs/evidence/`](docs/evidence): [Grafana dashboard](docs/evidence/grafana-dashboard.png), [firing alert](docs/evidence/prometheus-alert.png), [Jaeger trace](docs/evidence/jaeger-trace.png), [green CI run](docs/evidence/ci-green.png), [JSON logs](docs/evidence/api-logs.jsonl), [metrics](docs/evidence/metrics.txt), [pod self-healing](docs/evidence/kubernetes-self-healing.txt), [SAST and DAST reports](docs/evidence/scans)
