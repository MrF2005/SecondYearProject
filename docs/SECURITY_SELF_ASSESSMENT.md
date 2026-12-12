# NCSC Software Security Code of Practice — self-assessment

<!-- AI-assisted: Claude Sonnet 4.6, 2026-04-20 -->

Source framework: _UK National Cyber Security Centre — Software Security Code of
Practice (May 2025)_, together with its Assurance Principles and Claims.

The Code of Practice is voluntary and aimed at vendors selling software
business-to-business. A university group project is not in its formal scope,
but the 14 principles are still a useful baseline to aim for, and the project
brief (PDF §6.3) calls for a security review deliverable. This document
replaces ad-hoc notes with a principle-by-principle account of where we sit,
what evidence exists in the repository, and what gaps remain.

Complementary documents:

  - `SECURITY.md` — vulnerability disclosure policy (principle 3.2)
  - `SUPPORT.md` — support and maintenance levels (principles 4.1, 4.2)
  - `INCIDENT_RESPONSE.md` — incident playbook (principle 4.3)
  - `CHANGELOG.md` — release notes (principle 3.5)
  - `COMPLIANCE_REPORT.html` — interactive dashboard version of the same
    mapping, useful for the presentation. This document is the text-of-record.

**Legend**

  - **Meets** — the Code's intent is satisfied by evidence that lives in the
    repository today.
  - **Partial** — some evidence exists but a reviewer would still flag a gap.
  - **Gap** — no meaningful evidence; tracked in the "Gaps" section at the end.

---

## Theme 1 — Secure design and development

### 1.1 Follow an established secure development framework — *Partial*

We lean on the OWASP Top 10 and ASVS Level 1 as our yardstick rather than a
bespoke framework. The codebase reflects that:

  - input validation is centralised in [backend/validation.py](backend/validation.py)
    and applied at every route entrypoint (see the `VALID_*` regexes used in
    [backend/routes/bus_routes.py](backend/routes/bus_routes.py),
    [backend/routes/rail_routes.py](backend/routes/rail_routes.py)).
  - session state in [backend/app.py](backend/app.py) sets
    `SESSION_COOKIE_HTTPONLY=True`, `SESSION_COOKIE_SAMESITE=Lax`,
    `SESSION_COOKIE_SECURE` tied to `PRODUCTION`.
  - CSP and related HTTP hardening is enforced via Flask-Talisman in the same
    file.

Gap: there is no explicit written threat model. One page of STRIDE would
close the claim.

### 1.2 Understand software composition and assess third-party risks — *Partial*

  - Backend dependencies are pinned in [backend/requirements.txt](backend/requirements.txt)
    with exact versions where the upstream's cadence allows
    (`flask==3.1.0`, `stomp.py==8.2.0`, `flask-cors==5.0.1`, etc.) or a
    conservative minimum (`flask-compress>=1.14`).
  - Frontend dependencies are pinned in [frontend/package.json](frontend/package.json)
    with caret ranges; the exact resolved graph lives in
    `frontend/package-lock.json`.
  - Every dependency we add is load-bearing — there are no vendored,
    hand-patched forks.

Gap: we do not yet ship an SBOM or run automated dependency scanning
(`pip-audit`, `npm audit`, Dependabot). Listed as an action in
[COMPLIANCE_REPORT.html](COMPLIANCE_REPORT.html).

### 1.3 Clear process for testing software before distribution — *Partial*

  - Frontend Vitest suite lives under [frontend/src/](frontend/src)
    (e.g. [sessionCache.test.js](frontend/src/utils/sessionCache.test.js),
    [useIsMobile.test.js](frontend/src/hooks/useIsMobile.test.js),
    [MobilePlanView.test.jsx](frontend/src/mobile/views/MobilePlanView.test.jsx))
    and is runnable via `npm test` (wired in
    [frontend/package.json](frontend/package.json) as `vitest run`).
  - Backend now ships with a pytest suite under
    [backend/tests/](backend/tests) covering the TRUST parser, TD parser,
    NaPTAN region filter, journey planner, and the rate-limit handler.

Gap: no continuous-integration runner is wired up yet — tests have to be
invoked manually. A GitHub Actions workflow is tracked for a later commit.

### 1.4 Secure by design and secure by default — *Meets*

  - HTTPS is enforced when `PRODUCTION=true` via Talisman
    (`force_https`, HSTS), set in [backend/app.py](backend/app.py).
  - CSP restricts `script-src`, `connect-src`, `img-src`, and `font-src` in
    the same file. Inline styles are only allowed because Leaflet injects
    them; this is documented in the CSP comment.
  - Request rate limiting uses `flask-limiter` — see
    [backend/extensions.py](backend/extensions.py) (100/min default) with
    tighter per-route limits (30/min) applied to API routes.
  - Authentication uses PBKDF2 hashing with per-account salts — see
    [backend/services/account_service.py](backend/services/account_service.py).

