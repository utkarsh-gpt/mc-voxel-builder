import json, sys
D=json.load(open("diag10.json"))
ref={"castle":40/38,"tavern":38/40,"fox":31/28,"bus":40/13}
for s in ("castle","tavern","fox","bus"):
    print(s,"ref rho(D/W)=",round(ref[s],2))
    for opt in ("o1","o4","o4r"):
        t=D.get(f"{opt}_{s}")
        if not t: continue
        P=t["panels"]; a0=t["orig_front_aspect"]; wf=P["front"]["w"]; hf=P["front"]["h"]
        for v in ("right","left","top"):
            if v not in P: continue
            p=P[v]; rw=p["w"]/wf; 
            if v=="top": print(f"  {opt}.top  rho(h/w)={p['h']/p['w']:.2f} rotated={p['w']/p['h']:.2f}  [width-anch {p['h']/wf:.2f} / rot {p['w']/wf:.2f}]")
            else: print(f"  {opt}.{v}  rho_w={rw:.2f}  rho_h={p['aspect']/a0:.2f}  rh={p['rh']}")
