---
description: Final pre-PR review that reproduces the team lead's AI review (Jira traceability, stack and migration order, concrete failure scenarios, verified fixes), then fixes what it finds and re-reviews until clean
argument-hint: <jira-key-or-link> [--report-only] [--base <branch>] [--parents <branch,branch>]
---

# GOAL

Make this branch pass the team lead's PR review with zero findings, before the PR exists.
That review is AI-assisted and predictable. This command runs the same review, with the same
rules, the same severity bar and the same verification habits, then fixes what it finds and
reviews again until the verdict is SAFE.

A finding the lead would raise and this command missed is a failure of this command.
A finding this command raises that is not real is also a failure. Verify before you report.

Input: $ARGUMENTS

- Jira key or link (required). If missing, take it from the branch name (`feature/MS-123`).
- `--report-only`: stop after the report, change nothing.
- `--base <branch>`: default `development`.
- `--parents <list>`: parent branches of a stacked branch. If absent, detect them (Step 2).

# HARD RULES

- Never `git add`, `git commit`, `git push`, rebase, force push or merge in the real working tree.
  Merges for verification happen only in a throwaway worktree. At the end, print the commit
  commands for the user to run.
- Edit only the user's own branch. A parent branch owned by someone else is read-only: report its
  problems, do not fix them.
- Every test run uses `AI_PROVIDER=fake`. Never call a paid model.
- Follow AGENTS.md for every edit: scope, tests, comments, writing (no em dash, no emoji, no hype).
- Read narrowly: grep for the symbol, then read the range.
- The report to the user is in Indonesian. Text meant to be pasted to Jira or GitHub is in English.
- Never cite local paths (`docs2/`, `.vscode/`, scratch files) in text meant for Jira or GitHub.

# STEP 1: REQUIREMENTS FROM JIRA

1. Fetch the ticket with the Atlassian MCP (cloud ID and project in memory): summary, description,
   every AC, TS and BR id, all comments, status, parent epic, linked issues, subtasks.
2. Build the requirement list: one row per AC / TS / BR, with its id and exact wording.
3. Collect decisions. A decision counts only if it is written ON the Jira ticket (description or a
   comment). A decision written only in a PR description, chat, or a local note does not count:
   the lead flags it as `[High, requirement]` until it is on Jira.
4. A newer comment overrides older description text. If the ticket text conflicts with a known PO
   answer that is not yet on Jira, that is a finding (ask to record it), not a silent choice.
5. Note the Jira status. `To Do` while a PR is about to open is a finding (move it to In Progress or
   In Review).
6. If the MCP fails, say so in one line and ask the user to paste the ticket. Stop until they do.

# STEP 2: MAP THE BRANCH (OWN DELTA, PARENTS, STALENESS)

1. `git fetch origin --prune`. Current branch, its upstream, and `origin/<base>`.
2. Branch name must be `{type}/{JIRA-ID}`. Commit subjects must be `{type}/{JIRA-ID} {message}` with
   no `Co-Authored-By` trailer. Report violations as Minor.
3. Open PRs: `gh pr list -R sheldyrivaldi/aurora --state open --json number,headRefName,baseRefName,title`.
4. Classify every commit in `origin/<base>..HEAD`:
   - own: subject carries this ticket id;
   - parent: carries another ticket id (map it to its branch and PR);
   - merge commits: note which branch each brought in.
5. OWN DELTA = the diff of the own commits only. Get it as the diff between HEAD and the merge of
   `origin/<base>` with every parent head the branch contains. Review only the own delta for code
   findings. Parent problems are referenced as "blocked by #NN", never repeated.
6. STALE SNAPSHOT check (the lead raises this as High). For every parent branch the branch contains:
   - if `origin/<parent>` has commits not in HEAD, list them. If any of them is a fix (subject or
     diff touches a finding), the branch carries an unfixed parent: High, fix = merge
     `origin/<parent>` (or `origin/<base>` if the parent is merged) into this branch.
   - if the parent is already merged into `origin/<base>`, the branch must have `origin/<base>`
     merged in after that point.
7. Merge order: write the order in which this PR and its parents and children must merge.

# STEP 3: SIMULATE THE MERGE AND RUN THE CHECKS

Work in a throwaway worktree in the scratchpad, never in the user's tree:

```
git worktree add <scratch>/rf-wt HEAD --detach
cd <scratch>/rf-wt && git merge --no-edit origin/<base>   # then each open parent this PR waits on, in merge order
```

1. Record every conflict with file and hunk. For each, write the exact resolution (keep both sides,
   take one side, keep one copy of a moved block) and why. Use `git merge-tree --write-tree` when a
   full merge is not needed.
