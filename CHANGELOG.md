# Changelog

All notable changes to this project will be documented in this file. The
format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and
this project aims for [Semantic Versioning](https://semver.org/) for any
tagged releases.

Security-relevant entries are tagged `[SECURITY]` so they are easy to grep
for during audit.

## [Unreleased]

### Added

  - `SECURITY.md` - vulnerability disclosure policy, reporting channels,
    safe-harbour statement and target response times. [SECURITY]
  - `SUPPORT.md` - supported versions, update cadence and end-of-support
    policy.
  - `INCIDENT_RESPONSE.md` - incident support plan. [SECURITY]
  - `LICENSE` - explicit licence (MIT).
  - `COMPLIANCE_REPORT.html` - self-assessment against the UK NCSC
    Software Security Code of Practice.
  - `PRODUCTION` environment flag that flips
    `SESSION_COOKIE_SECURE`, Talisman `force_https`, and the login cookie's
    `secure` flag to `True` in production. [SECURITY]
  - `/.well-known/security.txt` route pointing at `SECURITY.md`. [SECURITY]

### Changed

  - Added inline comments explaining two deliberate deviations from the
    default security posture: `x_xss_protection=False` (follows modern OWASP
    guidance) and `style-src 'unsafe-inline'` (retained for a specific set
    of inline styles, tracked for removal).

### Deprecated

  - _nothing yet_

### Removed

  - _nothing yet_

### Fixed

  - _nothing yet_

### Security

  - See the `[SECURITY]`-tagged entries above.
