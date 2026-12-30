# slo-api: project report

**Author:** Ahmed Yassine Laabidi, 3rd year Computer Engineering, ENICarthage
**Repository:** https://github.com/ahmedabidi450/slo-api
**Image:** `ghcr.io/ahmedabidi450/slo-api` (public)

## 1. Goal and architecture

slo-api is a REST API that computes SRE error budgets and the yearly cost of risks, with the formulas of the *Introduction to DevOps* course. It is deliberately small (149 lines of Python, checked by the CI), so the work focuses on the DevOps chain around it.

```
issue -> branch -> commits (hooks: ruff, gitleaks) -> pull request
      -> CI: lint + tests | Bandit + pip-audit | gitleaks
      -> build image -> temporary kind cluster -> smoke test -> OWASP ZAP
      -> push to ghcr.io (main only, tag = commit SHA)
```

The API is stateless: no database and nothing kept in memory. Kubernetes can run two replicas, kill any of them and replace pods without losing data.

## 2. Tools and why they were chosen

| Need | Tool | Reason |
| --- | --- | --- |
| API | FastAPI, Pydantic | Invalid input returns 422 automatically; OpenAPI is generated and used by ZAP |
| Tests | pytest | 25 tests, 99 % coverage; the course values (525.6, 21.6, 210) are tested |
| Hooks | pre-commit, ruff, gitleaks | Problems are stopped before the commit exists |
| CI/CD | GitHub Actions | Runs on every PR and on `main`; four required jobs protect `main` |
| Container | Docker (Python slim) | Dependencies copied before the code (layer cache), non-root user |
| Local stack | Docker Compose | API, Prometheus, Grafana and Jaeger with one command |
| Orchestration | Kubernetes with kind | A real cluster on a laptop and in the CI, free and disposable |

Library, image and action versions are pinned; third-party actions are pinned by commit SHA.

## 3. Observability

- **Metrics:** `http_requests_total` (Counter) and `http_request_duration_seconds` (Histogram). The `path` label is the route template, never the raw URL, so the number of series stays bounded.
- **Logs:** one JSON line per request on stdout, with level ERROR and the stack trace for 5xx.
- **Traces:** OpenTelemetry, one span per request and one manual span around each calculation, sent to Jaeger. The same `trace_id` is in the log, in the `X-Trace-Id` header and in Jaeger.
- **Dashboard and alerts:** Grafana shows requests/s, 5xx ratio and p95 latency. Prometheus holds the course alert (more than 5 % of 5xx for 10 minutes) and a demo copy with a 1-minute window.
- **Alert test:** in a 150-second run, 254 of 1,749 requests failed (14.5 % over the whole run). The demo alert fired and showed 13.7 %, because it only measures the last minute. The 10-minute alert stayed pending, as expected.

Screenshots, logs and metrics are in `docs/evidence/`.

## 4. Security

| Check | Result |
| --- | --- |
| SAST (Bandit) | No issues |
| Dependency audit (pip-audit, not SAST) | No known vulnerabilities |
| Secrets (gitleaks, full history) | No leaks |
| DAST (OWASP ZAP on the app deployed in kind) | First run: 2 warnings (missing `X-Content-Type-Options` and `Cross-Origin-Resource-Policy`). Fixed in the code, with a test. Second run: 0 warnings, 123 rules passed |

The remaining informational alerts are justified in `docs/security.md`. The container runs as a non-root user with a read-only filesystem, no Linux capabilities and no privilege escalation. Only the `publish` job may write packages; it uses the automatic `GITHUB_TOKEN`, so no password is stored.

## 5. Kubernetes

The Deployment runs 2 replicas with a rolling update, liveness and readiness probes, and CPU and memory limits. A ClusterIP Service spreads the traffic over the pods.

- **Self-healing:** after a pod was deleted, its replacement was running about one second later.
- **Rollback:** `rollout undo` brought the previous version back.
- **Zero-downtime update:** at first, 3 of 275 requests failed during a rolling restart, because a stopping pod still received traffic. A 5-second `preStop` sleep fixed it: 0 errors in two runs of more than 300 requests.

## 6. Problems met

- The CI could not import `app`, because `pytest` was not run as it was locally. Fixed with `pythonpath` in `pyproject.toml`.
- Running Compose, kind and other projects together exhausted the laptop's memory. They now run one after the other.
- The project moved to a new GitHub repository on 2026-12-29. The first pull requests and CI runs are in the previous, private one.

## 7. Lessons learned

_To be written by the author._
