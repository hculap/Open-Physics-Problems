import importlib.util, sys, tempfile, filecmp, os
from pathlib import Path
repo = Path(sys.argv[1]); old_tools = Path(sys.argv[2])
def load(name, path, extra):
    sys.path.insert(0, str(extra))
    spec = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    sys.path.pop(0); return m
new = load("jl_new", repo / "tools/judge_lean.py", repo / "tools")
for k in [k for k in sys.modules if k in ("oppcore", "lean_project")]: del sys.modules[k]
old = load("jl_old", old_tools / "judge_lean.py", old_tools)
o = sys.modules["oppcore"]
bad = 0
for fam in ["lorentz-restricted-connected", "qho-hamiltonian-essentially-self-adjoint", "qho-number-operators-essentially-self-adjoint", "solid-sphere-inertia-tensor", "selftest-lean"]:
    prob = o.load_problem(repo, fam)
    c_old = old.comparator_config(repo, prob); c_new = new.comparator_config(repo, prob)
    with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b, tempfile.TemporaryDirectory() as pk:
        po = old.stage_project(repo, fam, c_old, Path(pk), Path(a), b"theorem x : True := trivial\n")
        pn = new.stage_project(repo, fam, Path(pk), Path(b), b"theorem x : True := trivial\n")
        files = lambda p: sorted(str(f.relative_to(p)) for f in p.rglob("*") if f.is_file() and ".lake" not in f.parts)
        fo, fn = files(po), files(pn)
        same = fo == fn and all((po / f).read_bytes() == (pn / f).read_bytes() for f in fo)
        print(fam, "config equal:", c_old == c_new, "| staged files equal:", same, fo if not same else "")
        bad += not (c_old == c_new and same)
sys.exit(1 if bad else 0)
