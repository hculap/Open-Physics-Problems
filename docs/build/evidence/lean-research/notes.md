<!-- Research notes by the Lean research subagent, 2026-11-29. Desk research from primary sources; nothing here has been run. The Lean spike (evidence/spike-lean/) is what establishes facts. -->

# Lean judge research notes: `lake comparator --paranoid` + Physlib on GitHub `ubuntu-24.04`

Research date: 2026-11-29. Raw downloads are in `raw/` next to this file. Physlib source at the pinned
commit is in `physlib-src/`. Every number below carries its source and scope.

---

## 0. Pinned versions (recommendation)

| Item | Pin | Evidence |
|---|---|---|
| Lean toolchain | `leanprover/lean4:v4.36.0` (stable, published 2026-11-16) | `gh api repos/leanprover/lean4/releases`: `v4.36.0 2026-11-16T15:45:27Z prerelease=false`; latest is `v4.37.0-rc1` (2026-11-18, prerelease) |
| Physlib | tag `v4.36.0` = `7d983883c51c3b2519026b9fff4a1d9d6bc44ad2` (2026-11-20, "chore: toolchain update to v4.36.0 (#2120)") | `gh api repos/leanprover-community/physlib/tags`: `v4.36.0 7d983883c5`. Alternative: master HEAD `ef0190f1b59a6504b8e4f7815a24fecbcce7f90c` (2026-11-29), which has the same toolchain and identical dependency revisions |
| Mathlib | `fc4f59e577feb1a4956671bc04ac18aaaf8cd842` (= Mathlib tag `v4.36.0`), inherited through Physlib | Physlib `lake-manifest.json` at both 7d98388 and ef0190f: `"rev": "fc4f59e577feb1a4956671bc04ac18aaaf8cd842", "name": "mathlib", "inputRev": "v4.36.0"`. `gh api repos/leanprover-community/mathlib4/git/ref/tags/v4.36.0` returns `commit fc4f59e577feb1a4956671bc04ac18aaaf8cd842` |
| bubblewrap | 0.12.0 built from the release tarball, sha256 `9760d007363e3abba7c747489910f9f82d9fca53ba3bd3282e396fa3c97a3314` (from lean-eval `scripts/install_bwrap.sh`). Upstream latest is v0.13.1 (2026-10-14) | see §3 and §8 |

The other Physlib dependency pins (identical at the tag and on master): plausible `054b228c`, LeanSearchClient `4fb58e74`,
importGraph `8370c640`, proofwidgets `2f0f3520`, aesop `66ff77cf`, Qq `ff055a2f`, batteries `b4b25a38`, Cli `50810f72`.

---

## 1. Lean reference: Validating a Lean Proof + Lake reference

Sources:
- https://lean-lang.org/doc/reference/latest/ValidatingProofs/ (raw text in `raw/validating.txt`)
- https://lean-lang.org/doc/reference/latest/Build-Tools-and-Distribution/Lake/ (raw text in `raw/lake.txt`, §25.1.5.8)
- **Caveat:** `/latest/` documents **4.37.0-rc1**. The page's own docstring links point to `reference/4.37.0-rc1/`. For v4.36.0 the
  authoritative text is the CLI help in `src/lake/Lake/CLI/Help.lean@v4.36.0` (`raw/lean4/Help-v4.36.0.lean`) and the implementation
  `src/lake/Lake/CLI/Check.lean@v4.36.0` (`raw/lean4/Check-v4.36.0.lean`).

### Syntax
- Reference (4.37.0-rc1): `lake comparator [--config= file] [--challenge-from-export= file] [--solution-from-export= file] [--paranoid] [--inadvisably-no-sandbox] [--json]`
- **v4.36.0 help text (authoritative for our pin), no `--json`:**
  ```
  USAGE:
    lake comparator [--config <FILE>] [--challenge-from-export <FILE>]
                    [--solution-from-export <FILE>] [--paranoid]
                    [--inadvisably-no-sandbox]
  ```
  `--json` arrives in 4.37: release notes v4.37.0: "introduces support for a --json flag on lake comparator and lake check."
- Config default: "By default, the configuration is read from comparator.json in the current directory. The --config=FILE option specifies a different file."
- `--paranoid`: "The --paranoid flag adds every external checker that is distributed with Lean: leanchecker-paranoid, lean4lean, nanoda, con-leche, and con-ron. The solution must be accepted by each of these external checkers, in addition to the configured external kernels and Lean's kernel."
  The v4.36.0 code (`bundledKernels`) runs `leanchecker-paranoid --silent --from-export`, `lean4lean --import`, `nanoda_bin`, `con-leche`, `con-ron` from `lean.binDir`.
- `--inadvisably-no-sandbox`: "runs the build, the export, and the checkers directly, without bubblewrap. While this makes it possible to run lake comparator on platforms other than Linux, the untrusted project's code then runs with all of the invoking user's permissions, so the result is not trustworthy. It is intended only for experts who provide isolation by other means."
- Exit codes (v4.36.0 help): `0 accepted`; `1 rejected: statement mismatch, forbidden axiom, kernel rejection, or a build that did not succeed`; `2 could not start: bwrap or the manifest is missing, or the configuration is missing, unreadable or malformed`.
  **But** in `Check.lean@v4.36.0`, `runComparator` returns 1 for *any* exception, including `Child exited with N` from a sandboxed step, and `mkContext` only checks that bwrap exists on PATH. So a userns denial, a resolution/network failure or an OOM-killed kernel also gives exit 1. lean-eval SECURITY.md agrees: "exit 1 can include runtime infrastructure failures, so retain raw diagnostics. Resource exhaustion is not evidence of an invalid theorem." **Only exit 0 is a verdict.** Never infer acceptance from log text: the untrusted build prints into the same stream.
