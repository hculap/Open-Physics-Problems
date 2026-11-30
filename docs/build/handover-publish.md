# Publishing, reviewing and resolving

This page covers two paths:
- **Publishing** (`draft` → `published`), on a maintainer's recorded instruction (D-040). The lead uses it
  today for the project's own content.
- **Reviewing and resolving** (`reviewed`, Lean `review: reviewed`, `resolved`). These stay person-only,
  through decision files. No agent and no waiver ever writes them.

The lead copies this page into `HANDOVER.md`.

The format is in:
- `contracts/RULES.md` 1.3, 1.4 and 3.3;
- `contracts/schemas/problem.schema.json` and `catalog.schema.json` (`published_by`);
- `contracts/schemas/decision.schema.json`.

`tests/contracts/test_no_agent_reviewed.py` enforces it on `main`, and names the file and the field of
every value that fails:
- every `published` value stands next to a valid `published_by`;
- every `reviewed` or `resolved` value stands next to a valid person's decision for exactly that target.

## Publishing on a maintainer's instruction (D-040)

D-040 lets the maintainer publish without a person's read:
- the Thomson family and its instances;
- the four formal families `lorentz-restricted-connected`, `solid-sphere-inertia-tensor`,
  `qho-hamiltonian-essentially-self-adjoint` and `qho-number-operators-essentially-self-adjoint`;
- the catalog's seed entries.

Any other content needs a new DECISIONS entry first.

### Before the flip

1. Fresh reviewer agents, which wrote none of the content, run the source check (D-040 d):
   - they re-fetch every source and compare each claim;
   - they write one file per item under `docs/build/evidence/content-check/`, for example
     `docs/build/evidence/content-check/thomson.yaml`.

   An item that fails stays `draft` and is listed in HANDOVER. Gaps the check finds are shown on the
   page and never filled in.
2. The maintainer's login holds `maintainer` in `contracts/roster.yaml` `people` (today: `hculap`).

### The flip, in one pull request per item or batch

In the file that holds the state, set `state: published` and add `published_by`.

```yaml
# problems/thomson/problem.yaml, or catalog/<entry>.yaml
state: published
published_by:
  login: hculap                 # holds `maintainer` in contracts/roster.yaml on the base commit
  decision: D-040               # an entry in docs/build/DECISIONS.md
  read_by_person: false         # no person read this content before it was published
  agent_check: docs/build/evidence/content-check/thomson.yaml   # must exist in the repository
```

- **A family:** its `published_by` also covers every instance whose `state` is `published`. An instance
  is never published under a draft family, and a draft never carries `published_by`.
- **A catalog entry:** credit stays as RULES 9 and D-030 say. An entry with `added_by: agent` credits no
  one.
- **A Lean statement:** it stays `review: provisional` (RULES 1.4). Its formal claim is
  `valid-provisional-statement` (RULES 1.2).
- **`read_by_person: false`:** every published item with it carries the label on its page and its list
  row, and in `problems.json` (D-040 c). That is the site's and the index's job, not this file's.
- **Gates:**
  - the `problem` and `catalog` routes validate the schema, so `published_by` must be well formed;
  - the roster, DECISIONS and agent-check facts are checked by the guard test on `main`;
  - nothing in the gate checks them yet (see "Not done yet").

### What else the flip changes, in the same pull request

The tests on `main` also read the state from these files:
- **`problems/thomson/statement.md`:** its status line names the new state (`state: published`) and
  still says "human gate 4" (`tests/thomson`). The README's "Everything here is a draft" line is
  reworded too, though no test reads it.
- **Each formal family's `statement.md`:** it says `` `state: published` `` in place of
  `` `state: draft` ``, and no other `state:` value appears on the page. `review: provisional` stays
  (`tests/formal`).
- **`reviewers`:** it stays `[]`. A family published with `read_by_person: false` names no approver
  (`tests/thomson`).
- **Thomson instances:** each instance to open gets `state: published` under `instances[]`. The
  family's `published_by` covers them.
- **The agent check:** the file named in `agent_check` lands first, or in the same PR.

### What a flip breaks today

A throwaway flip of Thomson, `lorentz-restricted-connected` and `catalog/dark-matter.yaml` (scratch
clone, never pushed) showed two failures outside this slice:
- **Catalog entry pages:** `tools/build_site.py` renders a published entry's page through
  `site/templates/catalog-entry.html`, whose line 13 tests `entry.status_note`. An entry with `status: open` has no `status_note`, so the build stops with a
  jinja2 `UndefinedError`. This breaks the `build-deploy` build step (`tests/ci/test_workflows.py`).
- **The CLI tests' pending list:** `tests/cli/conftest.py` line 19 names `opp-test/open-physics-problems`
  as the pending repository. Once an item is published, the index's `report_url` links name
  `hculap/Open-Physics-Problems`. `build_site.repo_slug` then refuses two repositories, so every
  `tests/cli` test that builds the real site fails.

