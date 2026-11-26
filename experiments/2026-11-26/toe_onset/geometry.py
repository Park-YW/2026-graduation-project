import numpy as np

def front_distance(vertices,faces,origin):
    """Frontmost intersection along the infinite -X line through the foot tip.
    Positive: cloth in front of tip. Negative: tip protrudes through front cloth.
    NaN: no intersection on this line (not silently treated as zero).
    """
    tri=vertices[faces].astype(np.float64)
    direction=np.array([-1.,0.,0.]);origin=np.asarray(origin,dtype=np.float64)
    e1=tri[:,1]-tri[:,0];e2=tri[:,2]-tri[:,0]
    h=np.cross(direction,e2);det=np.einsum('ij,ij->i',e1,h)
    inv=np.divide(1.,det,out=np.zeros_like(det),where=np.abs(det)>1e-14)
    delta=origin-tri[:,0];u=np.einsum('ij,ij->i',delta,h)*inv
    q=np.cross(delta,e1);v=q@direction*inv;t=np.einsum('ij,ij->i',e2,q)*inv
    valid=(np.abs(det)>1e-14)&(u>=-1e-10)&(v>=-1e-10)&(u+v<=1+1e-10)
    ids=np.flatnonzero(valid)
    if len(ids)==0:return float('nan'),-1
    index=ids[np.argmax(t[ids])]
    return float(t[index]),int(index)
