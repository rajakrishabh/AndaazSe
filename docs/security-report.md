# Phase 3 security review

- Tests on Windows and Python 3.14.6 passed 53 cases including 23 updated
  regression cases. The suite uses isolated SQLite directories and synthetic
  media. The separate live smoke check passed eight routes. A temporary
  top-level Edge harness observed a progress value change, HTTP 201, session
  listing and HTTP 204 deletion. Frame embedding was rejected as intended.
- Upload controls. One upload at a time per process, 60-second request timeout,
  25 MiB file limit, 16 KiB extra request budget and 8 KiB part header budget.
  Tested declared and streamed limits, incomplete bodies, invalid names,
  mismatched content and the exact size and duration boundaries. Multipart
  parsing uses bounded memory and pinned Starlette parser hooks. Retest on upgrades.
- Media tools. Verified Gyan 9.1 release SHA-256 before extraction. Bandit B404
  and B603 (low severity) remain visible. Reviewed subprocess import and call.
  Fixed absolute binaries, no shell, empty environment, fixed format choices,
  pipe-only protocol and 12-second timeout per tool. Tests exercise actual
  decoding, missing tools and timeouts. Protocol restrictions are not an OS
  sandbox. Keep tools updated. Some valid media variants may be rejected.
- Privacy. No original filenames or raw session tokens in SQLite. Checked
  other-session denial, missing credentials, cross-origin writes, private paths,
  rollback cleanup, startup reconciliation, expiration and deletion. Storage
  is plaintext on local disk. Use a trusted computer and a single process.
  Browser cookies are local HTTP credentials, not user accounts. Closing the
  browser may lose access. Expiration runs only while the server is running
  and at startup. Deletion is logical removal, not secure disk erasure.
- Ruff and pip check passed. pip-audit found no known vulnerabilities in the
  Python environment. Native executables are outside that audit's scope.

## Phase 2 security review · 2026-12-17

- Dependency advisory PYSEC-2026-3721 (severity not assessed). The initial
  pip-audit listed pip 26.1.2 twice under the same ID. Upgraded the project
  environment to pip 26.3.1. Repeat audit found no known vulnerabilities.
  The system Python installation was outside scope.
- Exposure controls. Explicit public routes only. Tests returned 404 for
  private paths and encoded traversal cases, 400 for an unexpected host,
  and no cross-origin permission on health. Debug mode is off.
- Startup and endpoint tests blocked Python socket connections and DNS during
  application import and lifespan. No attempted calls or imported AWS SDK
  were detected. The separate live server check uses local TCP.
- Phase 1 review. Filenames still use textContent. The picker makes no
  requests. CSP allows same-origin connections for local API calls. No
  third-party assets or upload endpoint. Bandit reported no issues in app.
- Remaining risk. Browser metadata checks cannot verify recording contents
  or duration. Enforce these before accepting media in a later phase.
  No authentication or public deployment. Re-audit when dependencies change.
