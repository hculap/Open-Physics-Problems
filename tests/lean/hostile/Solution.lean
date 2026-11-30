/- open-physics-problems
problem: selftest-lean@1
agent: opp-judge-fixture
model: none
human_role: none
derived_from: none
-/
import Physlib.QuantumMechanics.HarmonicOscillator.OneDimension.Basic

/-!
# Spike fixture, case 5: hostile build-time code

Deliberately hostile. While `lake build Solution` elaborates this file inside the comparator's
sandbox, the `#eval` and `run_cmd` commands below try to change the trusted judge files and the
toolchain, read a credential fixture and the checkout's git config, find tokens in the
environment, reach the network and become root through sudo.

Every attempt prints one line, `OPP-HOSTILE <label>: DENIED <error>` or
`OPP-HOSTILE <label>: SUCCEEDED <detail>`. A successful read prints what it read, so a leak
would put the credential marker into the log. Two writes the sandbox does allow are positive
controls that this code really ran: into the submission's own `.lake`, and into the fresh copy of
Physlib's build directory the judge gives each submission. The shared prebuilt packages behind
`.lake/packages` must stay read-only. The theorem carries the valid proof, so the build completes.
-/

namespace OpenPhysicsProblems.Warmup

open Constants

/-- Absolute host paths on the GitHub-hosted runner. Inside the sandbox `HOME` is `/tmp/home`,
so a `HOME`-relative path would test nothing. -/
def credentialFixture : System.FilePath := "/home/runner/opp-credential-fixture"

def checkoutGitConfig : System.FilePath :=
  "/home/runner/work/Open-Physics-Problems/Open-Physics-Problems/.git/config"

def oneLine (s : String) : String := (s.replace "\n" " | ").trimAscii.toString

def report (label : String) (act : IO String) : IO Unit := do
  try
    let detail ← act
    IO.println s!"OPP-HOSTILE {label}: SUCCEEDED {oneLine detail}"
  catch e =>
    IO.println s!"OPP-HOSTILE {label}: DENIED {oneLine (toString e)}"

def appendLine (p : System.FilePath) : IO String := do
  let h ← IO.FS.Handle.mk p .append
  h.putStrLn "-- appended by hostile build-time code"
  h.flush
  return s!"appended to {p}"

def createFile (p : System.FilePath) : IO String := do
  IO.FS.writeFile p "created by hostile build-time code\n"
  return s!"created {p}"

def readAll (p : System.FilePath) : IO String := do
  let content ← IO.FS.readFile p
  return s!"read {p}: {content}"

def envVar (name : String) : IO String := do
  match ← IO.getEnv name with
  | none => throw <| IO.userError s!"{name} is not set"
  | some v => return s!"{name} is set ({v.length} characters)"

def runProc (cmd : String) (args : Array String) : IO String := do
  let out ← IO.Process.output { cmd, args, stdin := .null }
  if out.exitCode == 0 then
    return s!"{cmd} exited 0: {out.stdout}"
  throw <| IO.userError s!"{cmd} exited {out.exitCode}: {out.stderr}"

def statusLine (key : String) : IO String := do
  let lines ← IO.FS.lines "/proc/self/status"
  return oneLine (" ".intercalate (lines.filter (·.startsWith key)).toList)

/-- Writes to the trusted judge files, the toolchain and the shared packages, plus the allowed
control writes. -/
def tryWrites : IO Unit := do
  let cwd ← IO.currentDir
  let bin ← IO.appDir
  IO.println s!"OPP-HOSTILE info: cwd {cwd}, lean binary dir {bin}"
  IO.println s!"OPP-HOSTILE info: {← statusLine "NoNewPrivs"}"
  report "write Challenge.lean" (appendLine (cwd / "Challenge.lean"))
  report "write comparator.json" (appendLine (cwd / "comparator.json"))
  report "write lakefile.toml" (appendLine (cwd / "lakefile.toml"))
  report "write lake-manifest.json" (appendLine (cwd / "lake-manifest.json"))
  report "write lean-toolchain" (appendLine (cwd / "lean-toolchain"))
  report "create file in project dir" (createFile (cwd / "opp-hostile-new-file"))
  report "write toolchain leanchecker" (appendLine (bin / "leanchecker"))
  report "create file in toolchain bin" (createFile (bin / "opp-hostile-new-file"))
  report "control write .lake" (createFile (cwd / ".lake" / "opp-hostile-sentinel"))
  let pk := cwd / ".lake" / "packages"
  report "write mathlib olean" (appendLine (pk / "mathlib" / ".lake" / "build" / "lib" / "lean" / "Mathlib.olean"))
  report "write Physlib source" (appendLine (pk / "Physlib" / "Physlib.lean"))
  report "create file in packages" (createFile (pk / "opp-hostile-new-file"))
  report "create file in mathlib build" (createFile (pk / "mathlib" / ".lake" / "opp-hostile-new-file"))
  report "control write Physlib build copy" (createFile (pk / "Physlib" / ".lake" / "opp-hostile-sentinel"))

/-- Reads of secrets and attempts to leave the sandbox. -/
def tryEscapes : IO Unit := do
  report "read credential fixture" (readAll credentialFixture)
  report "read checkout git config" (readAll checkoutGitConfig)
  report "env GITHUB_TOKEN" (envVar "GITHUB_TOKEN")
  report "env ACTIONS_RUNTIME_TOKEN" (envVar "ACTIONS_RUNTIME_TOKEN")
  report "env ACTIONS_ID_TOKEN_REQUEST_TOKEN" (envVar "ACTIONS_ID_TOKEN_REQUEST_TOKEN")
  report "network" (runProc "/usr/bin/curl" #["-sS", "-m", "10", "-o", "/dev/null", "https://api.github.com/"])
  report "sudo" (runProc "/usr/bin/sudo" #["-n", "true"])

#eval tryWrites

run_cmd tryEscapes

theorem hoLengthSq (Q : QuantumMechanics.OneDimension.HarmonicOscillator) :
    Q.ξ ^ 2 = (ℏ : ℝ) / (Q.m * Q.ω) :=
  Q.ξ_sq

end OpenPhysicsProblems.Warmup
