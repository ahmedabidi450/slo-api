# slo-api: project report

**Author:** Ahmed Abidi, 3rd year Computer Engineering, ENICarthage
**Repository:** https://github.com/ahmedabidi450/slo-api

## 1. Goal and architecture

slo-api is a REST API that computes SRE error budgets and the yearly cost of risks, using the formulas of the *Introduction to DevOps* course. The application is deliberately small (149 lines of Python, checked by the CI) so that the work focuses on the DevOps chain around it.

```
issue → branch → commits (pre-commit: ruff, gitleaks) → pull request
      → CI: lint + tests | Bandit + pip-audit | gitleaks
      → build image (tag = commit SHA) → temporary kind cluster → smoke test → OWASP ZAP
      → push to Docker Hub (main only)
```

The API is stateless: no database and nothing kept in memory. This lets Kubernetes run two replicas behind one Service, kill any of them, and replace pods during an update without losing data.

## 2. Tools and why they were chosen

| Need | Tool | Reason |
| --- | --- | --- |
| API and validation | FastAPI, Pydantic | Input rules are declared on the model; invalid input returns 422 automatically; OpenAPI is generated (used by ZAP) |
| Tests | pytest, pytest-cov | 25 tests, 99 % coverage; the course's control values (525.6, 21.6, 210) are tested |
| Hooks | pre-commit with ruff and gitleaks | Problems are stopped before the commit exists |
| CI/CD | GitHub Actions | Runs on every PR and on `main`; four required jobs protect `main` |
| Container | Docker (`python:3.14.11-slim`) | Dependencies copied before the code for layer caching, non-root user, exec-form `CMD` |
| Local stack | Docker Compose | API, Prometheus, Grafana and Jaeger with one command |
| Orchestration | Kubernetes with kind | A real cluster on a laptop and in the CI, free and disposable |

Every library, image and action version is pinned; third-party actions are pinned by full commit SHA and images by digest.

## 3. Observability

- **Metrics:** `http_requests_total` (Counter: method, path, status) and `http_request_duration_seconds` (Histogram). The `path` label is the route template, never the raw URL, so unknown URLs all go under `unmatched` and the number of series stays bounded.
- **Logs:** one JSON line per request on stdout (timestamp, level, method, path, status, duration_ms, trace_id), with level ERROR and the stack trace for 5xx.
- **Traces:** OpenTelemetry, one span per request (created by FastAPI) and one manual span around each calculation, exported over OTLP to Jaeger only when `OTEL_EXPORTER_OTLP_ENDPOINT` is set.
- Probes and `/metrics` produce no logs and no traces.
- **Correlation:** the same `trace_id` appears in the log line, in the `X-Trace-Id` response header and in Jaeger.
- **Dashboard and alert:** the Grafana dashboard (requests/s, 5xx ratio, p95 latency) is provisioned from a file. Prometheus holds the course alert (more than 5 % of 5xx for 10 minutes) and a clearly named demo copy with a 1-minute window.
- **Verified:** a 150-second traffic run with 14.5 % errors made the demo alert fire, while the 10-minute alert stayed pending.

## 4. Security

| Check | Result |
| --- | --- |
| SAST (Bandit) | No issues |
| Dependency audit (pip-audit, not SAST) | No known vulnerabilities |
| Secrets (gitleaks, full history, also as a pre-commit hook) | No leaks |
| DAST (OWASP ZAP API scan against the app deployed in kind) | First run: 2 warnings, missing `X-Content-Type-Options` and `Cross-Origin-Resource-Policy`. Fixed in code with a middleware and a test. Second run: 0 warnings, 123 rules passed |

The remaining informational ZAP alerts are justified one by one in `docs/security.md`. Hardening in the image and in Kubernetes:
- non-root user (uid 10001);
- read-only root filesystem;
- all Linux capabilities dropped;
- no privilege escalation;
- seccomp `RuntimeDefault`;
- the `/debug/fail` feature flag is off outside the Compose demo.

The Docker Hub token is a GitHub secret, set by the author and never written in the code.

## 5. Kubernetes

The Deployment runs 2 replicas with a rolling update (`maxUnavailable: 0`, `maxSurge: 1`), liveness and readiness probes, and CPU and memory requests and limits. A ClusterIP Service spreads the traffic over the pods: 20 requests were split 10 / 10. These behaviors were demonstrated:

- **Self-healing:** after a pod was deleted, the ReplicaSet created a replacement in about one second.
- **Rollout and rollback:** `rollout restart` created a new ReplicaSet, and `rollout undo` scaled the previous one back up.
- **Zero-downtime update:** during a rolling restart, 3 of 275 requests first failed, because a stopping pod still received traffic for a moment. A 5-second `preStop` sleep fixed it: 0 errors in two runs of more than 300 requests.

## 6. Problems met during the project

- The CI could not import `app` because pytest was run differently than locally (`pytest` vs `python -m pytest`). Fixed with `pythonpath` in `pyproject.toml`.
- The 150-line limit required simplifying the code, and led to using FastAPI's built-in request spans instead of a custom one.
- Running Docker Compose, a kind cluster and other projects' containers at the same time exhausted the laptop's memory and froze Docker. The fix was to run Compose and kind one after the other.
- pip-audit writes no report file when it finds nothing, which made the job fail. The step now uses `tee`, with `pipefail` so that real findings are never hidden.

## 7. Lessons learned

> TODO(Ahmed): write 2 or 3 real lessons in your own words (what was hardest to understand, what surprised you, what you would do differently).

- TODO(Ahmed)
- TODO(Ahmed)
- TODO(Ahmed)
