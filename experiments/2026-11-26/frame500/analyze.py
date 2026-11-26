from pathlib import Path
import json,csv,hashlib,shutil
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

HERE=Path(__file__).resolve().parent
REPO=HERE.parents[2]
RESULTS=HERE/'results/at498'
STATIC=HERE/'package/data/static'
STATIC.mkdir(parents=True,exist_ok=True)
evidence=REPO/'MADYPG/collision_evidence_20261113'
for name in ['obstacle_vertices.npy','obstacle_faces.npy','mesh_uv_faces.npy']:
    shutil.copy2(evidence/name,STATIC/name)
shutil.copy2(evidence/'snapshot_000001/mesh_faces.npy',STATIC/'mesh_faces.npy')
for name in ['mesh_position.npy','particle_velocity.npy']:
    shutil.copy2(REPO/'MADYPG/debug_runs/force3_1000/0/snapshot_000005/mapper_0'/name,STATIC/('gui500_'+name))
shutil.copytree(RESULTS,HERE/'package/data/at498',dirs_exist_ok=True)
assets=HERE/'package/figures';assets.mkdir(exist_ok=True)
foot=np.load(STATIC/'obstacle_vertices.npy').reshape(-1,3)
of=np.load(STATIC/'obstacle_faces.npy').reshape(-1,3)
faces=np.load(STATIC/'mesh_faces.npy').reshape(-1,3)
def state(branch,frame=None,field='position'):
    loc=RESULTS/'checkpoint' if branch=='common' else RESULTS/branch/(f'frame_{frame}' if frame else 'input')
    return np.load(loc/(field+'.npy')).reshape(-1,3) if field in ['position','velocity'] else np.load(loc/(field+'.npy')).ravel()
fields=['position','velocity','old_position','last_position','acceleration','rest_position','mass','inv_mass','sdf','contacts.csv','state.json']
identical={}
for field in fields:
    fn=field if '.' in field else field+'.npy'
    paths=[RESULTS/x/fn for x in ['checkpoint','original/input','mode16/input','original_check/input']]
    hashes=[hashlib.sha256(p.read_bytes()).hexdigest() for p in paths]
    identical[field]=len(set(hashes))==1
assert all(identical.values())
restore_errors={}
for frame in [499,500,501]:
    for field in ['position','velocity','old_position','last_position','acceleration']:
        a=np.load(RESULTS/f'original/frame_{frame}/{field}.npy')
        b=np.load(RESULTS/f'original_check/frame_{frame}/{field}.npy')
        restore_errors[f'{frame}_{field}']=float(np.max(np.abs(a-b)))
assert max(restore_errors.values())==0
gui=np.load(STATIC/'gui500_mesh_position.npy')
gui_error=float(np.abs(state('original',500)-gui).max())
assert gui_error==0
old=state('common',field='sdf');new=state('original',499,field='sdf')
new_ids=np.flatnonzero((old>=0)&(new<0)).tolist()
watch=new_ids
assert watch==[42,50]
rows=[]
initial=state('common')
for branch in ['original','mode16']:
    for frame in [499,500,501]:
        x=state(branch,frame);v=state(branch,frame,'velocity');d=state(branch,frame,'sdf')
        for vid in watch:
            rows.append(dict(branch=branch,frame=frame,vertex=vid,sdf_mm=float(d[vid]*1000),
                x_mm=float(x[vid,0]*1000),y_mm=float(x[vid,1]*1000),z_mm=float(x[vid,2]*1000),
                vx_mps=float(v[vid,0]),vy_mps=float(v[vid,1]),vz_mps=float(v[vid,2]),
                displacement_mm=float(np.linalg.norm(x[vid]-initial[vid])*1000),
                speed_mps=float(np.linalg.norm(v[vid]))))
with (HERE/'package/point_comparison.csv').open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
metrics=list(csv.DictReader((RESULTS/'metrics.csv').open()))
metrics=[r for r in metrics if r['branch'] in ['original','mode16']]
def hit(a,b,t):
    e=t[1]-t[0];f=t[2]-t[0];d=b-a;q=a-t[0];h=np.cross(d,f);det=np.dot(e,h)
    if abs(det)<1e-15:return None
    u=np.dot(q,h)/det;v=np.dot(d,np.cross(q,e))/det;s=np.dot(f,np.cross(q,e))/det
    if u<=1e-8 or v<=1e-8 or u+v>=1-1e-8 or s<=1e-8 or s>=1-1e-8:return None
    return a+s*d
