# Governance

## Scope

This document defines the default governance model for projects created from this template. Generated projects must replace generic ownership and decision guidance with their real maintainers, escalation paths, and operating model.

## Roles

- **Maintainers**: review changes, protect quality/security, manage releases, and maintain repository controls.
- **Contributors**: propose focused changes through issues and pull requests and follow `CONTRIBUTING.md`.
- **Security contacts**: receive vulnerability reports through the private path defined in `SECURITY.md`.
- **Repository administrators**: maintain branch/ruleset, Actions, security-feature, and emergency-access settings.

## Change control

Normal changes flow through pull requests with required checks and review. Repository administration controls should be verified with:

```bash
python3 scripts/github_admin.py --repo OWNER/REPO --verify
```

A generated repository should not rely on documentation alone to prove that its branch protections or security settings are effective.

## Decisions

Prefer documented, reviewable decisions. Significant architecture, security, compatibility, data, or operational decisions should use an ADR under `docs/adr/`.

Changes affecting public contracts, security boundaries, authentication/authorization, release policy, production infrastructure, or recovery procedures require maintainer review and evidence appropriate to the risk.

## Emergency changes

Emergency changes should use the smallest reversible scope, record the reason and operator, preserve security controls where possible, and be reviewed afterward. Do not normalize routine bypass of required checks or protected-branch controls.

### Break-glass role and process

A break-glass change is an unplanned, time-sensitive change that must bypass the normal pull-request review to restore service, contain a security incident, or meet a legal obligation. The following applies:

- **Who may act**: any repository administrator or maintainer listed in `CODEOWNERS` / `GOVERNANCE.md` roles.
- **When permitted**: only for service restoration, active security containment, or legal obligation — not for routine feature work or convenience.
- **Required record**: before or immediately after the change, document in the commit/PR description: the emergency reason, the operator, the time, the exact scope, and the rollback steps.
- **Security controls**: nickname-based auth, webhook HMAC, stream JWT auth, admin allow-list, and fail-closed defaults must not be weakened by a break-glass change. If a control must be temporarily disabled, it must be re-enabled in the same change window or a follow-up change.
- **After-action review**: every break-glass change must be followed by a pull request that re-applies the change through normal review, or documents why it was reverted and what process gap allowed the emergency.
- **Protected branches**: branch protection on `main` may not be disabled or bypassed via break-glass. Force pushes to protected branches are never permitted.

## Conflicts of interest

Reviewers should disclose material conflicts and avoid sole approval when independent review is reasonably available.

## Evidence and readiness

Governance approval, accepted risk, and production readiness are separate concepts. Accepted risk never converts an unverified readiness gate into `VERIFIED`.

Use the canonical evidence states in `ZEAZ-INTRODUCTION.md`.

## Operational ownership and support expectations

| Area | Owner | Support expectation |
|------|-------|---------------------|
| Code, CI, releases | Maintainers | Review PRs, keep checks green, cut releases on `v*` tags |
| Branch/ruleset/security settings | Repository administrators | Verify controls with `scripts/github_admin.py --verify`; no force pushes |
| Vulnerability reports | Security contacts (SECURITY.md) | Private path; acknowledged per SECURITY.md SLA |
| Runtime config (`config.toml`) | Room operator | Edits config; invalid values fail closed on startup (`ConfigError`) |
| Chat/nick auth | Room operator | Nickname-based auth is spoofable; treat as best-effort, fail-closed when `admins = []` |
| Library/music files | Room operator | No symlinks followed; `max_dirs`/`limit` caps apply |
| Webhook HMAC secret | Room operator | >= 16 chars; never committed; rotate on suspicion of leak |
| Stream JWT secret / API keys | Room operator (if streams enabled) | jwt_secret >= 32 chars; api_keys >= 16 chars each; never committed |

Support is best-effort for a local desktop bot; there is no public service, no SLA, and no production deployment to page on. Operators run `zAutoDJ.exe --check` (doctor.py) and `engine.health_check()` for readiness before relying on the bot.

## Amendments

Governance changes are made by pull request and should explain reason, impact, migration expectations, validation, and rollback.