### Not done yet

These are needed for the routes to hold the same line as the guard test. They are not in this slice:
- `tools/ci.py`:
  - the `problem` route and the `catalog` route (`tools/dev/catalog_check.py`) check that a new or
    changed `published_by` login holds `maintainer` on the base commit's roster;
  - they check that `decision` is a DECISIONS entry on the base commit;
  - they check that `agent_check` exists there.

  `catalog_check.py` today leaves publication state to the reviewer (its line 32).
- The site and the index show the D-040 label (`read_by_person: false`).

## Reviewing and resolving: a person's decision (later)

These need a person. Each needs a decision file next to the change, in the same PR. Steps:
1. Read what you approve:
   - the sources and the status, for a family or a catalog entry;
   - for a Lean statement, the assumptions, domains and definitions against the cited result, and that
     it is not vacuous (PRD L851).
2. Change the value in the data file:
   - `state: reviewed` on a family, or under `instances[]` for one instance;
   - `statement.review: reviewed`;
   - or, in `catalog/<entry>.yaml`, `state: reviewed` or `status: resolved`.

   An earlier `published_by` block may stay. On `reviewed` it means nothing: the item counts as read by a
   person and carries no "Not reviewed by a person" label (D-043).
3. Append one entry to the decision file. Create the file if it does not exist. Never edit or remove
   an earlier entry: the entries on `main` must stay an exact prefix.
4. Every person named as `reviewer` in a new entry approves the PR's head commit, and approves again
   after any new push.

### Before the first use

1. **The roster names the people** (human gate 8). An agent never adds a person to
   `contracts/roster.yaml`.
2. **`decision_roles` names the new kinds:**

   ```yaml
   reviewed: scientific
   statement-reviewed: lean
   ```

   The existing `resolved: scientific` covers a catalog `resolved`. The gate rejects a kind that
   `decision_roles` does not list.
3. **The gate, the index and the site read the two new paths:**
   - `decisions/<family>/family.yaml`
   - `decisions/catalog/<entry>.yaml`

   Today these still reject or skip anything but `decisions/<family>/<instance>/<hex>.yaml` and
   `instance.yaml`:
   - `tools/ci.py` `DECISION_PATH` and `decision_route_check`;
   - `tools/build_index.py` `DECISION`;
   - `tools/build_site.py` `DECISION_PATH`.

   The route has to check:
   - `problem` matches the path (`<family>`, or `catalog/<entry>`), and `submission_sha256` is null;
   - the entries on `main` are a prefix of the new list;
   - the target exists on `main`;
   - each new reviewer holds the entry's `role` on the base commit's roster;
   - each new reviewer approved the head commit.

   Until then the gate fails closed on these paths.

### `decisions/<family>/family.yaml`

```yaml
problem: thomson                # the family id; never `catalog`
submission_sha256: null
entries:
  - kind: reviewed              # sets the family's own `state: reviewed`
    date: 2026-12-02
    reviewer: <github login>    # a login, not a name
    role: scientific            # fixed per kind
    reason: I confirmed the scientific status from the cited literature.
  - kind: reviewed              # sets one instance's `state: reviewed`
    instance: n-0100
    date: 2026-12-02
    reviewer: <github login>
    role: scientific
    reason: The instance's baseline matches the cited source.
  - kind: statement-reviewed    # sets `statement.review: reviewed`, for this statement version only
    statement_version: 1
    date: 2026-12-03
    reviewer: <github login>
    role: lean
    reason: Assumptions, domains and definitions match the cited result and it is not vacuous (PRD L851).
```

A new statement version (RULES 3.5) is `provisional` again until an entry names it.

### `decisions/catalog/<entry>.yaml`

```yaml
problem: catalog/dark-matter    # catalog/<the entry's id>
submission_sha256: null
entries:
  - kind: reviewed              # sets `state: reviewed`
    date: 2026-12-04
    reviewer: <github login>
    role: scientific
    reason: I confirmed the scientific status and the status-checked date.
  - kind: resolved              # sets `status: resolved`
    date: 2026-12-05
    reviewer: <github login>
    role: scientific
    reason: The cited result settles the question; see the evidence.
    evidence: [https://example.org/the-paper]
```

A family's `scientific_status: resolved` still uses a `resolved` entry under
`decisions/<family>/<instance>/` (RULES 1.2).

### What does not count

- An entry whose reviewer does not hold its role in `contracts/roster.yaml` `people`. Where
  `decision_roles` names the kind, the role must also be that one.
- An entry for another target: another family, another instance, another statement version or
  another catalog entry.
- A file at any other path, a file whose `problem` does not match its path, a file with a
  `submission_sha256`, or a file that fails the schema. The schema rejects:
  - a name in place of a login;
  - a missing or wrong `role`;
  - `instance` on a kind other than `reviewed`;
  - the kind `published`, which D-040 replaced with `published_by`.
- `published_by` in place of any of these. It records a publication and never a review.
