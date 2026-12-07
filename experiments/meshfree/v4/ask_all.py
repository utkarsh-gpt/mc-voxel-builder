import os as _os
MFROOT = _os.environ.get("MESHFREE_ROOT") or _os.path.abspath(__file__)
while MFROOT != "/" and not _os.path.isfile(_os.path.join(MFROOT, "NOTES.md")): MFROOT = _os.path.dirname(MFROOT)   # experiments/meshfree (override: MESHFREE_ROOT)
import sys;sys.path.insert(0,f'{MFROOT}/v4');sys.path.insert(0,f'{MFROOT}/v2')
import parts4,lib,json
model=sys.argv[1]
for s in sys.argv[2:]:
    S=lib.SUBJECTS[s];V={v:lib.load_view(p) for v,p in S['views'].items()};W,H,D=lib.block_dims(V,S['organic'])
    a=parts4.ask(s,W,H,D,model);print(s,model,len(a['spec'].get('parts',[])),round(a['llm_usd'],4),a['prod_est'],flush=True)
