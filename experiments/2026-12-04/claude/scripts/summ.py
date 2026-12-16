import os
HERE=os.path.dirname(os.path.abspath(__file__))
REPO=os.environ.get('LAB_REPO',os.path.abspath(os.path.join(HERE,'..','..','..','..')))
RUNS=os.environ.get('LAB_RUNS',os.path.join(HERE,'..','results'))+os.sep
import csv,sys,numpy as np
def summ(run,frames=None):
    R=list(csv.DictReader(open(RUNS+f'{run}/frames.csv')))[1:]
    g=lambda k:np.array([float(r[k]) for r in R])
    cr=g('crossed_faces'); z=g('zeros'); fz=g('frozen_vertices')
    return dict(run=run,n=len(R),step_ms=round(float(np.mean(g('step_ms')[1:])),2),hook_ms=round(float(np.mean(g('hook_ms')[1:])),2),calls=int(g('calls')[-1]),sat_per_frame=int(np.mean(g('box_pairs')[1:])),
      crossed_max=int(cr.max()),crossed_end=int(cr[-1]),inside_max=int(g('inside').max()),inside_end=int(g('inside')[-1]),min_sdf_end=round(g('min_sdf_mm')[-1],3),zeros_per_frame=round(float(z.mean()),1),frozen_end=int(fz[-1]),frozen_max=int(fz.max()),speed_end=round(g('max_speed')[-1],1))
if __name__=='__main__':
    for r in sys.argv[1:]:
        s=summ(r); print(' '.join(f'{k}={v}' for k,v in s.items()))