- Manifest requirement (v4.36.0 help): "The project has to carry a `lake-manifest.json`, because dependencies are resolved inside the sandbox and it cannot write to the project directory."
- Gold-standard recommendation (Validating page): "In a malicious situation it should always be invoked with the --paranoid flag, which checks the result using several independently-written kernels, as opposed to just Lean's built-in kernel."

### Which version introduced it
- comparator README: "This project has been merged into core as of Lean release v4.35.0 in the form of `lake comparator` and the accompanying `lake check`."
- Release notes v4.35.0: "#14885 and #15146 add lake comparator, a frontend to comparator ..." and "The release toolchain now also includes the external checkers lean4lean (#15048), nanoda (#15099), con-leche (#15130) and con-ron (#15153), together with leanchecker-paranoid ..."
- `Check.lean` does not exist at tag v4.34.0 (HTTP 404). Its blob sha is the same at v4.35.0 and v4.36.0 (`8ec393aa...`), so the comparator code did not change between those releases.

### Configuration keys (Lake ref §25.1.5.8.2, and the `Config` structure in v4.36.0 code)
- `challenge_module` (required), `solution_module` (required), `theorem_names` (required, array),
  `permitted_axioms` (required, array), `definition_names` (optional), `external_kernels` (optional object, name → non-empty argv array),
  `enable_nanoda` (bool; "It may be true only when external_kernels is empty or omitted").
- v4.36.0 help: "`permitted_axioms` is deliberately not defaulted: it is what the verdict means, so the challenge author states it. The three above are the ones `#print axioms` treats as a clean proof." (i.e. `propext`, `Quot.sound`, `Classical.choice`).
- The code also exports `primitiveTargets` (Nat.add ... outParam) and, if `Quot.sound` is permitted, `Quot, Quot.mk, Quot.lift, Quot.ind`. "Both Challenge and Solution therefore need to import the default prelude." (comparator README)

### Requirements (Lake ref §25.1.5.8.1, verbatim list)
- "Everything (transitively) imported by the challenge file is trusted."
- "The Lake configuration file lakefile.toml or lakefile.lean, along with the manifest file lake-manifest.json and all the dependencies they require, is trusted."
- "The build starts from a clean state. There is no pre-existing .lake directory."
- "bubblewrap is available for sandboxing the build of the solution. ... bubblewrap is only available on Linux systems; as a result, comparator can only be safely used on Linux."
- "lake comparator is not running as a privileged user."
- "The kernels used to check the proof do not have a soundness issue that causes them all to accept an incorrect proof."
- "The solution file does not make use of unknown exploits against other software or hardware on the machine on which verification is performed."

**Conflict:** the "no pre-existing .lake" rule against the Mathlib cache. Every working deployment prefetches the Mathlib cache before running the comparator:
gravity-in-lean (`lake exe cache get` step) and lean-eval (lean-action `use-mathlib-cache: true`). The comparator README allows it:
"Note that running `lake exe cache get` to download a Mathlib cache is acceptable before running the comparator if you trust the cache to not be modified as to, e.g. contain different definitions from the one you would expect."
It also lists as assumption 2: "You have not previously tried to compile the `Solution` file or any other potentially adversarial files".
Our recipe is a deliberate, documented deviation: trusted prefetch happens, Solution.lean is copied in afterwards, and each submission gets a fresh job.

### Sandbox (Lake ref §25.1.5.8.3, and code)
- "The root filesystem is read-only ... Home directories are hidden ... Writes are confined to the project's .lake directory. Only dependency resolution has network access ... The build, the export, and any external checkers run without a network."
- Sandbox binary: "The sandbox executable name is determined by the COMPARATOR_BWRAP environment variable, defaulting to bwrap if this is not set. The executable is resolved via the PATH."
- v4.36.0 help: "`bubblewrap` is required, and needs either unprivileged user namespaces or to be installed setuid root."
- v4.36.0 code, `buildSandboxArgs`: `--ro-bind / /  --tmpfs /home --tmpfs /root --tmpfs /run/user --tmpfs /tmp --dir /tmp/home --dev /dev --proc /proc --clearenv`,
  then `--ro-bind` for readablePaths (`projectDir`, the toolchain `leanPrefix` (sysroot), `lakeHome`), and `--bind` for writablePaths (`projectDir/.lake`), then
  `--setenv HOME /tmp/home --unshare-all --die-with-parent --new-session` (+ `--share-net` for resolution only). Build/export steps also `--tmpfs /run /var`.
  The Context comment says: "Bound into the sandbox: an `elan` toolchain lives under the home directory it covers." So **elan under `$HOME/.elan` works**: the toolchain sysroot is bound back read-only.
- Env passed into sandbox: only `PATH`, `HOME` (overridden), `LEAN_ABORT_ON_PANIC` (exporter also gets `LEAN_PATH`). So job-level `LAKE_CACHE_DIR`, `LAKE_CONFIG`, `GITHUB_TOKEN` and the rest **do not reach** sandboxed code.
- Order (`compareIt`): resolve (`lake env`, network on) → `lake build Challenge` → export Challenge → `lake build Solution` → export Solution → compare + axiom check (outside the sandbox) → kernels (each sandboxed, cwd = tmpdir) with Lean's default kernel last.
- Requires `git` and `env` on PATH (`mkContext`).

---

## 2. Standalone comparator README (leanprover/comparator@master)

