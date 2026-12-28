# One-time development producer authorization (issue #30)

This is a proposed policy change. The participating repository's 1.6.0 pin
does not authorize a cross-repository workflow. A maintainer must explicitly
accept this amendment in the shared process repository and opt in as owner
of both repositories. An ordinary merge, the proposed manifest, passing CI
and an approval written by the implementation agent each confer zero authority.

## Scope of the grant

Only the owner-merged shared controller `suyog19/software-engineering-process/.github/workflows/first-install.yml` at
the immutable dispatch SHA may validate and verify this installation.
It covers only [suyog19/suyog19.github.io PR 734](https://github.com/suyog19/suyog19.github.io/pull/734)
into dev for issue 733, while open and at these exact revisions.

| Input | Git commit |
| --- | --- |
| Accepted dev | `dc5fe134884ea042e63a1b26158fcc0a77909d20` |
| Proposed installation | `043e40980a4c6f0bbcef07b31ebf3ce2d0a85eb3` |
| Accepted runtime | `3f84b57d94f1785186c0678016e10868a5183767` |

The shared controller revision is recorded separately from the participant
runtime. The accepted runtime validates the base, classifies the full Git
diff and evaluates obligations. The reviewed adapter uses the shared process
checkout for execution and the join. Only its producer authorization differs
from ordinary GitHub readiness. The normal CLI still requires an exact
same-repository allowlist. It will reject the external index.

The grant ends when either commit moves, the PR closes, the controller tip
changes or the artifacts expire. Re-dispatching for the same open pair starts
a new review with a new bundle. No generic wildcard, future PR, production
trust, new participant release, protected-branch update or waiver is included.
The controller has read-only GitHub permissions and cannot merge or deploy.

## Run once after maintainer review

1. The common repository owner selects **First producer for dev PR 734**
   in Actions on the merged shared default branch. Select the authorization
   checkbox and enter the independent reviewer's GitHub numeric ID. The
   owner is the implementer and may accept their own dev scope. Review
   requires a separate actor. This may be an external reviewer without write
   access or a separately authorized review app. A local assistant using
   the owner's account cannot act as that reviewer.
2. The validation job checks the live PR and its existing GitHub checks,
   then runs the accepted validation plan on the proposed commit, including
   commands absent from ordinary checks. Only test commands run as nobody.
   They receive no API token, runner environment, write access to the plan
   or credentials. The proposed workflow and adapter never run as producers.
   Inspect the objective artifact. The first readiness attempt deliberately
   stops while decisions are pending.
3. The independent reviewer starts a fresh read-only context and examines
   the issue, both commits, validation bundle, logs and applicable standards.
   The validation log prints the exact `/install` template. Complete all
   applicable fields and post it as one new unedited comment on
   [issue 30](https://github.com/suyog19/software-engineering-process/issues/30).
   Use the verdicts in [predicate types](../policy/evidence/predicate-types.yaml).
   Include each reason and disclose findings and residual risks. Leave
   unsupported decisions pending. Only an authenticated user or the named
   review app with a matching installation identity can sign. The controller
   checks that this actor did not author or commit any part of the change.
4. After examining the independent review the owner posts one new comment
   there, replacing the two placeholders with the bundle digest and numeric
   review comment ID. Only an explicit acceptance of the exact dev change counts.

   `/install BUNDLE approve dev 043e40980a4c6f0bbcef07b31ebf3ce2d0a85eb3 REVIEW_COMMENT_ID`

5. Re-run **failed jobs** on that run. The separate verifier checks the first
   validation attempt, GitHub artifact metadata, commands, log bytes, live
   comment authors and chronology, review scope and the full obligation set.
   A new validation attempt requires a new dispatch. Edited, conflicting,
   missing, expired or unverifiable evidence fails closed.

## Verify the result

Use the successful readiness attempt in the shared repository. Check the
controller SHA, run and attempt, and both participant commits against GitHub.
Download the original objective artifact by ID and the installation artifact
by its separate ID in the job summary. Match the archive and installation.json
SHA-256 values to that summary. Objective records carry the first artifact ID.
Review and acceptance use the live GitHub comment IDs, actor IDs and body
digests in the final report. Verify those comments still exist, match and
have no edits. Recheck both live revisions and native checks immediately
before integration. Reject standalone JSON, stale results or expired artifacts.
Keep the two artifacts together for the seven-day retention period.

This adapter does not publish a required status or change native merge rules.
If a required status is missing, stop. Subsequent changes use the producer
accepted on the participant's protected branch.
