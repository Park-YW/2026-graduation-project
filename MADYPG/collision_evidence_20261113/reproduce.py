"""Pure NumPy replay of one PBD step, with cubic SDF evaluation and contacts.
Inputs: initial snapshot, C++-exported rest matrices/grouping, static SDF grid.
No C++ solver call, final-position injection, or stored contact list is used.
Run: python reproduce.py   (outputs python/, comparison.json)
"""
from pathlib import Path
import csv,json,struct
import numpy as np
from sdf_shape import shape
ROOT=Path(__file__).resolve().parent
F=np.float32
def dot(a,b):
 q=a*b
 # Eigen's fixed-size 3-vector reduction uses x + (y + z).
 return q[...,0]+(q[...,1]+q[...,2])
class SDF:
 def __init__(self,p):
  self.raw=p.read_bytes();self.offset=0
  self.lo=self.read('<f8',3);self.hi=self.read('<f8',3)
  self.res=self.read('<u4',3);self.size=self.read('<f8',3);self.inv=self.read('<f8',3)
  self.read('<u8',2)
  assert self.read('<u8',1)[0]==1
  self.nodes=self.read('<f8',int(self.read('<u8',1)[0]))
  assert self.read('<u8',1)[0]==1
  self.cells=self.read('<u4',int(self.read('<u8',1)[0])*32).reshape(-1,32)
  assert self.read('<u8',1)[0]==1
  self.maps=self.read('<u4',int(self.read('<u8',1)[0]))
  assert self.offset==len(self.raw)
 def read(self,dtype,n):
  a=np.frombuffer(self.raw,dtype,count=n,offset=self.offset).copy();self.offset+=a.nbytes;return a
 def __call__(self,x,gradient=False):
  x=np.atleast_2d(x).astype(np.float64)
  valid=np.all((x>=self.lo)&(x<=self.hi),axis=1)
  result=np.full(len(x),np.finfo(float).max);grad=np.zeros_like(x)
  p=x[valid];mi=np.minimum(((p-self.lo)*self.inv).astype(np.uint32),self.res-1)
  linear=mi[:,0]+self.res[0]*(mi[:,1]+self.res[1]*mi[:,2]);cell=self.cells[self.maps[linear]]
  low=self.lo+mi*self.size;high=low+self.size;c0=2/(high-low);c1=(high+low)/(high-low)
  xi=c0*p-c1;co=self.nodes[cell];N=shape(xi);val=np.zeros(len(p))
  for j in range(32):val+=co[:,j]*N[:,j]
  result[valid]=val
  if gradient:
   # Complex-step gives the analytic derivative of the cubic polynomial.
   for k in range(3):
    z=xi.astype(complex);z[:,k]+=1e-30j;dN=shape(z).imag/1e-30;v=np.zeros(len(p))
    for j in range(32):v+=co[:,j]*dN[:,j]
    grad[valid,k]=v*c0[:,k]
   return result,grad
  return result
def strain_step(x,w,ids,A):
 p=x[ids].copy();corr=np.zeros_like(p);im=w[ids]
 for i,j in [(0,0),(1,0),(1,1)]:
  r=(p[:,1:]+corr[:,1:])-(p[:,0:1]+corr[:,0:1])
  fi=r[:,0]*A[:,0,i,None]+r[:,1]*A[:,1,i,None]
  fj=r[:,0]*A[:,0,j,None]+r[:,1]*A[:,1,j,None]
  prod=fi*fj;S=(prod[:,0]+prod[:,1])+prod[:,2];d=np.zeros_like(p)
  for k in range(2):
   d[:,k+1]=fj*A[:,k,i,None]+fi*A[:,k,j,None]
   d[:,0]-=d[:,k+1]
  den=im[:,0]*dot(d[:,0],d[:,0])+im[:,1]*dot(d[:,1],d[:,1])+im[:,2]*dot(d[:,2],d[:,2])
  lam=np.zeros(len(ids),np.float32);ok=den!=0
  lam[ok]=((S[ok]-F(1)) if i==j else S[ok])/den[ok]*F(.1)
  for k in range(3):corr[:,k]-=(lam*im[:,k])[:,None]*d[:,k]
 x[ids]=p+corr