Source: https://raw.githubusercontent.com/leanprover/comparator/master/README.md (copy: `raw/comparator-README.md`)
- Deprecated: "This project has been merged into core as of Lean release v4.35.0 in the form of `lake comparator` and the accompanying `lake check`. Users are advised to migrate their validations setups to these tools as they are the only ones guaranteed to receive further security and performance improvements."
- Config: `{"challenge_module": "Challenge", "solution_module": "Solution", "theorem_names": ["todo1"], "permitted_axioms": ["propext", "Quot.sound", "Classical.choice"]}`.
  "Where `Challenge.lean` contains at least a theorem named `todo1` that has a `sorry` (or any other proof) and `Solution.lean` is provided by a party trying to convince you that they have proven `todo1` by writing out the same theorem but with a proper proof attached."
- Layout: both modules are libraries of one Lake project. Dev example `lakefile.toml`:
  ```toml
  name = "comparatortest"
  version = "0.1.0"
  [[lean_lib]]
  name = "Solution"
  [[lean_lib]]
  name = "Challenge"
  ```
- Old (landrun) era: needed `landrun` from `main` source plus `lean4export` on PATH, and optional nanoda. Env overrides were `COMPARATOR_LANDRUN`, `COMPARATOR_LEAN4EXPORT`, `COMPARATOR_NANODA`.
  It was invoked under `systemd-run --property=RestrictAddressFamilies=~AF_UNIX --user --pty ...` because of a landrun weakness ("will be fixed in Linux 7.1").
  **Obsolete for `lake comparator`.** v4.35.0 notes: "builds and exports the code lake challenge judges inside a further restricted bubblewrap sandbox rather than landrun".
- Definition holes: "all definition hole solutions **must** always be checked with an additional (potentially human) verifier." (relevant for any problem that asks to *construct* something)
- "if you have obtained a fully pre-built `.lake` directory through other means and without compromising your checking environment, `Solution.lean` will not be rebuilt."

---

## 3. leanprover/lean-eval (and lean-eval-submissions)

Files read: `.github/workflows/ci.yml`, `scripts/install_bwrap.sh`, `SECURITY.md`, `scripts/sandbox_engaged_probe.py`,
`scripts/fetch_dependency_caches.{sh,py}`, `EvalTools/RunEval.lean`, plus `leanprover/lean-eval-submissions/.github/workflows/evaluate-attempt.yml` (all in `raw/lean-eval/`).
License: Apache-2.0.

- Toolchain: `lean-toolchain` = `leanprover/lean4:v4.37.0-rc1` (the benchmark also supports v4.36.0 and v4.35.0 configurations, see `supported-toolchains.json`).
- **Elan/toolchain:** installed with `leanprover/lean-action@38fbc41a...` (v1.5.0), i.e. elan under `$HOME`. No special location.
  Its safety comes from Lake binding the sysroot read-only and from path filtering. SECURITY.md: "It uses Lake's supplied `LAKE` and `LEAN_SYSROOT` paths outside writable roots. Keep this filtering: supervisor tool lookups must not execute a program planted in a workspace build directory."
- **Production runners are Ubuntu 24.04** (Namespace, not GitHub-hosted): `runs-on: nscloud-ubuntu-24.04-amd64-16x32-with-features` (32x64 for the large tier).
  lean-eval's own CI runs on `ubuntu-latest`, which is now 26.04.
- **bubblewrap install** (ci.yml, `security_toolchains` job):
  ```yaml
  - name: Install bubblewrap
    run: |
      sudo apt-get update
      sudo apt-get install --yes meson ninja-build libcap-dev
      bwrap_path=$(bash scripts/install_bwrap.sh "$RUNNER_TEMP/lean-eval-bwrap")
      echo "COMPARATOR_BWRAP=$bwrap_path" >> "$GITHUB_ENV"
  ```
  `install_bwrap.sh` (key lines):
  ```bash
  # Build bubblewrap from the pinned upstream release tarball, in the trusted phase ...
  # On kernels where unprivileged user namespaces are AppArmor-restricted (Ubuntu 24.04:
  # kernel.apparmor_restrict_unprivileged_userns=1) a profile naming this binary is loaded;
  # it grants nothing but the `userns` permission, and only to this path.
  BWRAP_VERSION="0.12.0"
  BWRAP_SHA256="9760d007363e3abba7c747489910f9f82d9fca53ba3bd3282e396fa3c97a3314"
  curl --fail --location --silent --show-error --proto '=https' --tlsv1.2 \
    --output "$work/bubblewrap.tar.xz" \
    "https://github.com/containers/bubblewrap/releases/download/v${BWRAP_VERSION}/bubblewrap-${BWRAP_VERSION}.tar.xz"
  echo "${BWRAP_SHA256}  $work/bubblewrap.tar.xz" | sha256sum --check --quiet
  tar -xJf "$work/bubblewrap.tar.xz" -C "$work"
  ( cd "$work/bubblewrap-${BWRAP_VERSION}"
    meson setup build -Dselinux=disabled -Dman=disabled -Dbash_completion=disabled \
      -Dzsh_completion=disabled -Dtests=false >/dev/null
    ninja -C build >/dev/null )
  install -m 0755 "$work/bubblewrap-${BWRAP_VERSION}/build/bwrap" "$PREFIX/bwrap"
  if [ "$(sysctl -n kernel.apparmor_restrict_unprivileged_userns 2>/dev/null || echo 0)" = 1 ]; then
    profile="/etc/apparmor.d/palomar-bwrap"
    printf '%s\n' 'abi <abi/4.0>,' 'include <tunables/global>' \
      "profile palomar-bwrap $PREFIX/bwrap flags=(unconfined) {" '  userns,' '}' \
      | sudo tee "$profile" >/dev/null
    sudo apparmor_parser -r "$profile"
  fi
  "$PREFIX/bwrap" --version >&2
  echo "$PREFIX/bwrap"
  ```
  Why not apt: "Palomar binds into candidate-written trees on every phase after the first, which is the pattern GHSA-pxhw-h44j-8pfx (fixed in 0.12.0) concerns, so the distribution's older package is not used."
