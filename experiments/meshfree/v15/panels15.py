import os as _os
MFROOT = _os.environ.get("MESHFREE_ROOT") or _os.path.abspath(__file__)
while MFROOT != "/" and not _os.path.isfile(_os.path.join(MFROOT, "NOTES.md")): MFROOT = _os.path.dirname(MFROOT)   # experiments/meshfree (override: MESHFREE_ROOT)
import sys, json, numpy as np
sys.path.insert(0,f"{MFROOT}/v15")
import h15; from h15 import *
from skimage.transform import resize
SEL=json.load(open(f"{E}/v14/hybrid_sel.json")); B=json.load(open(f"{E}/v14/baseline14.json")); TRJ=json.load(open(f"{E}/v15/trace15.json"))
out={}
print("subject view | thin px share orig/panel (thin area / silhouette area) | panel covers orig thin | orig covers panel thin | sil IoU | thin width px/block panel(max inscribed thin) ")
for s in B:
    S0=lib.SUBJECTS[s]; W,H,D=TRJ[f"P14_{s}"]["dims"]
    for v in ("right","back"):
        if v not in SEL[s]["views"] or v not in S0["views"]: continue
        Po=lib.load_view(S0["views"][v]); Pn=lib.load_view(SEL[s]["views"][v]); mo,mn=Po["mask"],Pn["mask"]
        shape=(H, D if v=="right" else W)
        # compare at block-shape*6, each normalised to its own bbox (same as the pipeline)
        a6,ta=thin_set(mo,shape); b6,tb=thin_set(mn,shape)
        cov_o=float((ta&b6).sum()/max(ta.sum(),1)); cov_p=float((tb&a6).sum()/max(tb.sum(),1)); j=float((a6&b6).sum()/(a6|b6).sum())
        # mirror ambiguity for right/left & back: try flipping
        j2=float((a6&b6[:,::-1]).sum()/(a6|b6[:,::-1]).sum())
        if j2>j: b6=b6[:,::-1]; tb=tb[:,::-1]; cov_o=float((ta&b6).sum()/max(ta.sum(),1)); cov_p=float((tb&a6).sum()/max(tb.sum(),1)); j=j2
        # thin share
        so=ta.sum()/a6.sum(); sn=tb.sum()/b6.sum()
        # panel pixel scale: px per block
        ppb=mn.shape[0]/H
        out[f"{s}_{v}"]=dict(thin_share_orig=round(float(so),3),thin_share_panel=round(float(sn),3),panel_cov_orig_thin=round(cov_o,3),orig_cov_panel_thin=round(cov_p,3),iou=round(j,3),px_per_block=round(float(ppb),1),orig_px_per_block=round(Po["mask"].shape[0]/H,1))
        print(f"{s:16s} {v:5s} thin share {so:.3f}/{sn:.3f} | panel covers orig-thin {cov_o:.2f} | orig covers panel-thin {cov_p:.2f} | IoU {j:.2f} | px/block panel {ppb:.1f} orig {Po['mask'].shape[0]/H:.1f}")
json.dump(out,open(f"{E}/v15/panels15.json","w"),indent=1)
