# Security scan results

All results come from the CI pipeline (`.github/workflows/ci.yml`). Raw reports are in `docs/evidence/scans/`.

| Scan | Tool | Target | Result |
| --- | --- | --- | --- |
| SAST | Bandit 1.9.4 | `app/` (our Python code) | No issues identified |
| Dependency audit (not SAST) | pip-audit 2.10.1 | `requirements.txt` | No known vulnerabilities found |
| Secrets | gitleaks v8.30.1 | Full git history | No leaks found |
| DAST | OWASP ZAP 2.17.1 API scan | `/openapi.json` of the app deployed in kind | 0 FAIL, 0 WARN, 123 PASS after the fix below |

## DAST alerts and what was done

### Fixed

| ZAP rule | Risk | Finding | Fix |
| --- | --- | --- | --- |
| 10021 | Low | `X-Content-Type-Options` header missing | A middleware in `app/main.py` adds `X-Content-Type-Options: nosniff` to every response, so a browser never guesses a different content type. |
| 90004 | Low | `Cross-Origin-Resource-Policy` header missing | The same middleware adds `Cross-Origin-Resource-Policy: same-origin`, so other sites cannot embed our responses. |

Before: `docs/evidence/scans/zap-before-fix/` (WARN-NEW: 2).
After: `docs/evidence/scans/zap-after-fix/` (WARN-NEW: 0).
A test (`test_security_headers_on_every_response`) checks both headers on 200, 404 and 500 responses.

### Informational alerts, accepted with a reason

| ZAP rule | Finding | Why it is accepted |
| --- | --- | --- |
| 100000 | Client error response codes (404, 422) | ZAP sends invalid and unknown requests on purpose. Answering 404 or 422 is the correct, expected behavior: the input validation works. |
| 90005 | `Sec-Fetch-Dest/Mode/Site/User` headers missing | These are request headers that browsers add. ZAP's own requests do not carry them. Our clients are scripts and `curl`, not browsers, and the API has no cookies or sessions to protect. |
| 10049 | Storable and cacheable content | The responses are public calculations with no personal data and no authentication. Caching them would be harmless. |

### Bandit

Bandit found nothing. The `0.0.0.0` bind address is in the Dockerfile `CMD`, not in Python code: a container must listen on all its interfaces to be reachable, and Kubernetes isolates it on the pod network.