- **Read-only prebuilt dependencies:** a shared `.lake/packages` tree, symlinked into each problem workspace, plus a trusted `COMPARATOR_BWRAP` wrapper that re-binds it read-only after Lake's masks.
  SECURITY.md: "Scoring creates a trusted temporary `COMPARATOR_BWRAP` wrapper to bind the root's canonical shared package directory read-only after Lake's masking mounts. The wrapper embeds the real bubblewrap and cache paths because Lake launches it with an empty environment."
  `RunEval.lean` `withCacheSandbox` writes an sh script that inserts `--ro-bind <root>/.lake/packages <same>` just before the `--` argument and `exec`s the real bwrap.
  ci.yml (catalog job): `mkdir -p "generated/$problem/.lake"; ln -s "$GITHUB_WORKSPACE/.lake/packages" "generated/$problem/.lake/packages"; cp lake-manifest.json "generated/$problem/lake-manifest.json"`.
- **Third-party library oleans** (`fetch_dependency_caches.py`): sets `LAKE_CONFIG=<tmp toml with [[cache.service]]>`, `LAKE_ARTIFACT_CACHE=true`, `LAKE_RESTORE_ARTIFACTS=true`.
  It then runs `lake -v cache get --service <svc> --repo <repo> --package <pkg> --rev <rev> --mappings-only` and `lake -v --no-build build +<Module>...`.
  It **fails if anything was compiled**: `if re.search(rf"Built (?:{roots})(?:[.\s]|$)", log): raise RuntimeError("a dependency module was compiled instead of downloaded")`.
  `LAKE_RESTORE_ARTIFACTS=true` puts the oleans at canonical build-dir paths, so they stay usable after the sandbox masks the cache dir.
- **userns:** handled by the AppArmor profile above. SECURITY.md: "Ubuntu's user-namespace restriction is handled by an AppArmor profile granting userns permission to that executable. Failure to create a sandbox is an error; there is no unsandboxed fallback."
- **Paranoid?** SECURITY.md: "It unconditionally registers the toolchain's bundled NanoDa ... `--paranoid` is not enabled." So lean-eval is **not** a `--paranoid` precedent.
- Permitted axioms: "The permitted axioms are `propext`, `Quot.sound`, and `Classical.choice`."
- Submissions pipeline hygiene (lean-eval-submissions `evaluate-attempt.yml`):
  ```yaml
  - name: Strip git state before running untrusted Lean
    # Both checkouts: Lake exposes the host read-only, so any
    # authenticated remote left in a `.git/config` anywhere the
    # sandbox can stat it is readable by the untrusted Lean elaborator.
    run: rm -rf .git lean-eval/.git
  ```
  Also: "The evaluate job deliberately omits actions:write ... instead of broadening the token available to the job that runs untrusted Lean." Trusted phase "runs before the submission source is unpacked or any untrusted Lean runs."
  Probes are run before unpacking the submission (`sandbox_engaged_probe.py`, `env_dump_probe.py`).

---

## 4. flujo-app/gravity-in-lean PR #63

https://github.com/flujo-app/gravity-in-lean/pull/63, "Comparator for every audited statement, run on GitHub", merged 2026-11-24T21:31:01Z.
Workflow `.github/workflows/compare.yml` (copy in `raw/gravity/compare.yml`). Toolchain `leanprover/lean4:v4.36.0`, Mathlib `fc4f59e577feb1a4956671bc04ac18aaaf8cd842` (**same pins as ours**).

```yaml
jobs:
  compare:
    runs-on: ubuntu-latest
    timeout-minutes: 120
    steps:
      - uses: actions/checkout@v7
      - name: The question matches Audit.lean
        run: python3 scripts/comparator/make_challenge.py --check
      - name: Lake's sandbox (bubblewrap)
        run: |
          sudo apt-get update -qq
          sudo apt-get install -y -qq bubblewrap time
          # Ubuntu's AppArmor stops ordinary users from making the namespaces the sandbox is built
          # from; allow it on this throw-away machine.
          sudo sysctl -w kernel.apparmor_restrict_unprivileged_userns=0 || true
          bwrap --ro-bind / / --unshare-all true && echo "bwrap works"
      - name: Lean, from elan
        run: |
          curl -sSfL https://raw.githubusercontent.com/leanprover/elan/master/elan-init.sh -o elan-init.sh
          sh elan-init.sh -y --no-modify-path --default-toolchain none
          rm elan-init.sh
          echo "$HOME/.elan/bin" >> "$GITHUB_PATH"
      - name: mathlib's prebuilt files
        # Outside the sandbox. Every mathlib declaration the answer uses is checked again by the
        # checkers below. The project's own code is built only inside the sandbox.
        run: lake exe cache get
      - name: lake comparator --paranoid
        run: |
          set -o pipefail
          /usr/bin/time -v lake comparator --paranoid 2>&1 | tee compare.log
      - name: Keep the log
        if: always()
        uses: actions/upload-artifact@v7
        with: { name: compare-log, path: compare.log, if-no-files-found: ignore }
```
Project layout: `lakefile.toml` declares `[[lean_lib]] name = "Challenge" srcDir = "comparator"`; `comparator.json` has `"challenge_module": "Challenge", "solution_module": "Audit"` and 58 theorem names.
PR body: "`connectionUnique` can't be asked: the statement files already import its proof, so its name is taken." In other words, a Challenge theorem name must not already exist in the imports.