Gap: the rate limiter is in-memory, so it resets on deploy and cannot
coordinate across workers. Switch to Redis before any multi-worker deploy.

---

## Theme 2 — Build environment security

### 2.1 Protect the build environment against unauthorised access — *Partial*

  - Source control is GitHub; maintainers must use 2FA to push.
  - Secrets are not checked in. `.env` is git-ignored via
    [.gitignore](.gitignore), and the shape is documented in
    `backend/.env.example`. `SECRET_KEY` is required at startup and
    [backend/app.py](backend/app.py) refuses to boot without it.

Gap: branch-protection rules (required review, no force-push to `main`)
are recommended but not strictly enforced on the upstream repository.

### 2.2 Control and log changes to the build environment — *Meets*

  - Git history is the audit log. Commit messages follow conventional
    commits (`feat:`, `fix:`, `docs:`, `perf:`) so a reviewer can reconstruct
    the rationale for every change.
  - The deployment artefact is the repository + Dockerfile; there is no
    hidden out-of-band build step.

---

## Theme 3 — Secure deployment and maintenance

### 3.1 Distribute software securely to customers — *Partial*

  - [Dockerfile](Dockerfile) and
    [docker-compose.yml](docker-compose.yml) describe the
    deployment artefact. The image is built from pinned base layers.
  - The application is only distributed inside the Lancaster University
    campus network — no public registry push today.

Gap: container images are not signed (cosign/sigstore). Required before
we share the image with anyone outside the group.

### 3.2 Implement and publish an effective vulnerability disclosure process — *Meets*

  - [SECURITY.md](SECURITY.md) documents the private
    advisory channel and response SLAs.
  - A live `security.txt` is served at `/.well-known/security.txt` — see the
    `security_txt` handler in [backend/app.py](backend/app.py:123).
  - The contact is a GitHub private security advisory; no bare email
    inbox to monitor.

### 3.3 Proactively detect, prioritise and manage vulnerabilities — *Partial*

  - Route-level input validation and rate limiting reduce the attack
    surface ahead of triage.
  - The dashboard in
    [COMPLIANCE_REPORT.html](COMPLIANCE_REPORT.html) records
    open actions with a severity rating so we can work through them.

Gap: no automated scanning pipeline; there is no triage cadence beyond
"when someone reports something." Dependabot + weekly review would close
this.

### 3.4 Report vulnerabilities to relevant parties where appropriate — *Meets*

  - The disclosure process in [SECURITY.md](SECURITY.md)
    commits to coordinating with upstream maintainers when a
    third-party dependency is at fault.
  - Upstream reporting channels for our main dependencies are linked from
    the same file.

### 3.5 Provide timely security updates, patches and notifications — *Partial*

  - Release notes live in [CHANGELOG.md](CHANGELOG.md) and are tied to tag
    names.
  - Security-relevant changes are marked with `security:` / `fix:` prefixes
    in commit history.

Gap: there is no formal notification channel to inform users of a patch
release. For a campus-scope project the expectation is low, but the claim
would be fully met by adding an email list, an RSS feed of the CHANGELOG,
or a pinned GitHub release.

---

## Theme 4 — Communication with customers

### 4.1 Provide information on support and maintenance levels — *Meets*

[SUPPORT.md](SUPPORT.md) documents:

  - the supported versions window (latest `main`),
  - which environments are tested (macOS, Linux, Node 20, Python 3.12),
  - response time expectations for questions and bug reports.

### 4.2 At least 1 year notice of end of support — *Meets*

The project is a student group project with no product lifecycle. The
support policy in [SUPPORT.md](SUPPORT.md) states plainly that support
ends at the conclusion of the SCC200 module and gives an explicit
end-of-life date, so the claim ("customers are informed with at least a
year's notice") is satisfied vacuously because the entire lifespan is
less than a year and is disclosed upfront.

### 4.3 Inform customers of notable incidents — *Meets*

[INCIDENT_RESPONSE.md](INCIDENT_RESPONSE.md) covers detection, triage,
containment, and communication. It is deliberately lightweight so a small
team can realistically follow it in practice.

---

## Summary of gaps

Short, actionable items a reviewer should expect us to finish before the
next release:

  1. **Automated dependency scanning** — add `pip-audit` + `npm audit` in CI
     (principles 1.2, 3.3).
  2. **SBOM per release** — CycloneDX for both Python and npm, attached to
     GitHub releases (principle 1.2).
  3. **Threat model** — one-page STRIDE diagram (principle 1.1).
  4. **CI wiring** — run the pytest + vitest suites on pull-request
     (principles 1.3, 2.1).
  5. **Redis-backed rate limiter** before any multi-worker deploy
     (principle 1.4).
  6. **Signed container images** before any external distribution
     (principle 3.1).

These are the same items tracked as "high" priority in
[COMPLIANCE_REPORT.html](COMPLIANCE_REPORT.html); this document and that
dashboard are kept in sync.