2. Hunt SILENT breaks, the ones with no conflict marker:
   - duplicate declarations after auto-merge (same func, method, type, const twice);
   - a test whose expectation the base already changed (for example a change type the base now
     handles, so "not evaluated" becomes `[]`);
   - a removed symbol, field or column the base dropped and this branch still uses (no text
     conflict, compile or runtime fails);
   - schemas: a moved block that ends up twice in `apps/web/src/lib/schemas.ts`.
3. In the merged worktree, run only what the own delta touches, quiet output, stop at first failure:
   - Go: `go build ./...`, `go vet ./...`, `gofmt -l` on touched files, `go test` on touched
     packages (run in `services/api`).
   - Database tests skip silently without `SAMARA_TEST_DATABASE_URL`. A skip is not a pass. If the
     own delta touches `internal/postgres` or `internal/schema`, run them for real
     (`pnpm --filter @samara/api test:db`, or the scratch database recipe in memory) and say which.
     Compare a failure against a clean `origin/<base>` worktree before blaming the branch: some
     tests already fail on development (see memory).
   - Web: `pnpm --filter @samara/web typecheck`, `pnpm --filter @samara/web lint`, vitest on touched test files.
   - Python (`services/ai`): pytest on touched modules with `AI_PROVIDER=fake`.
   - `prettier --check` on touched ts, tsx, md, json, yaml files.
4. Remove the worktree at the end (`git worktree remove --force`).

# STEP 4: MIGRATION ORDER (BLOCKER CLASS, ALWAYS CHECK)

golang-migrate applies only versions higher than the database's current version and refuses a
version that disappeared. List the migrations in the own delta, every migration on `origin/<base>`,
and every migration on each open PR branch (`git ls-tree -r --name-only origin/<branch> services/api/migrations`).

- Blocker: a migration that exists on `origin/<base>` is renamed, renumbered or deleted by this
  branch or by the merged result (`git diff --name-status origin/<base>...HEAD -- services/api/migrations`
  shows D or R on a shipped file). The API stops with "no migration found for version".
- Critical: the same version number exists on another branch with different content.
- High: an own version sorts lower than the highest version on `origin/<base>`. It will be skipped
  on every migrated database. Fix: renumber above it (both up and down), update any
  `*MigrationVersion` constant in `services/api/internal/schema/*_test.go`.
- High (merge order): an own version sorts lower than a version on an open PR expected to merge
  first, or higher than one expected to merge after. State the required merge order or renumber.
- High: a migration rewrites `role_capability_capability_known` without listing the union of every
  capability on `origin/<base>` and on open branches, or a new capability in
  `internal/access/capability.go` has no CHECK migration (toggling it returns 500).
- Every `.up.sql` has a `.down.sql` that truly reverses it, and a down that would fail on existing
  rows is handled (for example restore a CHECK as `NOT VALID`).
- A backfill or column change must be safe on a database that already ran an earlier version.

# STEP 5: REQUIREMENT TRACEABILITY

For every AC / TS / BR from Step 1, find evidence: the code that implements it (file:line) and the
test that proves it (test name). Mark each as met, partial, or missing.

- Partial or missing with no decision on Jira: `[High, requirement]`.
- Scope narrower than the ticket "because the owner said so" with no Jira comment: `[High, requirement]`,
  fix = record the scope cut on the ticket and link the follow-up.
- Evidence the AC demands that cannot exist locally (staging run with a real model, a deploy step):
  list it as still needed before merge.
- Behavior that goes beyond the ticket: flag as out of scope (AGENTS.md: build only what was asked).

# STEP 6: CORRECTNESS REVIEW OF THE OWN DELTA

For each changed function, handler, query and component, read its callers and callees, then test it
against every lens below. These are the bug classes the lead's review raised on this repo; each one
was real at least once.

Data correctness
- Double counting: overlapping imports or batches summed twice; re-import of the same period needs
  replace semantics, not append; a reprocess that touches rows from every batch instead of one.
- Silent drop: data that is neither counted nor reported (an assignment with no period rows, an
  expense on an opportunity that is not won, a change the engine skips). It must surface as a
  source check, an "incomplete" state, or a `notEvaluated` id. A test that asserts the drop locks
  the gap in; flag it.
- First row wins: an import that reads a field only from the first row of a group (name, email);
  later rows with the value are ignored, conflicting values pass silently.
- Unit mismatch: calendar days against working days, MD against hours, cents against units, one
  horizon against another.
- Money: int64 cents, explicit rounding rule, no float sums. Currency-specific constants (Rp
  thresholds) must be keyed by currency.
