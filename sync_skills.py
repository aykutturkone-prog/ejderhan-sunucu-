"""Yetenek verisini sim.py'den skills.js'e aktarır (tek kaynak: sim.py SKILLS)."""
import json, re, os
import sim

ROOT = os.path.dirname(os.path.abspath(__file__))
import sys
# oyun klasörü: komut satırından verilebilir; yoksa ../game veya ../oyun denenir
CANDS = ([sys.argv[1]] if len(sys.argv) > 1 else []) + [os.path.join(ROOT, "..", "game"), os.path.join(ROOT, "..", "oyun")]
JS = next(os.path.join(c, "skills.js") for c in CANDS if os.path.exists(os.path.join(c, "skills.js")))

def dump(o):
    return json.dumps(o, ensure_ascii=False, separators=(",", ":"), sort_keys=False)

src = open(JS, encoding="utf-8").read()
lines = src.split("\n")
defs = dump(sim.SKILLS)
pref = dump(sim.SK_PREF)
best = dump(getattr(sim, "SK_BEST", {}))
out = []
for ln in lines:
    if ln.startswith("const SKILLDEFS = "):
        out.append("const SKILLDEFS = " + defs + ";")
    elif ln.startswith("const SK_PREF = "):
        out.append("const SK_PREF = " + pref + ";")
    elif ln.startswith("const SK_BEST = "):
        out.append("const SK_BEST = " + best + ";")
    else:
        out.append(ln)
open(JS, "w", encoding="utf-8").write("\n".join(out))
print("ok", len(sim.SKILLS), "yetenek")
