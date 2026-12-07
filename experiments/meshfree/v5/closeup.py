import os as _os
MFROOT = _os.environ.get("MESHFREE_ROOT") or _os.path.abspath(__file__)
while MFROOT != "/" and not _os.path.isfile(_os.path.join(MFROOT, "NOTES.md")): MFROOT = _os.path.dirname(MFROOT)   # experiments/meshfree (override: MESHFREE_ROOT)
import sys;sys.path.insert(0,f'{MFROOT}/scripts')
from compare import load,render,fit
from PIL import Image, ImageDraw, ImageFont
# closeup.py out.png "label|path" ...
font=ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",20)
ims=[]
for a in sys.argv[2:]:
    lab,p=a.split('|'); B,Bc,_,_=load(p); im=fit(render(B,Bc,s=12),480); ims.append((lab,im))
W=sum(i.width for _,i in ims)+20*len(ims); H=max(i.height for _,i in ims)+44
o=Image.new('RGB',(W,H),'white'); d=ImageDraw.Draw(o); x=10
for lab,i in ims: d.text((x,8),lab,fill=(20,20,90),font=font); o.paste(i,(x,40)); x+=i.width+20
o.save(sys.argv[1])