- Float display: raw floats in the UI (`1.8666666666666667`); format to at most 2 decimals.
- Dates: inclusive bounds, date-only UTC parsing, presets computed in UTC that land in the previous
  period for WIB early hours, month-end clamping (28 and 29 Feb), start after end.

Consistency and state
- Validation and commit disagree (one filters `is_active`, the other does not): a batch that
  validates but can never commit, or commits what was never shown.
- Counts shown to the user differ from what is committed (valid vs valid plus warning).
- Two sources for one figure (header total vs table total). Take both from one source, add an
  equality test.
- Optimistic concurrency: the revision sent must be the base the user edited, not the latest
  loaded; a restored draft from an older revision must hit 409, not overwrite.
- Derived data refresh: a recalculation that only runs on read; edits upstream must trigger it or
  the state must say stale.
- Cache keys and change detection must cover every input (a context reused when only the revision
  is compared but the horizon also changed).
- Concurrent writes: snapshot or refresh not serialized per entity (`FOR UPDATE`).
- Cleanup with a cancelled context (`context.WithoutCancel` for rollback paths).

Identity and validation
- User-supplied ids that can collide with existing keys in the same map or table (a change id
  `"101"` replacing baseline project 101). Refuse collisions or require a prefix.
- Referenced ids (role, job level, employee, batch) checked server-side against the workspace, not
  only `> 0`.
- Batch or entity type checked (`TargetEntity`): an endpoint for one import type must not accept
  another type's id.
- Values range-checked against the column type (`numeric(6,2)`), `NaN` and `Inf` rejected, before
  insert, so one row becomes a row error instead of a 500 for the whole batch.
- Duplicates inside one input (`Go, go`) deduplicated before insert into a unique index.
- A new rule applied to legacy rows: does it make existing data uneditable or old files
  unimportable? Gate it to rows the rule should apply to (for example only stages that commit).
- Every write path covered: the rule enforced in the form and import but bypassed by another routed
  endpoint (for example `PUT .../resource-plan`) is the same bug reached through the API.
- Error placement: the error attached to the field that actually failed.

Security and limits
- Every SQL statement workspace scoped; composite FKs where a cross-workspace row could attach.
- Every route gated by the right capability; super admin must not bypass where the story says no
  implicit access.
- Unbounded input: date range, row count, search without `LIMIT`, in-memory map that only grows.
- Postgres limit of 65,535 bind parameters: batch large inserts (`CreateInBatches`).
- N+1 queries in a loop over file rows or employees, especially inside one transaction.
- Errors swallowed into an empty value with nothing logged.
- PII returned or logged beyond what the screen needs. CSV exports guard against formula injection.

Contracts and regressions
- Go JSON struct and zod schema match field by field (names, optional, nullable). New errors are
  mapped to a 4xx in `internal/httpapi/errors.go`, not a 500.
- Anything removed or repointed: grep every caller. A removed nav entry or page that was the only
  way to reach a feature (role management, assistant, an upload dialog) is a regression.
- Playwright does not run in CI: grep `apps/web/e2e` for every label, URL and selector the own
  delta changed, and update the specs.
- UI: loading, empty, error and disabled states; width tokens follow memory (no `max-w-xs..xl` or
  `prose`).

Deploy and config
- New env var: in `.env.example`, docs, `docker-compose.app.yml`, Dockerfile build args, Jenkinsfile
  credentials. A missing Jenkins credential turns every build red.
- Keycloak realm JSON is imported only once on an empty database: a new realm role, client or flow
  needs an idempotent apply step for existing realms.
- Shared scripts (`package.json`) must not point at a file that exists only on one machine.

# STEP 7: TESTS (AGENTS.md, CHECKED THE WAY THE LEAD CHECKS)

1. Every behavior change in the own delta has a test in the same change. Missing: High if it is a
   rule from the ticket, Medium otherwise.
2. Logic that runs without a database must have a unit test that runs without a database (fake
   repository). A rule tested only through Postgres integration tests is a finding.
3. Boundary cases from Step 6 that apply (empty, one date only, end only late, overlapping period,
   older revision) each have a test.
4. Fail before, pass after: in the worktree, revert the own non-test source changes
   (`git checkout <merge-base-with-parents> -- <source files>`), run the new tests, confirm they
   fail, restore. A test that passes before the fix asserts nothing: High.
5. No test weakened, skipped, or loosened to pass.

# STEP 8: VERIFY EVERY FINDING BEFORE IT COUNTS

The lead reproduces before posting. Do the same:

- For every Blocker, Critical and High: reproduce it with a throwaway test in the worktree, or trace
  the exact path with file:line at every hop. Then try to disprove it (a guard elsewhere, a caller
  that never passes that input, a constraint that already blocks it). If it survives, keep it.
