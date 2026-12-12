# Support and maintenance

This document sets out how the scc200project transport application is
supported. It covers the claims in the UK NCSC Software Security Code of
Practice principles 4.1 and 4.2.

## Supported versions

The project follows a rolling-release model. At any given time, the tip of
the `main` branch is the supported version. Tagged releases (when produced)
are supported for as long as `main` is compatible with them.

| Version          | Status        | Security fixes | Feature fixes |
| ---------------- | ------------- | -------------- | ------------- |
| `main` (current) | Supported     | Yes            | Yes           |
| Tagged releases  | Best effort   | Yes            | No            |
| Pre-`main` forks | Not supported | No             | No            |

## Update cadence

  - **Security updates**: released as soon as reasonably practicable after a
    fix is available. Target turnaround times are in `SECURITY.md`.
  - **Functional updates**: released as the project team completes work.
    There is no fixed schedule; changes are visible in `CHANGELOG.md`.
  - **Dependency updates**: reviewed at least once per academic term or when
    an advisory affects a pinned dependency, whichever is sooner.

## How to apply updates

This is a self-hosted application. To take an update:

  1. Pull the latest `main`:
     `git pull origin main`
  2. Rebuild the backend virtualenv if `backend/requirements.txt` has
     changed:
     `cd backend && pip install -r requirements.txt`
  3. Rebuild the frontend if `frontend/package.json` or any source file has
     changed:
     `cd frontend && npm install && npm run build`
  4. Restart the Flask process.

If you are running the Docker image:

  1. Pull the new image or rebuild from source: `docker compose build`
  2. Restart: `docker compose up -d`

See `README.md` for first-time setup.

## End-of-support policy

In line with NCSC Code of Practice principle 4.2, users will receive **at
least one calendar year's notice** before support is withdrawn for a
supported version. Notice will be given by:

  - a pinned issue on the GitHub repository, and
  - an entry in `CHANGELOG.md` under a heading called `Deprecated` or
    `Sunset schedule`.

"Support withdrawn" means no further security fixes, no further dependency
updates, and no further functional changes. The repository will remain
available in read-only form.

## Getting help

  - **Bugs** that are not security-sensitive: open a public issue on the
    GitHub repository.
  - **Security issues**: follow `SECURITY.md`. Do not open a public issue.
  - **Incidents** affecting a running deployment: follow
    `INCIDENT_RESPONSE.md`.
