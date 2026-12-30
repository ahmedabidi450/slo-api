# Presentation plan (about 10 minutes)

## Before the presentation (15 minutes before)

```powershell
docker ps                                         # stop what is not needed, to free memory
cd slo-api; git switch main; git pull
docker compose up -d --build
.\.venv\Scripts\python.exe scripts\traffic.py --seconds 600 --error-ratio 0.15   # leave it running in its own terminal
```
Open these tabs:
- Grafana: http://localhost:3000/d/slo-api
- Prometheus: http://localhost:9090/alerts
- Jaeger: http://localhost:16686
- GitHub: the latest green CI run and the pull requests
- The ZAP report: `docs/evidence/scans/zap-after-fix/report_html.html`

The demo alert fires after about 2 minutes of traffic, so start the traffic before you go on stage.

## Timed plan

| Time | Part | What to show / say |
| --- | --- | --- |
| 0:00 - 1:00 | Problem | Error budget and risk formulas from the course; why a tiny API: the focus is the DevOps chain |
| 1:00 - 2:00 | Organization | Issues, one short branch and one PR per task, protected `main` with 4 required checks |
| 2:00 - 3:30 | API and tests | `POST /error-budget` → 525.6; invalid input → 422; 25 tests, 99 % coverage, 149 lines checked by the CI |
| 3:30 - 5:00 | CI/CD | The pipeline diagram, then a real green run: lint-test, sast, gitleaks, deploy-dast, publish (main only); image on ghcr.io tagged with the SHA |
| 5:00 - 7:00 | Observability (live) | Grafana dashboard; Prometheus alert FIRING; copy a `trace_id` from `docker compose logs api` and open it in Jaeger |
| 7:00 - 8:30 | Kubernetes (live) | `kubectl get pods`, delete a pod, watch it come back; mention the rollout and preStop measurements |
| 8:30 - 9:30 | Security | ZAP before/after (2 warnings → 0), Bandit and pip-audit clean, gitleaks; `docs/security.md` |
| 9:30 - 10:00 | Wrap-up | Lessons learned (from the report), then questions |

## Demo script, command by command

Observability (Compose is running):
```powershell
curl.exe -s -i -X POST localhost:8000/error-budget -H "Content-Type: application/json" -d '{\"slo_percent\": 99.9, \"period_days\": 365}'
```
Point at the `X-Trace-Id` header, then:
```powershell
docker compose logs api --tail 5
```
Find the same `trace_id` in the JSON log. In Jaeger: Search → paste the trace id in "Trace ID" (top) → show `POST /error-budget` → `compute_error_budget`.

Kubernetes (switch over first, so both stacks never run together):
```powershell
docker compose down
docker start slo-api-control-plane
kubectl config use-context kind-slo-api
kubectl -n slo-api get pods
kubectl -n slo-api delete pod <one-pod-name> --wait=false
kubectl -n slo-api get pods        # a new pod is ContainerCreating
kubectl -n slo-api get pods        # a few seconds later: 2/2 Running again
```

## Plan B (if the live demo breaks)

| Problem | Plan B |
| --- | --- |
| Docker or the laptop freezes | Show the screenshots in `docs/evidence/` and the real outputs saved there (logs, metrics, pods) |
| The alert has not fired yet | Show the PromQL ratio in Prometheus (Graph tab) above 0.05 and explain `pending` vs `firing` and `for:` |
| Jaeger shows no trace | Show the `trace_id` in the log and the test `test_same_trace_id_in_log_header_and_spans` |
| kind cluster does not start | Open the `deploy-dast` job log of the latest CI run: the same manifests deployed, rollout, smoke test, ZAP |
| No network | Everything above is local except GitHub; keep the CI run page and the ZAP HTML report open in advance |
