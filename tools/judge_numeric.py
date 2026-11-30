# /// script
# requires-python = ">=3.12"
# dependencies = ["pyyaml==6.0.2", "jsonschema==4.23.0", "referencing==0.35.1"]
# [tool.uv]
# exclude-newer = "2026-11-01T00:00:00Z"
# ///
"""Numeric judge runner (docs/build/PLAN.md section 2.2).

    uv run tools/judge_numeric.py <problem_id> <solution> [--kind K] [--out FILE] [--budget S]
                                  [--head-sha SHA]

prints one judge-output JSON object (contracts/schemas/judge-output.schema.json). The exit
code follows the outcome: 0 accepted, 1 rejected, 2 error, 3 inconclusive; a caller error
(unknown problem, missing solution file) also exits 2, with a message on stderr.

Everything in the solution file is hostile input. The checks run in the contract order:
size limit before parsing, oppcore.load_untrusted_json, solution.schema.json, the `problem`
field, the family schema.json, then the family verifier in a subprocess.

The verifier file alone is copied into a fresh empty temporary directory (after checking that
its bytes are the ones the spec manifest hashed), so no other file of the family folder can be
imported (RULES 2.3). Its script environment is resolved first with

    uv sync --script <tmp>/verifier.py --python <verifier.python>

under its own generous timeout (PREPARE_TIMEOUT_S); a failure there is `error` with code
`environment`, so a slow or unreachable package index never becomes `inconclusive`. Only then
does the time_limit_s (or budget_s) clock start, for

    uv run --offline --no-project --python <verifier.python> --script <tmp>/verifier.py

with the request on stdin, that directory as cwd, an environment stripped to PATH, HOME, the
XDG cache/data variables and the uv location settings in UV_KEEP (plus UV_NO_CONFIG=1, so no
uv.toml and no UV_EXCLUDE_NEWER or index override can change what resolves), RLIMIT_AS of
2 GiB and its own process group. Afterwards the
process group is killed and the script environment uv created for that path is removed. The
runner has no GitHub-specific logic and makes no network call itself.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import resource
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import time
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import oppcore as o

CONTRACT = o.CONTRACT_JUDGE_OUTPUT
KINDS = ("pr-check", "record", "reverify", "audit", "reference")
MEMORY_LIMIT_BYTES = 2 * 1024 ** 3
PREPARE_TIMEOUT_S = 900
MAX_VERIFIER_STDOUT = 1024 * 1024
MAX_REASON = 200
MAX_PATH = 300
VERIFIER_KEYS = frozenset({"outcome", "code", "reason", "score", "summary"})
# RULES 1.5: the codes a verifier may return, per outcome (anything else becomes error/verifier)
VERIFIER_CODES = {
    "accepted": (),
    "rejected": ("schema", "size", "encoding", "number-format", "non-finite", "wrong-count", "zero-vector",
                 "duplicate-direction", "problem-mismatch", "constraint"),
    "inconclusive": ("precision", "budget"),
    "error": ("params", "request"),
}
ENV_KEEP = ("PATH", "HOME", "XDG_CACHE_HOME", "XDG_DATA_HOME")
# uv settings that only say where files live or how to fetch them. Anything that can change what
# resolves (UV_EXCLUDE_NEWER, UV_INDEX_URL, UV_PRERELEASE, ...) is dropped, and UV_NO_CONFIG=1
# stops uv.toml files from doing the same: the verifier's own PEP 723 block decides.
UV_KEEP = ("UV_CACHE_DIR", "UV_PYTHON_INSTALL_DIR", "UV_PYTHON_CACHE_DIR", "UV_OFFLINE", "UV_NO_PROGRESS",
           "UV_LINK_MODE", "UV_HTTP_TIMEOUT", "UV_HTTP_RETRIES", "UV_CONCURRENT_DOWNLOADS",
           "UV_CONCURRENT_INSTALLS", "UV_NATIVE_TLS")
ZERO_SHA = "0" * 40


class _Finished(Exception):
    """Internal: the run ends early with this outcome."""

    def __init__(self, outcome: str, code: str | None, reason: str):
        super().__init__(reason)
        self.outcome, self.code, self.reason = outcome, code, reason


def _clip(text: str | None, limit: int = MAX_REASON) -> str | None:
    if text is None:
        return None
    text = " ".join(str(text).split())
    return text if len(text) <= limit else text[: limit - 1] + "…"


GIT_SHA = re.compile(r"[0-9a-f]{40}")


def _git_head(repo: Path) -> str | None:
    try:
        out = subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"], capture_output=True,
                             text=True, timeout=30, check=False)
    except (OSError, subprocess.SubprocessError):
        return None
    sha = out.stdout.strip()
    return sha if out.returncode == 0 and GIT_SHA.fullmatch(sha) else None


def _display_path(repo: Path, path: Path) -> str:
    try:
        text = path.resolve().relative_to(repo.resolve()).as_posix()
    except ValueError:
        text = str(path)
    return text if len(text) <= MAX_PATH else path.name[-MAX_PATH:]


def _read_solution(path: Path, max_bytes: int) -> tuple[bytes | None, str, int]:
    """Read at most max_bytes + 1 bytes for parsing; hash the whole file in bounded memory.
    Returns (data or None when oversized, sha256 id, size)."""
    try:
        st = os.stat(path)
    except OSError as exc:
        raise o.ContractError(f"cannot read the solution file: {exc.strerror}") from None
    if not stat.S_ISREG(st.st_mode):
        raise o.ContractError("the solution path is not a regular file")
    h = hashlib.sha256()
    size = 0
    head = bytearray()
    with open(path, "rb") as fh:
        while chunk := fh.read(1 << 20):
            h.update(chunk)
            size += len(chunk)
            if len(head) <= max_bytes:
                head += chunk[: max_bytes + 1 - len(head)]
    data = bytes(head) if size <= max_bytes else None
    return data, "sha256:" + h.hexdigest(), size


def _schema_errors(instance, schema_doc: dict) -> list[str]:
    """Error locations without echoing the hostile values."""
    from jsonschema import Draft202012Validator, FormatChecker

    v = Draft202012Validator(schema_doc, format_checker=FormatChecker())
    errs = sorted(v.iter_errors(instance), key=lambda e: [str(p) for p in e.absolute_path])
    return [f"{'/'.join(str(p) for p in e.absolute_path) or '<root>'} fails '{e.validator}'" for e in errs]


def _bare_number(obj, where: str = "payload") -> str | None:
    if isinstance(obj, bool) or obj is None or isinstance(obj, str):
        return None
    if isinstance(obj, (int, float, Decimal)):
        return where
    if isinstance(obj, dict):
        for k, v in obj.items():
            hit = _bare_number(v, f"{where}/{k}")
            if hit:
                return hit
    if isinstance(obj, list):
        for i, v in enumerate(obj):
            hit = _bare_number(v, f"{where}/{i}")
            if hit:
                return hit
    return None


def _check_input(data: bytes | None, size: int, max_bytes: int, problem_id: str, family_schema: dict) -> dict:
    """The pre-verifier checks; returns the payload or raises _Finished."""
    if data is None:
        raise _Finished("rejected", "size", f"the file is {size} bytes; the limit for this problem is {max_bytes}")
    if data.startswith(b"\xef\xbb\xbf"):
        raise _Finished("rejected", "encoding", "the file starts with a byte order mark; save it as UTF-8 without one")
    try:
        data.decode("utf-8", errors="strict")
    except UnicodeDecodeError:
        raise _Finished("rejected", "encoding", "the file is not valid UTF-8") from None
    try:
        doc = o.load_untrusted_json(data, max_bytes)
    except o.ContractError as exc:
        msg = str(exc)
        if "non-finite" in msg:
            code = "non-finite"
        elif "control, bidirectional-override or surrogate" in msg:
            code = "encoding"
        elif "number literal" in msg:
            code = "number-format"
        else:
            code = "schema"
        raise _Finished("rejected", code, f"the file is not acceptable JSON: {msg}") from None
    errs = _schema_errors(doc, o.schema("solution"))
    if errs:
        raise _Finished("rejected", "schema", f"the file does not match the solution schema: {errs[0]}")
    if doc["problem"] != problem_id:
        raise _Finished("rejected", "problem-mismatch",
                        f"the file names problem {doc['problem']} but is judged as {problem_id}")
    payload = doc["payload"]
    errs = _schema_errors(payload, family_schema)
    if errs:
        raise _Finished("rejected", "schema", f"the payload does not match the problem's schema.json: {errs[0]}")
    hit = _bare_number(payload)
    if hit:
        raise _Finished("rejected", "schema", f"{hit} is a bare JSON number; numbers in a payload must be decimal strings")
    return payload


def _child_env() -> dict:
    env = {k: os.environ[k] for k in ENV_KEEP + UV_KEEP if k in os.environ}
    env["UV_NO_CONFIG"] = "1"
    return env


def _limits() -> None:  # runs in the child between fork and exec
    resource.setrlimit(resource.RLIMIT_AS, (MEMORY_LIMIT_BYTES, MEMORY_LIMIT_BYTES))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))


def _kill_group(proc: subprocess.Popen) -> None:
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass


def verifier_command(uv: str, python: str, verifier: Path) -> list[str]:
    return [uv, "run", "--offline", "--no-project", "--python", python, "--script", str(verifier)]


def _prepare(uv: str, python: str, script: Path, env: dict, cwd: Path) -> None:
    """Resolve and install the script environment before the clock starts."""
    try:
        r = subprocess.run([uv, "sync", "--script", str(script), "--python", python], cwd=cwd, env=env,
                           stdin=subprocess.DEVNULL, capture_output=True, timeout=PREPARE_TIMEOUT_S,
                           check=False)
    except subprocess.TimeoutExpired:
        raise _Finished("error", "environment", "preparing the verifier environment timed out") from None
    except OSError as exc:
        raise _Finished("error", "environment", f"cannot start uv: {exc.strerror}") from None
    if r.returncode != 0:
        raise _Finished("error", "environment",
                        f"uv could not prepare the verifier environment (exit status {r.returncode})")


def _script_environment(uv: str, script: Path, env: dict, cwd: Path) -> Path | None:
    """The directory of the script environment uv keeps for this script path, or None."""
    try:
        r = subprocess.run([uv, "python", "find", "--script", str(script)], cwd=cwd,
                           env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=120,
                           check=False)
    except (OSError, subprocess.SubprocessError):
        return None
    lines = r.stdout.strip().splitlines()
    if r.returncode != 0 or len(lines) != 1:
        return None
    env_dir = Path(lines[0]).parent.parent
    # remove only what uv made for this copy: <uv cache>/environments-v2/verifier-<hash>
    if env_dir.parent.name == "environments-v2" and env_dir.name.startswith("verifier-") and env_dir.is_dir():
        return env_dir
    return None


def _no_constant(name: str):
    raise ValueError(f"non-finite value {name}")


def _exception_name(stderr: bytes) -> str | None:
    for line in reversed(stderr.decode("utf-8", errors="replace").splitlines()):
        m = re.match(r"([A-Za-z_][A-Za-z0-9_.]{0,60}(?:Error|Exception|Exit|Interrupt))\b", line)
        if m:
            return m.group(1)
    return None


# FLINT does not raise MemoryError: when an allocation fails under RLIMIT_AS it prints this
# (to stdout) and aborts the process. Running out of memory is `inconclusive` (RULES.md 1.1).
FLINT_OUT_OF_MEMORY = re.compile(rb"Flint exception \(General error\):\s+Unable to allocate memory")


def crash_outcome(returncode: int, stdout: bytes, stderr: bytes) -> _Finished:
    """Classify a verifier process that did not exit 0. Its output is never echoed."""
    name = _exception_name(stderr)
    if name == "MemoryError" or FLINT_OUT_OF_MEMORY.search(stdout) or FLINT_OUT_OF_MEMORY.search(stderr):
        return _Finished("inconclusive", "budget",
                         f"the verifier ran out of memory (limit {MEMORY_LIMIT_BYTES // 1024 ** 2} MiB) "
                         "before a decision")
    detail = f" ({name})" if name else ""
    if returncode < 0:
        return _Finished("error", "verifier", f"the verifier was killed by signal {-returncode}{detail}")
    return _Finished("error", "verifier", f"the verifier exited with status {returncode}{detail}")


def _run_verifier(uv: str, python: str, script: Path, request: bytes, timeout_s: float,
                  env: dict, cwd: Path) -> dict:
    try:
        proc = subprocess.Popen(verifier_command(uv, python, script), stdin=subprocess.PIPE,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=cwd, env=env,
                                preexec_fn=_limits, start_new_session=True)  # noqa: PLW1509 (single-threaded)
    except OSError as exc:
        raise _Finished("error", "environment", f"cannot start the verifier: {exc.strerror}") from None
    try:
        out, err = proc.communicate(request, timeout=timeout_s)
    except subprocess.TimeoutExpired:
        _kill_group(proc)
        try:
            proc.communicate(timeout=30)
        except subprocess.TimeoutExpired:
            pass
        raise _Finished("inconclusive", "budget",
                        f"the verifier did not finish within the {timeout_s:g} s budget") from None
    finally:
        _kill_group(proc)   # nothing the verifier started may outlive it
    if proc.returncode != 0:
        raise crash_outcome(proc.returncode, out, err)
    if len(out) > MAX_VERIFIER_STDOUT:
        raise _Finished("error", "verifier", "the verifier wrote too much output")
    try:
        result = json.loads(out.decode("utf-8"), parse_constant=_no_constant)
    except (UnicodeDecodeError, ValueError, RecursionError):
        raise _Finished("error", "verifier", "the verifier did not write exactly one JSON object") from None
    return result


def _check_verifier_result(result) -> dict:
    if not isinstance(result, dict) or not set(result) <= VERIFIER_KEYS or "outcome" not in result:
        raise _Finished("error", "verifier", "the verifier output has the wrong fields")
    outcome = result["outcome"]
    code, reason, score, summary = (result.get(k) for k in ("code", "reason", "score", "summary"))
    if outcome not in o.OUTCOMES:
        raise _Finished("error", "verifier", "the verifier returned an unknown outcome")
    if code is not None and (not isinstance(code, str) or not re.fullmatch(r"[a-z][a-z0-9-]{0,39}", code)):
        raise _Finished("error", "verifier", "the verifier returned a malformed code")
    if reason is not None and not isinstance(reason, str):
        raise _Finished("error", "verifier", "the verifier returned a malformed reason")
    if code is not None and code not in VERIFIER_CODES.get(outcome, ()):
        raise _Finished("error", "verifier", f"the verifier returned code {code!r}, which RULES 1.5 does not list for {outcome}")
    if outcome == "accepted":
        try:
            if not isinstance(score, dict) or set(score) != {"lo", "hi"}:
                raise o.ContractError("score must be {lo, hi}")
            o.Enclosure.of(score)
        except (o.ContractError, TypeError):
            raise _Finished("error", "verifier", "the verifier accepted without a valid score enclosure") from None
    elif score is not None:
        raise _Finished("error", "verifier", f"the verifier returned a score with outcome {outcome}")
    if outcome == "rejected" and (not code or not reason):
        raise _Finished("error", "verifier", "the verifier rejected without a code and a reason")
    if summary is not None:
        try:
            if not isinstance(summary, dict) or len(summary) > 20:
                raise o.ContractError("summary must be an object with at most 20 fields")
            o.canonical_json(summary)
        except o.ContractError:
            raise _Finished("error", "verifier", "the verifier returned a malformed summary") from None
    return {"outcome": outcome, "code": code, "reason": _clip(reason), "score": score, "summary": summary}


STAGE_PREFIX = "opp-judge-"


def _judge_verifier(uv: str, python: str, verifier_bytes: bytes, request: bytes, budget: int,
                    env: dict) -> dict:
    """Copy the verifier alone into a fresh empty directory, resolve its environment (untimed),
    run it under the wall-clock budget, then remove the environment uv made for that copy."""
    with tempfile.TemporaryDirectory(prefix=STAGE_PREFIX) as work:
        cwd = Path(work)
        script = cwd / "verifier.py"
        script.write_bytes(verifier_bytes)
        script.chmod(0o444)
        try:
            _prepare(uv, python, script, env, cwd)
            return _run_verifier(uv, python, script, request, budget, env, cwd)
        finally:
            # also after a failed sync, which can leave a half-made environment behind
            env_dir = _script_environment(uv, script, env, cwd)
            if env_dir is not None:
                shutil.rmtree(env_dir, ignore_errors=True)


def run_numeric(repo: Path, problem_id: str, solution_path: Path, kind: str, budget_s: int | None = None, *,
                head_sha: str | None = None, source: str | None = None) -> dict:
    """Judge one numeric solution file. Returns a judge-output dict that validates against
    contracts/schemas/judge-output.schema.json. Never raises on anything inside the solution
    file. Raises oppcore.ContractError (or ValueError) only for caller errors: an unknown or
    malformed problem id, a broken problem definition, a missing solution file, a bad kind,
    budget or head_sha.

    head_sha names the commit whose tree is judged. For kind "pr-check" the output carries it,
    or `git -C repo rev-parse HEAD` when it is None (a caller error if repo has no HEAD). For
    the other kinds the output carries head_sha when given and null otherwise.

    For kind "reference" (RULES 3.2) `source` is required: it is the https URL of the reference
    configuration, the output's `path` is that URL and `head_sha` is null. `source` is a caller
    error for any other kind."""
    started = time.monotonic()
    repo, solution_path = Path(repo), Path(solution_path)
    if kind not in KINDS:
        raise ValueError(f"kind must be one of {', '.join(KINDS)}")
    if budget_s is not None and (type(budget_s) is not int or budget_s < 1):
        raise ValueError("budget_s must be a positive integer number of seconds")
    if head_sha is not None and not (isinstance(head_sha, str) and GIT_SHA.fullmatch(head_sha)):
        raise ValueError("head_sha must be 40 lowercase hexadecimal characters")
    inst = o.get_instance(repo, problem_id)
    prob = inst.problem
    if prob["track"] != "numeric":
        raise o.ContractError(f"{problem_id} is not a numeric problem")
    manifest, env_pre = o.spec_manifest(repo, problem_id)
    vcfg = prob["verifier"]
    family_dir = o.problem_dir(repo, inst.family)
    verifier_rel = f"problems/{inst.family}/{vcfg['entry']}"
    verifier_bytes = (family_dir / vcfg["entry"]).read_bytes()
    family_schema = json.loads((family_dir / "schema.json").read_text(encoding="utf-8"))
    budget = budget_s if budget_s is not None else vcfg["time_limit_s"]
    data, submission, size = _read_solution(solution_path, vcfg["max_solution_bytes"])
    git_head = _git_head(repo)
    if kind == "reference":
        if not isinstance(source, str) or not re.fullmatch(r"https://[^\s]{1,500}", source) or head_sha is not None:
            raise ValueError("kind reference needs source=<https URL of the configuration> and no head_sha")
    elif source is not None:
        raise ValueError("source is only for kind reference")
    if kind == "pr-check" and head_sha is None:
        if git_head is None:
            raise ValueError("a pr-check needs head_sha: pass it, or judge inside a git checkout")
        head_sha = git_head
    out = {
        "contract": CONTRACT,
        "problem": problem_id,
        "path": source if kind == "reference" else _display_path(repo, solution_path),
        "submission_sha256": submission,
        "spec_id": o.sha256_id(o.canonical_json(manifest)),
        "env_id": o.env_id(env_pre),
        "main_sha": git_head or ZERO_SHA,
        "head_sha": head_sha,
        "kind": kind,
        "budget_s": budget,
        "runner": o.RUNNER_NUMERIC,
    }
    try:
        payload = _check_input(data, size, vcfg["max_solution_bytes"], problem_id, family_schema)
        uv = shutil.which("uv", path=os.environ.get("PATH"))
        if not uv:
            raise _Finished("error", "environment", "uv was not found on PATH")
        if o.sha256_id(verifier_bytes) != manifest["inputs"][verifier_rel]:
            raise _Finished("error", "environment", "the verifier file changed while the judge was reading it")
        request = json.dumps({"params": inst.params, "payload": payload}, ensure_ascii=True,
                             allow_nan=False).encode("ascii")
        verdict = _check_verifier_result(
            _judge_verifier(uv, vcfg["python"], verifier_bytes, request, budget, _child_env()))
    except _Finished as fin:
        verdict = {"outcome": fin.outcome, "code": fin.code, "reason": _clip(fin.reason), "score": None,
                   "summary": None}
    out.update(verdict)
    out["seconds"] = round(time.monotonic() - started, 3)
    errs = o.validate(out, "judge-output")
    if errs:
        out.update({"outcome": "error", "code": "judge-output", "score": None, "summary": None,
                    "reason": _clip(f"the judge output failed its schema: {errs[0]}")})
        errs = o.validate(out, "judge-output")
        if errs:  # only identity fields remain; this is a bug in the runner, not in the input
            raise o.ContractError("judge output does not validate: " + "; ".join(errs[:3]))
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Run the numeric judge on one solution file.")
    ap.add_argument("problem_id", help="<family>/<instance>, for example thomson/n-0282")
    ap.add_argument("solution", type=Path)
    ap.add_argument("--kind", default="pr-check", choices=KINDS)
    ap.add_argument("--out", type=Path, help="also write the judge output to this file")
    ap.add_argument("--budget", type=int, default=None, help="wall-clock budget in seconds (default: time_limit_s)")
    ap.add_argument("--head-sha", default=None,
                    help="the commit whose tree is judged (pr-check default: git HEAD of --repo)")
    ap.add_argument("--repo", type=Path, default=Path(__file__).resolve().parent.parent)
    a = ap.parse_args(argv)
    try:
        result = run_numeric(a.repo, a.problem_id, a.solution, a.kind, a.budget, head_sha=a.head_sha)
    except (o.ContractError, ValueError) as exc:
        print(f"judge_numeric: {exc}", file=sys.stderr)
        return 2
    text = json.dumps(result, sort_keys=True, indent=2, ensure_ascii=False) + "\n"
    if a.out:
        a.out.write_text(text, encoding="utf-8")
    sys.stdout.write(text)
    return o.EXIT_CODES[result["outcome"]]


if __name__ == "__main__":
    sys.exit(main())
