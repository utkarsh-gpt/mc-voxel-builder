import sys, os, json
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(os.path.dirname(HERE), "v19"))
import new19
_mp = f"{new19.HERE}/run19.json"; keep = open(_mp).read()
try:
    new19.build(sys.argv[1:]); R = json.load(open(_mp))
finally:
    open(_mp, "w").write(keep)
for s in sys.argv[1:]:
    c = R[f"M18_{s}"]["colour"]; print("COLOUR", s, json.dumps({k: v for k, v in c.items() if k != "materials"}))
    for m in c.get("materials", []): print("   ", m)