def bend_step(x,w,ids,Q):
 order=[2,3,0,1];ii=ids[:,order];p=x[ii].copy();im=w[ii];energy=np.zeros(len(ids),np.float32);grad=np.zeros_like(p)
 for k in range(4):
  for j in range(4):
   energy+=Q[:,j,k]*dot(p[:,k],p[:,j])
   grad[:,j]+=Q[:,j,k,None]*p[:,k]
 energy*=F(.5);den=np.zeros(len(ids),np.float32)
 for j in range(4):den+=im[:,j]*dot(grad[:,j],grad[:,j])
 scale=np.zeros_like(den);ok=np.abs(den)>F(1e-6);scale[ok]=energy[ok]/den[ok]
 for j in range(4):p[:,j]+=(-F(.05)*(scale*im[:,j]))[:,None]*grad[:,j]
 x[ii]=p
def replay():
 dest=ROOT/'python';dest.mkdir(exist_ok=True);sdf=SDF(ROOT/'native/foot.cdf')
 x0=np.load(ROOT/'snapshot_000001/mesh_position.npy');x=x0.copy()
 v=np.load(ROOT/'snapshot_000001/particle_velocity.npy').astype(F);mass=np.load(ROOT/'snapshot_000001/particle_mass.npy').astype(F);w=F(1)/mass
 sel=np.load(ROOT/'snapshot_000001/force_vertices.npy');h=F(.001);force=F(3.32399988)
 v[sel]+=(((F(1)/F(len(sel)))*w[sel])*h)[:,None]*np.array([force*F(3),force*F(.5),0],dtype=F)
 v+=h*np.array([0,-25,0],dtype=F);x+=h*v
 np.save(dest/'predicted_position.npy',x)
 rows=list(csv.DictReader(open(ROOT/'native/constraints.csv')));groups=[]
 for g in range(max(int(r['group']) for r in rows)+1):
  blocks=[]
  for kind in ['strain','bend']:
   rr=[r for r in rows if int(r['group'])==g and r['type']==kind];n=3 if kind=='strain' else 4
   ids=np.array([[int(r[f'v{k}']) for k in range(n)] for r in rr]);
   mat=np.array([[float(r[f'a{k}']) for k in range(4 if kind=='strain' else 16)] for r in rr],dtype=F).reshape(-1,2 if kind=='strain' else 4,2 if kind=='strain' else 4)
   if rr:blocks.append((kind,ids,mat,np.array([int(r['id']) for r in rr])))
  groups.append(blocks)
 events=[];errors=[]
 for it in range(25):
  for gi,blocks in enumerate(groups):
   for kind,ids,mat,cids in blocks:
    before=x[ids].copy();d0=sdf(before.reshape(-1,3)).reshape(ids.shape)
    (strain_step if kind=='strain' else bend_step)(x,w,ids,mat)
    d1=sdf(x[ids].reshape(-1,3)).reshape(ids.shape)
    for r,j in zip(*np.where((d0>=0)&(d0<1e100)&(d1<0))):events.append(dict(iteration0=it,group0=gi,constraint0=int(cids[r]),type=kind,vertex0=int(ids[r,j]),before_sdf_m=float(d0[r,j]),after_sdf_m=float(d1[r,j])))
  ref=np.load(ROOT/f'native/iteration_{it}_position.npy')
  errors.append(float(np.max(np.abs(x-ref))))
  np.save(dest/f'iteration_{it}_position.npy',x)
 v=(F(1)/h)*(x-x0)
 np.save(dest/'before_contact_velocity.npy',v)
 # Static-foot narrow phase; all vertices are tested (no BVH acceleration).
 distance,normal=sdf(x,True);contact=np.flatnonzero(distance<float(F(.005)))
 n=normal[contact];n/=np.linalg.norm(n,axis=1)[:,None];n=n.astype(F)
 dist=(distance[contact]-float(F(.005))).astype(F)
 cp=x[contact]-dist[:,None]*n
 u=dot(n,v[contact]);t=v[contact]-u[:,None]*n;tl=dot(t,t);ok=tl>F(1e-6);t[ok]*=(F(1)/np.sqrt(tl[ok]))[:,None]
 inv=F(1)/dot(n,w[contact,None]*n)
 pmax=F(1)/dot(t,w[contact,None]*t)*dot(v[contact],t)
 goal=np.where(u<0,-(F(.05)*F(.6))*u,F(0)) # cloth .05 * rigid-body default .6
 sums=np.zeros(len(contact),dtype=F);depth=dot(n,x[contact]-cp)
 for it in range(5):
  mag=inv*(goal-dot(v[contact],n));mag=np.maximum(mag,-sums)
  mag=np.where(depth<0,mag-F(3000)*inv*depth,mag).astype(F)
  p=mag[:,None]*n;sums+=mag;pn=dot(p,n);fp=(F(.1)+F(.2))*pn
  friction=np.where(fp>pmax,pmax,np.where(fp < -pmax,-pmax,fp))
  p-=friction[:,None]*t;v[contact]+=w[contact,None]*p
 np.save(dest/'final_position.npy',x);np.save(dest/'final_velocity.npy',v);np.save(dest/'final_sdf.npy',sdf(x));np.save(dest/'contact_vertices.npy',contact)
 (dest/'crossings.json').write_text(json.dumps(events,indent=2))
 report={'position_max_abs_error_per_iteration_m':errors,'python_crossings':events,'python_contact_count':len(contact),'native':{}}
 for what,old in [('position','mesh_position'),('velocity','particle_velocity'),('sdf','cloth_sdf')]:
  a=np.load(dest/f'final_{what}.npy').squeeze();b=np.load(ROOT/f'snapshot_000002/{old}.npy').squeeze();ok=(np.abs(a.astype(float))<1e100)&(np.abs(b.astype(float))<1e100)
  report[f'python_{what}_max_abs_error']=float(np.max(np.abs(a[ok]-b[ok])))
  a=np.load(ROOT/f'native/final_{what}.npy').squeeze();report['native'][what+'_bitwise_equal']=bool(np.array_equal(a,b))
 known=np.load(ROOT/'snapshot_000001/cloth_sdf.npy');calc=sdf(x0);valid=known<1e100
 report['python_initial_sdf_max_abs_error_m']=float(np.max(np.abs(known[valid]-calc[valid])))
 native_contacts=list(csv.DictReader(open(ROOT/'native/contacts.csv')))
 report['contact_vertex_sets_equal']=set(map(int,contact))=={int(r['vertex0']) for r in native_contacts}
 report['native_effective_friction']=sorted(set(float(r['friction']) for r in native_contacts))
 report['predicted_inside_vertices']=np.flatnonzero(sdf(np.load(dest/'predicted_position.npy'))<0).tolist()
 report['final_inside_vertices']=np.flatnonzero(sdf(x)<0).tolist()
 native_events=list(csv.DictReader(open(ROOT/'native/crossings.csv')))
 keys=['iteration0','group0','constraint0','vertex0']
 report['constraint_crossing_events_equal']=len(events)==len(native_events) and all(all(a[k]==int(b[k]) for k in keys) and a['type']==b['type'] and a['before_sdf_m']==float(b['before_sdf_m']) and a['after_sdf_m']==float(b['after_sdf_m']) for a,b in zip(events,native_events))
 report['velocity_tolerance_m_per_s']=1e-4
 report['all_checks_pass']=max(errors)==0 and report['python_position_max_abs_error']==0 and report['python_sdf_max_abs_error']==0 and report['python_velocity_max_abs_error']<=1e-4 and report['contact_vertex_sets_equal'] and report['constraint_crossing_events_equal'] and all(report['native'].values())
 (ROOT/'comparison.json').write_text(json.dumps(report,indent=2))
 print(json.dumps({k:v for k,v in report.items() if k not in ['python_crossings','position_max_abs_error_per_iteration_m']},indent=2))
 assert report['all_checks_pass'], 'Replay mismatch: inspect comparison.json'
if __name__=='__main__':replay()
