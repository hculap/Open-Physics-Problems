# Publishing, reviewing and resolving: what a person does

This is the procedure a person follows to move a problem family, an instance or a catalog entry out of
`draft`, to finish the review of a Lean statement, or to mark a catalog entry resolved. An agent never
does any of it (RULES 1.3, 1.4; DECISIONS D-013 c). The lead copies this page into `HANDOVER.md`.

The format is in `contracts/RULES.md` 1.3, 1.4 and 3.3 and in `contracts/schemas/decision.schema.json`.
`tests/contracts/test_no_agent_reviewed.py` enforces it on `main`: every `published`, `reviewed` or
`resolved` value in a tracked data file must stand next to a valid decision by a person for exactly
that target, or the test fails and names the file and the field.

## Before the first use

These have to land first, and none of them is done yet:

1. **The roster names people** (human gate 8). Each reviewer is added to `contracts/roster.yaml`
   `people` with the roles they hold. An agent never adds a person.
2. **The roster names the role for each new kind.** Add these lines to `decision_roles` in
   `contracts/roster.yaml`:

   ```yaml
   published: maintainer
   reviewed: scientific
   statement-reviewed: lean
   ```

   The schema already fixes these roles per kind, and a catalog `resolved` uses the existing
   `resolved: scientific`. The gate reads `decision_roles`. A kind it does not list fails, so until
   these lines land the gate rejects every new entry.
3. **The gate, the index and the site read the two new file paths.** Today they know only
   `decisions/<family>/<instance>/<hex>.yaml` and `.../instance.yaml`:
   - `tools/ci.py` `DECISION_PATH` (line 1587) and `decision_route_check` reject any other path.
   - `tools/build_index.py` `DECISION` (line 80) skips them with a warning.
   - `tools/build_site.py` `DECISION_PATH` (line 171) links only the old two.

   The `decision` route has to accept `decisions/<family>/family.yaml` and
   `decisions/catalog/<entry>.yaml`, then check:
   - `problem` matches the path: `<family>`, or `catalog/<entry>`;
   - `submission_sha256` is null;
   - the entries on `main` are a prefix;
   - the family or catalog entry exists on `main`;
   - each new entry's `reviewer` holds the entry's `role` on the base commit's roster;
   - that reviewer approved the head commit.

   Until this lands the gate fails closed on these paths: no such decision can merge.

## The steps, in one pull request

One PR carries both changes: the value in the data file and the decision that allows it. The PR takes
the union of the routes of the paths it touches (RULES 6). A family's `problem.yaml` goes through the
`problem` route, which needs a roster `scientific` approval besides the code owner, plus a `lean`
approval for a formal family. A catalog file goes through the `catalog` route, and the decision file
through the `decision` route.

1. Read what you are approving:
   - for a family: the verifier or `Challenge.lean`, the statement and the sources;
   - for a catalog entry: the sources, the summary, the status and the status-checked date (PRD L838).

   For a live numeric problem, check the six conditions in PRD "Admitting a problem" (L842).
2. Change the value in the data file. That is `state: published` or `state: reviewed` in
   `problems/<family>/problem.yaml`, the same under `instances[]` for one instance, or
   `statement.review: reviewed` there. In `catalog/<entry>.yaml` it is `state`, or `status: resolved`.
3. Append one entry to the decision file. Create the file if it does not exist. Never edit or remove an
   earlier entry: the route requires the entries on `main` to be an exact prefix.
4. Open the PR. Every person named as `reviewer` in a new entry approves the PR's head commit. After a
   new push they approve again.

### The decision file for a family: `decisions/<family>/family.yaml`

```yaml
problem: thomson                # the family id; never `catalog`
submission_sha256: null
entries:
  - kind: published             # sets the family's own `state: published`
    date: 2026-12-01
    reviewer: <github login>    # a login, not a name
    role: maintainer            # fixed per kind: published -> maintainer
    reason: I checked the sources, the statement and the verifier against PRD L842.
  - kind: published             # sets one instance's `state: published`
    instance: n-0100
    date: 2026-12-01
    reviewer: <github login>
    role: maintainer
    reason: The instance's parameters and baseline match the cited source.
  - kind: reviewed              # sets `state: reviewed` (family, or one instance with `instance:`)
    date: 2026-12-02
    reviewer: <github login>
    role: scientific            # reviewed -> scientific
    reason: I confirmed the scientific status from the cited literature.
  - kind: statement-reviewed    # sets `statement.review: reviewed` for this statement version only
    statement_version: 1
    date: 2026-12-03
    reviewer: <github login>
    role: lean                  # statement-reviewed -> lean
    reason: Assumptions, domains and definitions match the cited result and it is not vacuous (PRD L851).
```

A `statement-reviewed` entry covers only the `statement_version` it names. A new statement version
(RULES 3.5) is `provisional` again until a new entry names it.

### The decision file for a catalog entry: `decisions/catalog/<entry>.yaml`

```yaml
problem: catalog/dark-matter    # catalog/<the entry's id>
submission_sha256: null
entries:
  - kind: published             # role maintainer
    date: 2026-12-01
    reviewer: <github login>
    role: maintainer
    reason: Sources checked; the summary, status and status-checked date are right.
  - kind: resolved              # sets `status: resolved`; role scientific only
    date: 2026-12-05
    reviewer: <github login>
    role: scientific
    reason: The cited result settles the question; see the evidence.
    evidence: [https://example.org/the-paper]
```

`reviewed` on a catalog entry uses `role: scientific`.

## What does not count

- An entry whose reviewer does not hold its role in `contracts/roster.yaml` `people`. Where the
  roster's `decision_roles` names the kind, the role must be that one.
- An entry for another target: another family, another instance, another statement version or another
  catalog entry. Also a `reviewed` entry offered for a `published` value, or the reverse.
- A file at any other path, a file whose `problem` does not match its path, a file with a
  `submission_sha256`, or a file that fails the schema. The schema rejects:
  - a name in place of a login;
  - a missing or wrong `role`;
  - `instance` on a kind other than `published` or `reviewed`.
- These kinds in a submission's decision file or in `instance.yaml`. A family's
  `scientific_status: resolved` still uses a `resolved` entry under `decisions/<family>/<instance>/`
  (RULES 1.2).
