"""Yetenek verisini sim.py'den skills.js'e aktarır (tek kaynak: sim.py SKILLS)."""
import json, re, os
import sim

ROOT = os.path.dirname(os.path.abspath(__file__))
JS = os.path.join(ROOT, "..", "game", "skills.js")

def dump(o):
    return json.dumps(o, ensure_ascii=False, separators=(",", ":"), sort_keys=False)

src = open(JS, encoding="utf-8").read()
lines = src.split("\n")
defs = dump(sim.SKILLS)
pref = dump(sim.SK_PREF)
out = []
for ln in lines:
    if ln.startswith("const SKILLDEFS = "):
        out.append("const SKILLDEFS = " + defs + ";")
    elif ln.startswith("const SK_PREF = "):
        out.append("const SK_PREF = " + pref + ";")
    else:
        out.append(ln)
open(JS, "w", encoding="utf-8").write("\n".join(out))
print("ok", len(sim.SKILLS), "yetenek")