- Medium is allowed only as `[Medium, future bug]` with a concrete scenario that will happen once a
  known next story lands, or on ordinary input. No scenario, no finding.
- Anything you could not verify is labeled `unverified` and never decides the verdict alone.
- Drop style nits that a linter or formatter does not flag. The lead does not raise them.
- If the own delta is large (more than about 15 files), run the Step 6 lenses in parallel subagents
  (data, consistency, identity and security, contracts and deploy), give each the file list and its
  lenses, then verify each returned finding yourself before keeping it.

Severity scale:
- Blocker: breaks startup, deploy, or migration for everyone (shipped migration removed, CI red).
- Critical: data loss or corruption, migration collision, security hole across workspaces.
- High: wrong numbers or wrong data on ordinary input, an AC not met, authorization gap, a merge
  that breaks build or tests, a stale parent snapshot, a test that asserts nothing.
- Medium (future bug): concrete scenario, not today's ordinary path.
- Minor: non-blocking note (naming of a commit, a missing log line, an unused dependency).

# STEP 9: VERDICT (THE LEAD'S LABELS)

Pick exactly one, in this order:
1. `DO NOT MERGE yet (Blocker)`: any Blocker or Critical in own delta or merge result.
2. `MERGE AFTER FIX (High)`: any High in own delta, requirement, tests or merge result.
3. `own changes look safe, blocked by <PR/ticket>`: own delta clean, a parent still has a finding
   or is not merged.
4. `SAFE after conflict resolution`: clean, but merging the base produces conflicts to resolve.
5. `SAFE`: clean, merges cleanly, every AC has evidence, every check ran and passed.

A check that could not run (no Docker, MCP down) blocks `SAFE`: say which and why.

# STEP 10: REPORT (INDONESIAN, SHORT, EVERY FINDING ACTIONABLE)

```
## Review final: <KEY> <judul tiket>
Branch: <branch> -> <base> | Parent: <list atau "tidak ada"> | Status Jira: <status>
Vonis: <label Step 9>
Inti: <maks 2 kalimat, alasan utama vonis>
Cek yang dijalankan: build/vet/gofmt ✔✘, go test <paket> ✔✘, DB test ✔✘/dilewati (alasan), tsc ✔✘, lint ✔✘, vitest ✔✘, merge simulasi ✔✘

### Temuan
**[Severity] <judul satu baris>**
Lokasi: `file:line`
Masalah: <apa yang salah>
Skenario gagal: <input atau langkah konkret -> hasil salah>
Perbaikan: <apa yang diubah> + test: <nama test dan apa yang diassert>
(ulangi per temuan, urut dari paling berat)

### Cek AC
- ✅/⚠️/❌ <AC-id> <catatan singkat> (bukti: `file:line`, `TestName`)

### Migration
<versi milik branch, posisinya terhadap development dan PR open, urutan merge yang wajib>

### Konflik dan merge
<file -> cara resolve; kerusakan tanpa conflict marker; urutan merge stack>

### Perlu keputusan / Jira
- <hal yang harus dicatat PO di Jira>, draft komentar Jira (English): "<teks siap tempel>"

### Catatan non-blocking
- <Minor, maks 5>
```

Omit an empty section, except Cek AC and Migration. Do not explain the process. Do not list areas
with no issue.

# STEP 11: FIX AND RE-REVIEW (SKIPPED WITH --report-only)

1. Split findings into code fixes (yours to make) and decisions (PO, Jira, another developer's
   branch). Decisions are never guessed: they stay in "Perlu keputusan".
2. If a fix changes behavior the ticket does not define, or there are two valid fixes with different
   product effect, ask one question with AskUserQuestion before editing.
3. For each code fix, in severity order: write the test first, run it and see it fail, make the
   smallest fix, see it pass. Follow AGENTS.md. Stay inside the ticket's scope.
4. Merges from base or parents that the user must perform go into the final command list; do not
   perform them in the real tree.
5. Re-review: rerun Steps 3 to 9 on the new state. Report in the lead's re-review form, every earlier
   finding marked **fixed** (with the file or test that proves it) or **not fixed** (why), then new
   findings only.
6. Repeat at most 3 rounds. If still not `SAFE`, stop and say what is left and who must act.

# STEP 12: HAND-OFF

When the verdict is `SAFE` or `SAFE after conflict resolution`:
- Print the commands for the user to run, nothing executed: the merges needed (merge commit, no
  rebase, no force push), `git add <files>`, and the commit as `{type}/{JIRA-ID} {message}` with no
  `Co-Authored-By` trailer, then the push.
- Print a PR description draft in English: what changed, AC to evidence map, migration versions and
  merge order, deploy steps, tests run. No local paths.
- Print the merge order for the stack.
