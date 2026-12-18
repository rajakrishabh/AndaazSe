# Andaaz Se

Preserve family cooking knowledge and the speaker's own expressions. A missing
measurement is preferable to an invented one. Make uncertainty visible.

## Working agreement

- Codex implements and debugs. ChatGPT teaches, advises on architecture and
  independently reviews. The owner makes final decisions and verifies each phase.
- Inspect existing files first. Preserve owner edits. Work only on the approved
  phase, in small testable changes. Stop for review and explicit confirmation
  before advancing. No commits or pushes without explicit approval.
- Windows, CMD, D:\AndaazSe, Python 3.14.6, Git 2.56.1, AWS CLI 2.44.1.
  Keep project files and .venv under the project root. Give CMD instructions.
  Verify Windows and Python compatibility, use stable versions, separate runtime
  and dev dependencies, pin verified versions and check consistency and advisories.
- Solo WeMakeDevs x AWS Winter Hacks, Dec 17–20, 2026. Prioritize a real
  AWS-powered demo. Preserve authentic development history. Prepare a public
  GitHub repo, YouTube demo under three minutes, short writeup and disclosure
  of AI tools actually used. Review all public material for sensitive data.

## Scope and order

1. Static upload interface and foundation.
2. FastAPI and Uvicorn serving vanilla HTML, CSS and JS on localhost.
3. Secure local uploads and SQLite job tracking.
4. Private S3 storage via Boto3.
5. Amazon Transcribe and original transcript preview.
6. Bedrock extraction, Pydantic schema and source evidence checks.
7. Recipe cards and end-to-end workflow.
8. Regression, security and reliability review.
9. Optional visual analysis only after MVP success and approval.
10. Documentation and optional deployment preparation.
11. Demo and submission.

Use a modular monolith. Avoid unnecessary tooling and abstractions. Defer
agents, accounts, advanced video and public deployment. MP3/WAV first, MP4
audio only after validation. Limit to 25 MiB, 180 seconds and one processing
job. Offer Hindi and English. Evaluate Hinglish before claiming support.

## AWS boundaries

- Codex must never authenticate, inspect credential files or credential values,
  request secrets, run live AWS calls, or provision, modify or delete resources.
  The owner alone performs authenticated execution and provisioning. Ask before
  any chargeable operation. Credits are not spending approval.
- Write integration code, mocked tests, least-privilege IAM proposals and owner
  setup instructions when approved. Review sanitized results only. Default to
  mock mode with no live clients, credential loading or AWS traffic.
- Owner-run application uses secure SDK credential providers, ap-southeast-2,
  private encrypted storage and HTTPS. No cross-region processing without
  approval. Evaluate Nova Lite availability and accuracy before relying on it.

## Security, privacy and integrity

- Treat external data including filenames, media, transcripts and model output
  as untrusted. Enforce request, stream, duration and concurrency limits on the
  server. Inspect actual content. Use generated keys and restricted temporary
  files outside static paths. Clean up on failure and success.
- Parameterize SQL, validate requests and authorize every private resource.
  Restrict CORS, apply browser security controls, rate limits and safe errors.
  Render text safely. Avoid unsafe deserialization and command execution.
- Use synthetic or consented test recordings. Minimize personal data. Never log
  secrets or full transcripts. Never commit secrets, recordings, private data,
  databases or environments. Explain retention and deletion. Default demo
  retention to 24 hours, configurable. Avoid unnecessary external transfers.
- Preserve original recording and transcript separately from interpretations.
  Label explicit, inferred, missing, conflicting and uncertain details. Never
  silently change traditional methods or invent ingredients, quantities or times.
  Verify source evidence including ingredient and unit associations. Withhold
  unsupported measurements. Separate trusted instructions from transcript data.
  Give the model no secrets, commands or tools. Bound input, output and retries.
  Validate structured results and handle malformed output safely.

## Verification and reporting

- Test normal use, invalid input, failures, defensive controls and regressions
  in every phase. Fix and retest issues. Use pytest, HTTPX, Ruff, Bandit and
  pip-audit when applicable. Keep a security report with severity, method,
  result, remediation, retest and residual risks. Never claim complete security.
- Distinguish passed, failed, blocked, untested, mocked and owner-verified
  results. Never fabricate functionality, tests or AWS success.
- Document actual functionality, motivation, architecture, setup, AWS, tests,
  privacy, cost, security, limitations, screenshots and demo as implemented.
- Report objective, created/modified files, dependencies, implementation,
  commands, actual results, security findings, fixes, limitations, AWS impact,
  CMD verification, review points and proposed next phase. Wait for approval.
