# GitHub agent-execution mapping

| Canonical requirement | GitHub enforcement |
|---|---|
| Least privilege | Set workflow/job `permissions: contents: read`; grant individual write scopes only to a separately authorized job. |
| Credential isolation | Withhold secrets from forks and pull-request code; use OIDC and protected Environment secrets with short lifetimes. |
| Sandbox (optional) | Any profile may use an ephemeral runner for additional isolation. Keep production runners separate. |
| Network (optional) | Runners inherit platform network settings. A firewall or proxy can enforce a repository allowlist. |
| Tool allowlist | Preinstall/allow approved actions and commands; pin third-party actions to immutable SHAs for Protected use. |
| Untrusted content | Do not interpolate issue, PR, branch, file, or tool-output text into shell commands. Fork code runs without secrets. |
| External mutation | Separate read-only validation from mutation jobs; require Environment/ruleset approval and scoped tokens. |
| Auditability | Retain required evidence and provenance. Repositories may also collect execution logs in a dedicated sink. |
| Production separation | Environment approval and manual human promotion remain mandatory; agents and automation cannot approve or promote. |

Untrusted-fork workflows require maintainer approval and run with read-only
permissions. Protected repositories must configure an egress-enforced runner and
declare its mechanism in the manifest; otherwise policy evaluation fails closed.
