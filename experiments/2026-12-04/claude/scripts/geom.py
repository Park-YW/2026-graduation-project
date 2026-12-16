"""Independent geometry checks written separately from the C++ code (numpy, float64)."""
import os
HERE=os.path.dirname(os.path.abspath(__file__))
REPO=os.environ.get('LAB_REPO',os.path.abspath(os.path.join(HERE,'..','..','..','..')))
RUNS=os.environ.get('LAB_RUNS',os.path.join(HERE,'..','results'))+os.sep
import numpy as np
R=os.path.join(REPO,'MADYPG','collision_evidence_20261113')+os.sep
FV=np.load(R+'obstacle_vertices.npy').reshape(-1,3).astype(np.float64); FF=np.load(R+'obstacle_faces.npy').reshape(-1,3).astype(int)
CF=np.load(R+'snapshot_000001/mesh_faces.npy').reshape(-1,3).astype(int)
FT=FV[FF]; Fmin=FT.min(1); Fmax=FT.max(1)
def seg_tri(p,q,t):
    """segments p[i]->q[i] against triangles t[i]; strict interior hit"""
    e=t[:,1]-t[:,0]; f=t[:,2]-t[:,0]; d=q-p; s=p-t[:,0]
    h=np.cross(d,f); det=np.einsum('ij,ij->i',e,h); ok=np.abs(det)>1e-16
    inv=np.where(ok,1/np.where(ok,det,1),0)
    u=np.einsum('ij,ij->i',s,h)*inv; qq=np.cross(s,e); v=np.einsum('ij,ij->i',d,qq)*inv; w=np.einsum('ij,ij->i',f,qq)*inv
    return ok&(u>1e-8)&(v>1e-8)&(u+v<1-1e-8)&(w>1e-8)&(w<1-1e-8)
def pairs(X,pad=0.0):
    T=X[CF]; lo=T.min(1)-pad; hi=T.max(1)+pad
    I=[];J=[]
    for a in range(0,len(T),256):
        m=np.all(lo[a:a+256,None,:]<=Fmax[None],axis=2)&np.all(hi[a:a+256,None,:]>=Fmin[None],axis=2)
        i,j=np.nonzero(m); I.append(i+a);J.append(j)
    return np.concatenate(I),np.concatenate(J)
def crossed_faces(X):
    """cloth faces with an edge through a foot triangle or a foot edge through the cloth face (all pairs, bbox prefilter only)"""
    X=X.astype(np.float64); T=X[CF]; I,J=pairs(X); hit=np.zeros(len(I),bool)
    for k in range(3):
        hit|=seg_tri(T[I,k],T[I,(k+1)%3],FT[J]); hit|=seg_tri(FT[J,k],FT[J,(k+1)%3],T[I])
    return np.unique(I[hit]), (I[hit],J[hit])
def sat_gap(A,B):
    """static separation of triangle sets A[i],B[i]: >0 separated by that much along the best of 11 axes, <0 overlapping"""
    ea=np.stack([A[:,(k+1)%3]-A[:,k] for k in range(3)],1); eb=np.stack([B[:,(k+1)%3]-B[:,k] for k in range(3)],1)
    axes=[np.cross(ea[:,0],ea[:,1]),np.cross(eb[:,0],eb[:,1])]+[np.cross(ea[:,i],eb[:,j]) for i in range(3) for j in range(3)]
    best=np.full(len(A),-np.inf)
    for n in axes:
        L=np.linalg.norm(n,axis=1); ok=L>1e-12; n=n/np.where(ok,L,1)[:,None]
        pa=np.einsum('ikj,ij->ik',A,n); pb=np.einsum('ikj,ij->ik',B,n)
        g=np.maximum(pa.min(1)-pb.max(1),pb.min(1)-pa.max(1)); best=np.where(ok,np.maximum(best,g),best)
    return best
def inside_by_ray(P):
    """point-in-closed-mesh by counting +x ray crossings (independent of the SDF grid)"""
    P=P.astype(np.float64); n=np.zeros(len(P),int)
    a,b,c=FT[:,0],FT[:,1],FT[:,2]
    for i,p in enumerate(P):
        m=(Fmin[:,1]<=p[1])&(Fmax[:,1]>=p[1])&(Fmin[:,2]<=p[2])&(Fmax[:,2]>=p[2])&(Fmax[:,0]>=p[0])
        if not m.any(): continue
        A,B,C=a[m],b[m],c[m]
        d=(B[:,1]-A[:,1])*(C[:,2]-A[:,2])-(B[:,2]-A[:,2])*(C[:,1]-A[:,1])
        ok=np.abs(d)>1e-18; d=np.where(ok,d,1)
        u=((p[1]-A[:,1])*(C[:,2]-A[:,2])-(p[2]-A[:,2])*(C[:,1]-A[:,1]))/d
        v=((B[:,1]-A[:,1])*(p[2]-A[:,2])-(B[:,2]-A[:,2])*(p[1]-A[:,1]))/d
        x=A[:,0]+u*(B[:,0]-A[:,0])+v*(C[:,0]-A[:,0])
        n[i]=np.sum(ok&(u>=0)&(v>=0)&(u+v<=1)&(x>p[0]))
    return n%2==1
def load(run):
    L=RUNS+run+'/'
    return np.load(L+'positions.npy'),np.load(L+'sdf.npy'),list(np.load(L+'frames.npy'))