# Independent geometry witness: all three SDF values positive, but triangle edges intersect.
x=state('original',499);d=state('original',499,field='sdf')
ft=foot[of];fmin=ft.min(1);fmax=ft.max(1)
eligible=np.flatnonzero(np.all((d[faces]>0)&(d[faces]<1e100),axis=1))
center=x[50]
eligible=eligible[np.argsort(np.linalg.norm(x[faces[eligible]].mean(1)-center,axis=1))]
witness=None
for fi in eligible:
    tri=x[faces[fi]]
    candidates=np.flatnonzero(np.all(fmax>=tri.min(0),axis=1)&np.all(fmin<=tri.max(0),axis=1))
    for oi in candidates:
        contacts=[]
        for k in range(3):
            p=hit(tri[k],tri[(k+1)%3],ft[oi])
            if p is not None:contacts.append(p)
            p=hit(ft[oi,k],ft[oi,(k+1)%3],tri)
            if p is not None:contacts.append(p)
        if contacts:
            witness={'frame':499,'cloth_face':int(fi),'vertices':faces[fi].tolist(),'vertex_sdf_mm':(d[faces[fi]]*1000).tolist(),'foot_face':int(oi),'intersection_points':np.array(contacts).tolist()}
            break
    if witness:break
# Mesh-only images: headings and labels are separate editable elements in the slides.
local_center=(initial[42]+initial[50])/2
radius=.023
mask=np.any(np.linalg.norm(initial[faces]-local_center,axis=2)<radius,axis=1)
footmask=np.any(np.linalg.norm(ft-local_center,axis=2)<radius,axis=1)
def mesh_image(branch,frame,name):
    p=initial if branch=='common' else state(branch,frame)
    fig=plt.figure(figsize=(6,5),dpi=180);ax=fig.add_axes([0,0,1,1],projection='3d',computed_zorder=False)
    ax.add_collection3d(Poly3DCollection(ft[footmask],facecolors='#999999',edgecolors='#999999',alpha=.5,linewidth=.15))
    ax.add_collection3d(Poly3DCollection(p[faces[mask]],facecolors='#3597ba',edgecolors='#07556f',alpha=.4,linewidth=.5))
    ax.scatter(*p[42],c='#d73027',s=80,depthshade=False,zorder=20);ax.scatter(*p[50],c='#7b3294',s=80,depthshade=False,zorder=20)
    for setter,c in zip([ax.set_xlim,ax.set_ylim,ax.set_zlim],local_center):setter(c-radius,c+radius)
    ax.set_box_aspect((1,1,1));ax.view_init(25,-68);ax.set_axis_off()
    fig.savefig(assets/name,transparent=True,bbox_inches='tight',pad_inches=0);plt.close(fig)
mesh_image('common',498,'common498.png');mesh_image('original',499,'original499.png');mesh_image('mode16',499,'mode16_499.png')
if witness:
    fi=witness['cloth_face'];oi=witness['foot_face'];tri=x[faces[fi]];obs=ft[oi];p=np.array(witness['intersection_points']);c=np.concatenate([tri,obs]).mean(0);span=np.ptp(np.concatenate([tri,obs]),axis=0).max()*.6
    fig=plt.figure(figsize=(6,5),dpi=180);ax=fig.add_axes([0,0,1,1],projection='3d',computed_zorder=False)
    ax.add_collection3d(Poly3DCollection([obs],facecolors='#888888',edgecolors='#555555',alpha=.5,linewidth=1))
    ax.add_collection3d(Poly3DCollection([tri],facecolors='#3597ba',edgecolors='#07556f',alpha=.4,linewidth=1))
    ax.scatter(tri[:,0],tri[:,1],tri[:,2],c='#167744',s=50,depthshade=False);ax.scatter(p[:,0],p[:,1],p[:,2],c='red',s=60,depthshade=False)
    for setter,z in zip([ax.set_xlim,ax.set_ylim,ax.set_zlim],c):setter(z-span,z+span)
    ax.set_box_aspect((1,1,1));ax.view_init(24,-55);ax.set_axis_off();fig.savefig(assets/'face_only_witness.png',transparent=True,bbox_inches='tight',pad_inches=0);plt.close(fig)
init=np.load(RESULTS/'mode16/frame_499_initialized/position.npy')
initshift=float(np.linalg.norm(init-initial,axis=1).max()*1000)
summary={'fork_frame':498,'output_frames':[499,500,501],'force':3,'dt':.001,'iterations':25,
    'same_state_checks':identical,'restore_errors':restore_errors,'gui500_max_abs_error':gui_error,
    'newly_penetrating_vertices':watch,'points':rows,'metrics':metrics,'face_only_witness':witness,
    'initialization_max_shift_mm':initshift,
    'limits':['Already existing penetration at frame 498','Late switch to mode 16; not mode 16 from frame 0','Static first foot obstacle','SDF out-of-grid values are excluded and counted separately']}
(HERE/'package/summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf8')
print(json.dumps({'same_state':all(identical.values()),'gui500_error':gui_error,'watch':watch,'witness':witness,'init_shift_mm':initshift},ensure_ascii=False))
