// Adapted from Claude face_kernel.comp; curPos.w carries inverse mass.
#pragma once
inline constexpr const char* kFaceContactShader = R"GLSL(
#version 430
// Face kernel of 16-2 as an OpenGL compute shader (one invocation per cloth face).
// Same steps as FaceContactLab::kernelFaces. Inputs are read-only; each invocation
// writes only its own three corner slots, so no ordering or locking is needed.
layout(local_size_x = 64) in;
layout(std430, binding = 0) readonly buffer OldPos   { vec4 oldPos[]; };
layout(std430, binding = 1) readonly buffer CurPos   { vec4 curPos[]; };
layout(std430, binding = 2) readonly buffer Faces    { ivec4 faces[]; };      // xyz: vertex ids
layout(std430, binding = 3) readonly buffer ObsP0    { vec4 obsP0[]; };
layout(std430, binding = 4) readonly buffer ObsP1    { vec4 obsP1[]; };
layout(std430, binding = 5) readonly buffer ObsP2    { vec4 obsP2[]; };
layout(std430, binding = 6) readonly buffer ObsN     { vec4 obsN[]; };
layout(std430, binding = 7) readonly buffer PairStart{ int pairStart[]; };    // CSR: faces+1 entries
layout(std430, binding = 8) readonly buffer PairList { int pairList[]; };     // obstacle ids, ascending
layout(std430, binding = 9) writeonly buffer CornerOut { vec4 cornerOut[]; }; // push: xyz. clip: w=fraction, xyz=normal
uniform int clipPass;
uniform int faceCount;
const float skin = 0.00020;

// Match Eigen Vector3 reduction order and prevent fused/reassociated arithmetic.
// Round division and square root through FP64: GLSL float operations permit
// implementation-dependent approximation, which can change the chosen plane.
float div32(float a,float b){return float(double(a)/double(b));}
vec3 div32v(vec3 a,float b){return vec3(div32(a.x,b),div32(a.y,b),div32(a.z,b));}
precise float dot3(vec3 a, vec3 b) { precise float x=a.x*b.x; precise float y=a.y*b.y; precise float z=a.z*b.z; return x+(y+z); }
precise vec3 cross3(vec3 a, vec3 b) { precise vec3 c=vec3(a.y*b.z-a.z*b.y,a.z*b.x-a.x*b.z,a.x*b.y-a.y*b.x); return c; }
precise float low3(vec3 a, vec3 b, vec3 c, vec3 n)  { return min(dot3(n,a), min(dot3(n,b), dot3(n,c))); }
precise float high3(vec3 a, vec3 b, vec3 c, vec3 n) { return max(dot3(n,a), max(dot3(n,b), dot3(n,c))); }

void main() {
  int f = int(gl_GlobalInvocationID.x);
  if (f >= faceCount) return;
  ivec3 id = faces[f].xyz;
  precise vec3 a[3]; vec3 b[3]; vec3 b0[3];
  for (int k = 0; k < 3; ++k) { a[k] = oldPos[id[k]].xyz; b[k] = curPos[id[k]].xyz; b0[k] = b[k]; }
  precise vec3 lo = min(min(min(a[0],a[1]),a[2]), min(min(b[0],b[1]),b[2])) - skin;
  precise vec3 hi = max(max(max(a[0],a[1]),a[2]), max(max(b[0],b[1]),b[2])) + skin;
  precise float frac[3] = float[3](1.0, 1.0, 1.0);
  precise vec3 fracN[3] = vec3[3](vec3(0), vec3(0), vec3(0));

  for (int s = pairStart[f]; s < pairStart[f+1]; ++s) {
    int j = pairList[s];
    precise vec3 p0 = obsP0[j].xyz, p1 = obsP1[j].xyz, p2 = obsP2[j].xyz, on = obsN[j].xyz;
    precise vec3 olo = min(p0, min(p1, p2)), ohi = max(p0, max(p1, p2));
    if (any(greaterThan(olo, hi)) || any(lessThan(ohi, lo))) continue;

    // separating-plane search: 11 axes, both directions
    precise vec3 ea[3] = vec3[3](a[1]-a[0], a[2]-a[1], a[0]-a[2]);
    precise vec3 eb[3] = vec3[3](p1-p0, p2-p1, p0-p2);
    precise float best = -3.402823466e+38; vec3 planeN = vec3(0); float planeLevel = 0.0; bool separated = false;
    for (int t = 0; t < 11 && !separated; ++t) {
      precise vec3 dir = t == 0 ? on : t == 1 ? cross3(ea[0], ea[1]) : cross3(ea[(t-2)/3], eb[(t-2)%3]);
      precise float len = float(sqrt(double(dot3(dir,dir))));
      if (len < 1e-12) continue;
      precise vec3 n = div32v(dir,len);
      for (int side = 0; side < 2; ++side) {
        precise float level = high3(p0, p1, p2, n);
        precise float gap = low3(a[0], a[1], a[2], n) - level;
        if (gap >= skin*0.99 && low3(b[0], b[1], b[2], n) - level >= skin*0.99) { separated = true; break; }
        if (gap > best) { best = gap; planeN = n; planeLevel = level; }
        n = -n;
      }
    }
    if (separated) continue;
    if (best < 0.0) { planeN = on; planeLevel = high3(p0, p1, p2, on); }

    for (int k = 0; k < 3; ++k) {
      if (curPos[id[k]].w == 0.0) continue; // fixed vertices
      precise float end = dot3(planeN, b[k]) - planeLevel;
      if (end >= skin) continue;
      if (clipPass != 0) {
        precise float start = dot3(planeN, a[k]) - planeLevel;
        if (start > 0.0 && end < start) {
          precise float c = clamp(div32(start - skin*0.9, start - end), 0.0, 1.0);
          if (c < frac[k]) { frac[k] = c; fracN[k] = planeN; }
        }
      } else {
        b[k] += (skin - end) * planeN;
        lo = min(lo, b[k]); hi = max(hi, b[k]);
      }
    }
  }
  for (int k = 0; k < 3; ++k)
    cornerOut[3*f + k] = clipPass != 0 ? vec4(fracN[k], frac[k]) : vec4(b[k] - b0[k], 0.0);
}

)GLSL";
