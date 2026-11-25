from pathlib import Path
import json
import numpy as np

def analyze(folder):
    rows=[]
    previous=None
    for snapshot in sorted(Path(folder).glob('snapshot_*')):
        meta=json.loads((snapshot/'metadata.json').read_text())
        d=snapshot/'mapper_0'
        arrays={f.stem:np.load(f,allow_pickle=False) for f in d.glob('*.npy')}
        x=arrays['mesh_position']; y=arrays['yarn']; v=arrays['particle_velocity']
        indices=arrays['yarn_indices']; valid=np.unique(indices[indices < len(y)])
        active=y[valid,:3]
        row={'frame':meta['frame'], 'finite':all(np.isfinite(a).all() for a in arrays.values()),
             'max_speed':float(np.linalg.norm(v,axis=1).max()),
             'cloth_y_min':float(x[:,1].min()),'cloth_y_max':float(x[:,1].max()),
             'yarn_y_min':float(active[:,1].min()),'yarn_y_max':float(active[:,1].max())}
        if previous is not None:
            row['max_cloth_displacement']=float(np.linalg.norm(x-previous,axis=1).max())
        previous=x.copy();rows.append(row)
    return rows

if __name__=='__main__':
    import sys
    result=analyze(sys.argv[1])
    Path(sys.argv[1],'analysis.json').write_text(json.dumps(result,indent=2))
    print(json.dumps(result,indent=2))
