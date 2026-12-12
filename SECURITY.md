# Security Policy

We take the security of this software seriously. If you have discovered a
vulnerability, thank you for helping us by reporting it responsibly.

This policy is aligned with the UK NCSC Software Security Code of Practice
(principles 3.2 and 3.4) and with ISO/IEC 29147.

## Supported versions

Only the latest commit on the `main` branch receives security fixes. See
`SUPPORT.md` for the full support and lifecycle policy.

## Reporting a vulnerability

Please do **not** open a public GitHub issue for a suspected vulnerability.

Preferred channel:

  1. Open a GitHub private security advisory on the repository:
     <https://github.com/noahsmeacock-bit/scc200project/security/advisories/new>

Alternative channel:

  2. Email the maintainers at `security@REPLACE-ME.example` (replace with the
     address agreed by the project team before this file is published).

Please include, where possible:

  - a description of the issue and its potential impact
  - steps to reproduce (proof-of-concept code, URLs, payloads)
  - the affected version or commit hash
  - your name and any handle you would like credited (optional)

If the report concerns a third-party dependency, please tell us which one so
we can coordinate with upstream.

## What to expect from us

  - We will acknowledge your report within **3 working days**.
  - We will provide an initial assessment (accepted / needs-more-info /
    duplicate / out-of-scope) within **10 working days**.
  - We will aim to fix accepted reports within the following target windows,
    measured from triage:
      - Critical (CVSS 9.0+): 7 days
      - High (CVSS 7.0 - 8.9): 30 days
      - Medium (CVSS 4.0 - 6.9): 90 days
      - Low (CVSS < 4.0): best effort
  - We will keep you informed of progress and credit you in the release notes
    unless you ask us not to.

## Safe harbour

We will not pursue or support legal action against researchers who:

  - make a good-faith effort to comply with this policy
  - avoid privacy violations, destruction of data, and interruption or
    degradation of the service
  - only test against their own accounts or with the explicit permission of
    the account holder
  - do not publicly disclose the vulnerability before we have had a reasonable
    opportunity to remediate it

## Out of scope

The following are generally not considered vulnerabilities for this project:

  - reports produced solely by automated scanners without a working proof of
    concept
  - rate-limiting on endpoints that already have a rate limit, unless a
    bypass is demonstrated
  - self-XSS, or issues that require an attacker to already control the
    victim's browser
  - missing HTTP security headers on endpoints that do not return HTML
  - denial-of-service by volumetric attack

## Disclosure

We prefer coordinated disclosure. Once a fix is released, we will publish a
GitHub security advisory and note the issue in `CHANGELOG.md`. We ask
reporters to wait until an advisory is published before disclosing further
details publicly.