**Run 45517774723** (main push, 2026-11-25, success). Log saved at `raw/gravity/run-45517774723.log`.
- Runner: "Image: ubuntu-26.04", "Version: 20261116.202.1". **Not 24.04.**
- Step "Lake's sandbox": 4 s. The log prints `kernel.apparmor_restrict_unprivileged_userns = 0` and `bwrap works`.
- Step "mathlib's prebuilt files" (includes elan downloading the v4.36.0 linux toolchain and 9117 Mathlib cache files, "Decompressed 9117 file(s)"): 00:24:09 → 00:25:25 = **76 s** (scope: that run, ubuntu-26.04).
- Step "lake comparator --paranoid": `Elapsed (wall clock) time: 16:21.35`. (`Maximum resident set size (kbytes): 1087544` sits next to `User time (seconds): 29.94` and `Percent of CPU this job got: 3%`, so `time -v` measured only the Lake supervisor. Sandboxed build and kernel memory are **unmeasured**.) Scope: 58 statements, solution export of
  56,122 declarations ("lean4lean ... checked 56122 declarations"), ubuntu-26.04. Phase breakdown from timestamps:
  - Resolving + Building Challenge: 00:25:26 → 00:27:21 (~1m55s); Building Audit (Solution): 00:27:21 → 00:32:10 (~4m49s, including the export)
  - Lean paranoid kernel 2m28s; lean4lean 2m24s; nanoda 32s; con-leche 1m03s; con-ron 1m06s; Lean default kernel 2m03s. Kernels total about 9.6 min.
- Earlier PR run 45483949294 (PR branch `comparator-all-ci`): comparator step 20:46:26 → 20:59:00 = 12m34s (statement count of that commit not checked; ubuntu-latest).

---

## 5. Physlib

