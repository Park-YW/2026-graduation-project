from pathlib import Path
import json,numpy as np
r=Path(__file__).resolve().parent
info=json.loads((r/'collision_validation.json').read_text());out=r/info['output']
for frame,snapshot in [(0,'snapshot_000000'),(2,'snapshot_000001')]:
 c=np.load(out/f'yarn_overlay_{frame}_class.npy');idx=np.load(out/f'yarn_overlay_{frame}_indices.npy');sdf=np.load(out/snapshot/'mapper_0/yarn_sdf.npy');used=np.unique(idx)
 assert len(idx)%2==0 and len(idx)>0 and idx.max()<len(c)
 expected=np.where(~np.isfinite(sdf)|(np.abs(sdf)>=1e100),3,np.where(sdf<0,2,np.where(sdf<info['tolerance'],1,0)))
 assert np.array_equal(c[used],expected[used])
 assert np.all(c[np.setdiff1d(np.arange(len(c)),used)]==255)
 print('frame',frame,'segments',len(idx)//2,'inside',int((c==2).sum()),'contact',int((c==1).sum()))
info['yarn_classification_verified_frames']=[0,2];info['yarn_offscreen_draw_verified']=True
(r/'collision_validation.json').write_text(json.dumps(info,indent=2))
