# Incident response plan

This document is the incident support plan required by NCSC Software Security
Code of Practice principle 4.3. It describes how the project team detects,
triages, contains and communicates notable security or availability
incidents.

The plan is deliberately lightweight so that a small team can actually
follow it.

## Scope

An "incident" for this project is any of the following:

  - unauthorised access (or attempted access) to the running application or
    its data stores
  - a confirmed vulnerability being actively exploited against a running
    deployment
  - loss of confidentiality, integrity or availability of user accounts,
    saved journeys or session data
  - a supply-chain compromise (for example, a malicious dependency update
    landing on `main` or in a Docker image)

## Roles

  - **Incident lead**: the first team member to triage an incoming report.
    Owns the response until explicitly handed over.
  - **Communications lead**: the person who talks to users and any external
    parties. May be the same person as the incident lead on a small team.
  - **Technical responder(s)**: anyone working on detection, containment or
    the fix.

## Lifecycle

### 1. Detect

Incidents reach the team via:

  - a report through `SECURITY.md` (email or GitHub private advisory)
  - an alert from dependency scanning, log monitoring, or a user
  - a team member noticing anomalous behaviour

All reports are acknowledged within 3 working days, as committed in
`SECURITY.md`.

### 2. Triage

The incident lead determines:

  - whether the report is a real incident
  - the affected components and data classes
  - a provisional severity, using the CVSS bands in `SECURITY.md`
    (Critical / High / Medium / Low)
  - whether any customers or users are actively affected

Triage should complete within:

  - 24 hours for Critical reports
  - 5 working days for everything else

### 3. Contain

Depending on severity, containment actions may include:

  - revoking exposed credentials (rotate `SECRET_KEY`, invalidate
    `sessions.json`, reset affected user passwords)
  - taking the service offline or behind a maintenance page
  - rolling back to a known-good commit
  - pulling a compromised dependency and pinning a safe version

### 4. Eradicate and recover

  - land a fix on `main` with tests where possible
  - verify the fix in a staging environment or with a local reproduction
  - redeploy and monitor

### 5. Communicate

Affected users and any other relevant parties are informed in a timely
manner, as required by principle 4.3.

  - **Critical or High with confirmed user impact**: notify within 72 hours
    of confirmation, by the communication channels listed below.
  - **Medium**: notify when the fix ships.
  - **Low**: mention in `CHANGELOG.md` and any release notes.

Channels:

  - a pinned issue on the GitHub repository
  - a GitHub security advisory for any vulnerability with a CVE or CVSS
    score
  - a direct email to any user with a registered account, if and only if
    their data is materially affected

### 6. Post-incident review

Within 10 working days of closing an incident, the incident lead writes a
short post-mortem covering:

  - timeline
  - root cause
  - what we did well
  - what to improve
  - concrete follow-up actions with owners

Post-mortems are stored in `docs/incidents/` (to be created when the first
incident occurs) and linked from `CHANGELOG.md`.

## Communications templates

Minimal templates live below so responders do not have to start from a blank
page.

### User-facing incident notice

> Subject: Security incident affecting scc200project - action may be required
>
> On <date> we identified <brief description>. The issue <was / was not>
> actively exploited. <Affected users / data / functionality>.
>
> We have <contained / fixed / mitigated> the issue as of <date>.
>
> What you should do: <specific steps, e.g. change password, re-login>.
>
> We will publish a full write-up at <link> within <timeframe>.

### GitHub advisory skeleton

  - Title: short, non-sensational
  - Severity: from CVSS
  - Affected versions
  - Patched versions
  - Impact
  - Workarounds
  - Credits