Repo `leanprover-community/physlib` (homepage https://physlib.io), default branch `master`, HEAD `ef0190f1b59a6504b8e4f7815a24fecbcce7f90c` (2026-11-29T07:14:39Z).
- `lean-toolchain`: `leanprover/lean4:v4.36.0` (at master and at tag v4.36.0).
- `lakefile.toml`: `name = "Physlib"`, `enableArtifactCache = true`, `restoreAllArtifacts = true`, `defaultTargets = ["Physlib", "QuantumInfo"]`,
  `[[require]] name = "mathlib" git = "https://github.com/leanprover-community/mathlib4.git" rev = "v4.36.0"`,
  libs `Physlib`, `PhyslibAlpha`, `QuantumInfo` (all `moreLeanArgs = ["-Dweak.says.verify=true"]`).
  So `import Physlib` imports everything (692 Physlib modules at 7d98388, per my header scan). **Use narrow imports** such as `import Physlib.QuantumMechanics.HarmonicOscillator.OneDimension.Basic`.
  Package name for `[[require]]` is `Physlib`.
- All Physlib files use the module system (`module`, `public import ...`, `@[expose] public section`). Physlib does **not** set `requiresModuleSystem`.
  Non-module Challenge/Solution files can import them (gravity-in-lean's plain-file Challenge works on v4.36.0 against module-system Mathlib). The `requiresModuleSystem` / `allowNonModules` options are described in the **4.37.0-rc1** Lake docs ("Lake emits a warning whenever a module imports a module of this code unit without itself using the module system"). They do not appear in `PackageConfig.lean@v4.36.0` (grep count 0), and Physlib does not set them, so they are irrelevant at our pin.
- Tags: `v4.36.0 7d983883c5`, `v4.35.0 af04d60bcd`, `v4.34.1`, `v4.34.0`, ... No GitHub Releases.
- **Mathlib cache:** yes, `lake exe cache get` covers `fc4f59e5`. Physlib's own publish-cache run 44757219306 (2026-11-20, manifest at fc4f59e5) shows "Downloaded: ... [attempted .../9117" (full set), and gravity-in-lean downloaded the same 9117 files for the same rev.
- **Physlib's own cache:** yes, a Lake artifact cache in Cloudflare R2. `lake-cache.toml`:
  `cache.defaultService = "physlib-r2"`, `artifactEndpoint = "https://lake-cache.physlib.io/artifacts"`, `revisionEndpoint = "https://lake-cache.physlib.io/revisions"`. Published per master commit under scope `physlib-master/<toolchain>/physlib` (and `/alpha`).
  Fetch inside Physlib: `lake exe get_cache` = `lake exe cache get` + `LAKE_CONFIG=$PWD/lake-cache.toml lake cache get --scope=physlib-master/leanprover-lean4-v4.36.0/physlib`.
  The publish run for tag commit 7d98388 succeeded, so its mappings should exist. **Using it as a dependency from a downstream project is untested**: it would need `--package Physlib --rev 7d98388...` plus `LAKE_RESTORE_ARTIFACTS=true`, following lean-eval's pattern. For a narrow import we don't need it.
- **Build time:** publish-cache run 44757219306 (2026-11-20, ubuntu-26.04, outside any sandbox, Mathlib cache present, Physlib cache **empty**: "error: physlib-master/leanprover-lean4-v4.36.0/physlib: no outputs found in 100 revisions from HEAD") built Physlib + QuantumInfo, 10,473 Lake jobs, 14:51:51 → 15:06:46 = **~14m55s**. PhyslibAlpha took 24m57s in the same run.
  The warm-up import `Physlib.QuantumMechanics.HarmonicOscillator.OneDimension.Basic` has **12 Physlib modules** in its import closure (my header scan, identical at tag 7d98388 and at ef0190f). `import Physlib` has 692 at 7d98388 (719 at ef0190f).
  Estimate (not measured): 1–3 min to compile those inside the sandbox on a 4-vCPU runner.
- **Warm-up target:** `QuantumMechanics.OneDimension.HarmonicOscillator.ξ_sq`, file `Physlib/QuantumMechanics/HarmonicOscillator/OneDimension/Basic.lean`, line 119 at both 7d98388 and ef0190f:
  ```lean
  noncomputable def ξ : ℝ := √(ℏ / (Q.m * Q.ω))          -- line 104
  lemma ξ_sq : Q.ξ^2 = ℏ / (Q.m * Q.ω) := by               -- line 119
    rw [ξ]
    apply Real.sq_sqrt
    ...
  ```
  `structure HarmonicOscillator where m : ℝ; ω : ℝ; hω : 0 < ω; hm : 0 < m` (line 63). `ℏ` is `Constants.ℏ : Subtype fun x : ℝ => 0 < x := ⟨1.054571817e-34, by norm_num⟩` in `Physlib/QuantumMechanics/PlanckConstant.lean`. It is a `def`, not an axiom.
  The file was last changed 2026-08-17 (a50684a191, "chore: Bump 4.33"), so it has been stable for about 3.5 months.
  Alternatives: `Constants.ℏ_pos` (PlanckConstant.lean; imports only Mathlib), and `...HarmonicOscillator.one_over_ξ_sq : (1/Q.ξ)^2 = Q.m * Q.ω / ℏ`.

---

## 6. linux aarch64 build

`gh api repos/leanprover/lean4/releases/tags/v4.36.0` assets include `lean-4.36.0-linux_aarch64.tar.zst` (609,060,873 B) and `.zip`.
I streamed the tarball listing on this server (`raw/aarch64-listing.txt`). `bin/` contains `lake`, `lean`, `leanexport`, `leanchecker`, `leanchecker-paranoid`, `lean4lean`, `nanoda_bin`, `con-leche`, `con-ron`, `leantar`, ...
So the **full `--paranoid` checker set ships for aarch64**. GitHub also offers `ubuntu-24.04-arm` runners (runner-images README).

Local box (the build machine, aarch64, Ubuntu 24.04): `kernel.apparmor_restrict_unprivileged_userns = 1`, apt `bubblewrap 0.9.0-1ubuntu0.3`.
`bwrap --ro-bind / / --unshare-all true` → exit 0, **but only because of a locally added `/etc/apparmor.d/bwrap` profile** (`profile bwrap /usr/bin/bwrap flags=(unconfined) { userns, ... }`, which no dpkg package owns).
That is indicative only, not evidence about stock runners. elan/lean are not installed here.

---

## 7. Physlib TODO list (https://physlib.io/todo)

A browsable list of 211 open items across subfields (Particles 33, Classical Mechanics 48, Quantum Mechanics 48, Relativity 25, Cosmology 17, QFT 8, Quantum Information 8, ...).
The page says: "This list includes entries from Lean files and open Physlib issues labeled `TODO` on GitHub." Entry types (filterable): TODO Items, Informal Definitions, Informal Lemmas, Semiformal Results, Sorryful Results, GitHub Issues.
Each entry shows its type, the Lean module or declaration name, a description, a "Line N on GitHub" link, and a tag/ID.
It is generated by `lake exe TODO_to_yml` (`scripts/website/TODO_to_yml.lean`: "The TODO yml file is used to generate the TODO list for the website ... It collects ... TODO items `TODO ...`. Informal definitions and lemmas. Semi-formal results.").
There are 129 `TODO "..."` commands in `Physlib/` (e.g. the QHO file: `TODO "Generalize 1d harmonic oscillator to d dimensions and SpaceDHilbertSpace."`).

---

## 8. Ubuntu 24.04 specifics

- GitHub runner-images README: "Ubuntu 24.04 | x64 | `ubuntu-24.04`"; `ubuntu-latest` = 26.04. Ubuntu2404 image README: "OS Version: 24.04.5 LTS", "Kernel Version: 7.0.0-1020-azure", "Image Version: 20261122.23.1", Ninja 1.13.2, zstd 1.5.7. bubblewrap and meson are **not** preinstalled.
- apt bubblewrap on noble = `0.9.0-1ubuntu0.3` (Launchpad, published 2026-09-17/18). Changelog:
  ```
  bubblewrap (0.9.0-1ubuntu0.3) noble-security; urgency=medium
    * SECURITY REGRESSION: Incompatibility with Flatpak (LP: #2167621)
      - debian: Drop CVE-2026-87766
  ```
  So the **apt package currently lacks the CVE-2026-87766 / GHSA-pxhw-h44j-8pfx fix**. Advisory: "Sandbox escape: symlink traversal via /oldroot allows writing files outside sandbox during setup ... This has been fixed in the 0.12.0 release".
  Whether Lake's mounts (`--bind <proj>/.lake`, `--ro-bind <proj>/.lake` after the solution build wrote into it) hit this pattern is unanalysed. Prefer 0.12.0+ from source.
- userns: Ubuntu 24.04 defaults to `kernel.apparmor_restrict_unprivileged_userns=1` (lean-eval comment). Fix: either a per-binary AppArmor profile (lean-eval) or `sysctl -w ...=0` (gravity, "on this throw-away machine").
- Privilege: the GitHub `runner` user has passwordless sudo. bwrap sets no_new_privs, so setuid binaries (sudo) are ineffective inside the sandbox. Strict reading of "not running as a privileged user" suggests running `lake comparator` as a dedicated non-sudo user (optional hardening; untested).
- Credentials: Lake ro-binds `projectDir`, so `.git/config` there is readable by untrusted code. Use `persist-credentials: false` and `rm -rf .git` before the comparator (lean-eval-submissions does this). `$RUNNER_TEMP` (/home/runner/work/_temp) is under `/home` and therefore masked.

---

## 9. Proposed judge project (trusted files)

```
judge/
  lean-toolchain        # leanprover/lean4:v4.36.0
  lakefile.toml
  lake-manifest.json    # produced once by `lake update` in a trusted env, committed
  comparator.json
  Challenge.lean        # trusted statement, sorry
  Solution.lean         # placeholder; overwritten by the submission at judge time
```
`lakefile.toml`:
```toml
name = "OPPJudge"

[[require]]
name = "Physlib"
git = "https://github.com/leanprover-community/physlib.git"
rev = "7d983883c51c3b2519026b9fff4a1d9d6bc44ad2"   # Physlib tag v4.36.0

[[lean_lib]]
name = "Challenge"

[[lean_lib]]
name = "Solution"
```
`Challenge.lean` (plain non-module file. Fresh name, so there is no clash with `ξ_sq` already in scope):
```lean
import Physlib.QuantumMechanics.HarmonicOscillator.OneDimension.Basic

namespace OpenPhysicsProblems.Warmup
open Constants

theorem hoLengthSq (Q : QuantumMechanics.OneDimension.HarmonicOscillator) :
    Q.ξ ^ 2 = (ℏ : ℝ) / (Q.m * Q.ω) := by
  sorry

end OpenPhysicsProblems.Warmup
```
Reference `Solution.lean`: same header and statement, with the proof `:= Q.ξ_sq` (or `by rw [...ξ_sq]` if the elaborated forms differ).
Negative controls: a `sorry` solution (expect exit 1, sorryAx), a changed statement (expect exit 1), and one with a fresh `axiom` (expect exit 1).
`comparator.json`:
```json
{
  "challenge_module": "Challenge",
  "solution_module": "Solution",
  "theorem_names": ["OpenPhysicsProblems.Warmup.hoLengthSq"],
  "permitted_axioms": ["propext", "Quot.sound", "Classical.choice"]
}
```

## 10. Job recipe (ubuntu-24.04)

```yaml
judge:
  runs-on: ubuntu-24.04
  timeout-minutes: 90
  permissions: { contents: read }
  steps:
    - uses: actions/checkout@<pinned sha>          # TRUSTED ref only (base branch / main)
      with: { persist-credentials: false }
    - name: Stage the submission as data (no Lean runs on it yet)
      run: |
        # e.g. from the PR head, read ONE file without checking out the PR tree:
        # git fetch --depth=1 origin "$PR_SHA" && git show "$PR_SHA:submissions/<id>/Solution.lean" > "$RUNNER_TEMP/Solution.lean"
        test -s "$RUNNER_TEMP/Solution.lean"
    - name: Strip git state
      run: rm -rf .git
    - name: bubblewrap 0.12.0 from source + AppArmor userns profile
      run: |
        set -euo pipefail
        sudo apt-get update
        sudo apt-get install --yes meson ninja-build libcap-dev
        V=0.12.0; SHA=9760d007363e3abba7c747489910f9f82d9fca53ba3bd3282e396fa3c97a3314
        P="$RUNNER_TEMP/bwrap"; W="$(mktemp -d)"; mkdir -p "$P"
        curl --fail -L --proto '=https' --tlsv1.2 -o "$W/b.tar.xz" \
          "https://github.com/containers/bubblewrap/releases/download/v$V/bubblewrap-$V.tar.xz"
        echo "$SHA  $W/b.tar.xz" | sha256sum --check --quiet
        tar -xJf "$W/b.tar.xz" -C "$W"
        (cd "$W/bubblewrap-$V" && meson setup build -Dselinux=disabled -Dman=disabled \
           -Dbash_completion=disabled -Dzsh_completion=disabled -Dtests=false && ninja -C build)
        install -m 0755 "$W/bubblewrap-$V/build/bwrap" "$P/bwrap"
        if [ "$(sysctl -n kernel.apparmor_restrict_unprivileged_userns 2>/dev/null || echo 0)" = 1 ]; then
          printf '%s\n' 'abi <abi/4.0>,' 'include <tunables/global>' \
            "profile opp-bwrap $P/bwrap flags=(unconfined) {" '  userns,' '}' \
            | sudo tee /etc/apparmor.d/opp-bwrap >/dev/null
          sudo apparmor_parser -r /etc/apparmor.d/opp-bwrap
        fi
        "$P/bwrap" --ro-bind / / --unshare-all true && echo "bwrap works"
        echo "COMPARATOR_BWRAP=$P/bwrap" >> "$GITHUB_ENV"
      # Fallback (gravity-in-lean): sudo apt-get install -y bubblewrap
      #   && sudo sysctl -w kernel.apparmor_restrict_unprivileged_userns=0
      #   (apt 0.9.0-1ubuntu0.3 has the CVE-2026-87766 fix dropped)
    - name: elan + pinned toolchain
      run: |
        curl -sSfL https://raw.githubusercontent.com/leanprover/elan/master/elan-init.sh -o "$RUNNER_TEMP/elan-init.sh"
        sh "$RUNNER_TEMP/elan-init.sh" -y --no-modify-path --default-toolchain none
        echo "$HOME/.elan/bin" >> "$GITHUB_PATH"
        "$HOME/.elan/bin/elan" toolchain install leanprover/lean4:v4.36.0
    - name: Trusted prefetch (Mathlib cache only)
      working-directory: judge
      run: |
        lake exe cache get          # clones deps per the committed manifest, then 9117 Mathlib files
        git -C .lake/packages/Physlib rev-parse HEAD   # expect 7d983883c51c...
        # FALLBACK if the first run shows the in-sandbox Physlib build failing/rebuilding:
        # lake build Challenge   # trusted code only, BEFORE Solution.lean exists (lean-eval's trusted-phase pattern)
    - name: Place the submission (only this file)
      run: cp "$RUNNER_TEMP/Solution.lean" judge/Solution.lean
    - name: lake comparator --paranoid
      working-directory: judge
      run: |
        set +e -o pipefail
        lake comparator --paranoid 2>&1 | tee compare.log   # (/usr/bin/time needs `apt-get install time`)
        code=${PIPESTATUS[0]}
        echo "verdict_exit=$code"
        # Only 0 is a verdict. 1 = not accepted (rejection OR infrastructure failure: read the log). 2 = could not start.
        case $code in 0) echo ACCEPTED;; 1) echo "NOT ACCEPTED (see log)"; exit 1;; *) echo "COULD NOT RUN"; exit 2;; esac
    - uses: actions/upload-artifact@<pinned sha>
      if: always()
      with: { name: compare-log, path: judge/compare.log }
    # Never actions/cache-save .lake after the Solution was placed.
```

## 11. Risks and unknowns that only a real run settles

1. **No run of this stack on GitHub `ubuntu-24.04` exists yet.** gravity and Physlib logs say "Image: ubuntu-26.04". lean-eval production is Namespace `ubuntu-24.04` and lean-eval CI is `ubuntu-latest`. Things to confirm: the default sysctl value, that the bwrap 0.12.0 source build works with the image's meson/ninja/libcap, that the AppArmor profile loads, and the `bwrap works` smoke test.
2. **Physlib as a dependency compiled inside the sandbox has no precedent.** gravity compiled only its own root-package code in-sandbox; lean-eval restores library oleans in a trusted phase. Physlib sets `enableArtifactCache = true`/`restoreAllArtifacts = true`, while the sandbox clears env and sets `HOME=/tmp/home` (fresh tmpfs per bwrap call). It may simply rebuild, or it may **fail** (e.g. a cache write to a read-only path). Fallback: `lake build Challenge` in the trusted prefetch, before Solution.lean is placed. Check by counting `Built Physlib.` lines after "Building Challenge" and after "Building Solution" in compare.log.
3. **Module-system interaction.** Physlib's files are `module`s, and Challenge/Solution are plain files. Confirm the build gives at most warnings, and that the export/compare sees full definition bodies for everything in the statement's closure (e.g. `ξ`, `ℏ`, `HarmonicOscillator`).
4. **Statement elaboration.** Check that `(ℏ : ℝ)` in the Challenge elaborates to the same term as Physlib's `ℏ / (Q.m * Q.ω)`, so `Q.ξ_sq` closes it directly. If not, adjust the reference proof, not the comparator.
5. **`lake exe cache get` from a downstream root where Mathlib is transitive (via Physlib).** Standard practice, but confirm all 9117 files are fetched and nothing in Mathlib is rebuilt inside the sandbox.
6. **Kernel time/memory for a Physlib-derived export.** Gravity: 56,122 decls → about 9.6 min kernels / 16:21 total (its 58-statement run on ubuntu-26.04). Kernel memory was not measured (the 1.09 GB RSS is the Lake supervisor only). The warm-up export closure is unknown, so measure it. Watch con-leche/con-ron/nanoda on real-analysis terms (`Real.sqrt`, `deriv`).
7. **Network during resolution.** The sandboxed `lake env` step has network. With a committed manifest and packages already cloned it should be a no-op. Verify that nothing is fetched (no "cloning" lines).
8. **Privileged user.** `runner` has passwordless sudo. Inside bwrap, no_new_privs blocks setuid, but the reference says not to run as a privileged user. Optional hardening is a non-sudo `judge` user with read-only trusted files and only `.lake` writable. Untested.
9. **bwrap CVE-2026-87766 relevance** to Lake's specific mount list is unanalysed. Mitigated by using 0.12.0+.
10. **Toolchain drift.** v4.37.0-rc1 is out (adds `--json`, LEAN_NUM_THREADS passing, canonical definition holes). Physlib will move. Re-pin Lean, Physlib and Mathlib together, and rerun the warm-up plus the negative controls.
11. **Writable dependencies (design choice).** In this single-workspace layout `.lake/packages` (Mathlib, Physlib oleans) is writable during the Solution build (`writablePaths := #[dotLakeDir]`). That is gravity's model. It holds because the Challenge is built and exported **before** the Solution build, the comparison runs outside the sandbox, and every kernel replays the full Solution export, so tampered dependency oleans can only change the untrusted export, which is checked. Stricter option (lean-eval): keep a trusted shared `.lake/packages` outside the workspace, symlink it in, and pass a `COMPARATOR_BWRAP` wrapper script that inserts `--ro-bind <packages> <packages>` before `--`.
12. **Workflow trigger.** On `pull_request` a submitter can edit the workflow and the judge files in their PR. The job definition, lakefile, manifest, lean-toolchain, Challenge.lean and comparator.json must come from the default branch: a protected/required workflow, or a two-stage design where the PR only uploads Solution.lean as data. Only Solution.lean comes from the submission. Never `actions/cache`-save `.lake` after the Solution was placed. Each submission gets a fresh job.
13. **Nothing in §9–§10 has been executed.** It is a recipe assembled from sources, not a tested workflow.
