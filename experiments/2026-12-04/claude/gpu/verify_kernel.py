"""Runs face_kernel.comp on real kernel inputs dumped by lab (dump=FRAME:ITER) and compares
with the C++ kernel outputs. Needs: pip install moderngl numpy. Any OpenGL 4.3 driver works;
in the 2026-12-04 check it was Mesa llvmpipe (CPU rasteriser), so this proves the shader
computes the same values, not how fast a real GPU runs it."""
import sys, time, numpy as np, moderngl
dump, data = sys.argv[1], sys.argv[2]
here = __file__.rsplit('/', 1)[0] if '/' in __file__ else '.'
old = np.fromfile(dump+'/old.f32', 'f4').reshape(-1, 3); cur = np.fromfile(dump+'/cur.f32', 'f4').reshape(-1, 3)
pushed = np.fromfile(dump+'/pushed.f32', 'f4').reshape(-1, 3)
refPush = np.fromfile(dump+'/corner_push.f32', 'f4').reshape(-1, 3); refFrac = np.fromfile(dump+'/corner_fraction.f32', 'f4')
faces = np.load(data+'/snapshot_000001/mesh_faces.npy').reshape(-1, 3).astype('i4')
ov = np.load(data+'/obstacle_vertices.npy').reshape(-1, 3).astype('f4'); of = np.load(data+'/obstacle_faces.npy').reshape(-1, 3).astype(int)
p = ov[of]; n = np.cross(p[:, 1]-p[:, 0], p[:, 2]-p[:, 0]); keep = (n*n).sum(1) >= 1e-20; p = p[keep]
# normal exactly as Eigen float32: cross, then normalised
n = n[keep].astype('f4'); n = (n / np.sqrt((n*n).sum(1, dtype='f4'))[:, None]).astype('f4')
omin, omax = p.min(1), p.max(1)
def pad(x): return np.concatenate([x, np.zeros((len(x), 1), x.dtype)], 1).astype(x.dtype).tobytes()
def pairs(oldp, curp):
    """broad phase on the CPU: every obstacle whose box touches the face box grown by 4 mm, ascending ids"""
    t = np.concatenate([oldp[faces], curp[faces]], 1); lo = t.min(1)-0.0042; hi = t.max(1)+0.0042
    start = [0]; lst = []
    for i in range(len(faces)):
        j = np.nonzero(np.all(omin <= hi[i], 1) & np.all(omax >= lo[i], 1))[0]; lst.append(j); start.append(start[-1]+len(j))
    return np.array(start, 'i4'), np.concatenate(lst).astype('i4')
ctx = moderngl.create_standalone_context(backend='egl') if sys.platform.startswith('linux') else moderngl.create_standalone_context()
print('renderer:', ctx.info['GL_RENDERER'], '|', ctx.info['GL_VERSION'])
cs = ctx.compute_shader(open(here+'/face_kernel.comp').read())
def run(oldp, curp, clip):
    st, ls = pairs(oldp, curp)
    bufs = [ctx.buffer(pad(oldp)), ctx.buffer(pad(curp)), ctx.buffer(pad(faces)), ctx.buffer(pad(p[:, 0])), ctx.buffer(pad(p[:, 1])), ctx.buffer(pad(p[:, 2])),
            ctx.buffer(pad(n)), ctx.buffer(st.tobytes()), ctx.buffer(ls.tobytes()), ctx.buffer(reserve=len(faces)*3*16)]
    for i, b in enumerate(bufs): b.bind_to_storage_buffer(i)
    cs['clipPass'] = clip; cs['faceCount'] = len(faces)
    t0 = time.perf_counter(); cs.run((len(faces)+63)//64); ctx.finish(); out = np.frombuffer(bufs[-1].read(), 'f4').reshape(-1, 4); dt = time.perf_counter()-t0
    return out, len(ls), dt
push, npairs, t1 = run(old, cur, 0)
d = np.abs(push[:, :3]-refPush)
print(f'candidate pairs {npairs}; corners {len(refPush)}; corners pushed by C++ {int((np.abs(refPush).sum(1) > 0).sum())}, by shader {int((np.abs(push[:, :3]).sum(1) > 0).sum())}')
print(f'push kernel : max |difference| = {d.max()*1000:.3e} mm ; corners where only one side pushes = {int(((np.abs(refPush).sum(1) > 0) != (np.abs(push[:, :3]).sum(1) > 0)).sum())}')
frac, _, t2 = run(old, pushed, 1)
print(f'clip kernel : corners limited by C++ {int((refFrac < 1).sum())}, by shader {int((frac[:, 3] < 1).sum())}; max |fraction difference| = {np.abs(frac[:, 3]-refFrac).max():.3e}')
print(f'shader wall time on this renderer: push {t1*1000:.2f} ms, clip {t2*1000:.2f} ms (includes read-back)')
