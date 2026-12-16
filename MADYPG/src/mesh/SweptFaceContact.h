#pragma once
#include <Simulation/SimulationModel.h>
#include <algorithm>
#include <array>
#include <numeric>
#include <functional>
#include <chrono>
#include <cstdlib>
#include "FaceContactGpu.h"

// Static foot against moving cloth. A separating plane shared by the old
// and proposed triangle certifies separation throughout linear interpolation.
class SweptFaceContact {
  using V = Vector3r;
  using Tri = std::array<V,3>;
  using Box = Eigen::AlignedBox<Real,3>;
  static constexpr Real skin = Real(0.00020);
  struct Obstacle { Tri p; V n; Box box; };
  struct Node { Box box; int begin, end, left=-1, right=-1; };
  struct Face { Eigen::Vector3i id; Box region; std::vector<int> nearby; };
  struct Plane { V n; Real level; };
  std::vector<Obstacle> obstacle;
  std::vector<int> order;
  std::vector<Node> tree;
  std::vector<Face> cloth;
  std::vector<V> old;
  std::vector<Real> fraction;
  // slideClip: plane normal that produced fraction[i]
  std::vector<V> limitNormal;
  // parallelKernels: one slot per face corner, gathered per vertex
  std::vector<V> cornerPush, cornerNormal;
  std::vector<Real> cornerFraction;
  std::vector<int> vertexStart, vertexCorner;

  FaceContactGpuInput gpuInput;
  std::vector<FaceContactGpuInput::F4> gpuOutput;
  void kernelFacesGpu(const PBD::ParticleData& pd,bool clip) {
    const bool profiling=std::getenv("MADYPG_GPU_PROFILE")!=nullptr;
    const auto profileBegin=profiling?std::chrono::steady_clock::now():std::chrono::steady_clock::time_point{};
    auto pack=[](const V& v,float w=0.f){return FaceContactGpuInput::F4{float(v.x()),float(v.y()),float(v.z()),w};};
    if(gpuInput.faces.empty()){
      for(const auto& f:cloth)gpuInput.faces.push_back({f.id[0],f.id[1],f.id[2],0});
      for(const auto& o:obstacle){gpuInput.obstacle0.push_back(pack(o.p[0]));gpuInput.obstacle1.push_back(pack(o.p[1]));gpuInput.obstacle2.push_back(pack(o.p[2]));gpuInput.normal.push_back(pack(o.n));}
    }
    gpuInput.oldPosition.resize(pd.size());gpuInput.position.resize(pd.size());
    for(unsigned i=0;i<pd.size();++i){gpuInput.oldPosition[i]=pack(old[i]);gpuInput.position[i]=pack(pd.getPosition(i),float(pd.getInvMass(i)));}
    gpuInput.starts.clear();gpuInput.pairs.clear();gpuInput.starts.push_back(0);gpuInput.clip=clip;
    for(auto& f:cloth){
      Box bounds;for(int k=0;k<3;++k){bounds.extend(old[f.id[k]]);bounds.extend(pd.getPosition(f.id[k]));}
      bounds.min().array()-=skin;bounds.max().array()+=skin;
      if(f.region.isEmpty()||!f.region.contains(bounds)){f.region=bounds;f.region.min().array()-=Real(.004);f.region.max().array()+=Real(.004);f.nearby.clear();query(0,f);std::sort(f.nearby.begin(),f.nearby.end());}
      gpuInput.pairs.insert(gpuInput.pairs.end(),f.nearby.begin(),f.nearby.end());gpuInput.starts.push_back(int(gpuInput.pairs.size()));
    }
    if(profiling)gpuInput.prepareMs=std::chrono::duration<double,std::milli>(std::chrono::steady_clock::now()-profileBegin).count();
    gpuKernel(gpuInput,gpuOutput);++gpuDispatches;
    if(verifyGpu){
      kernelFacesCpu(pd,clip);
      for(size_t i=0;i<gpuOutput.size();++i){const auto& g=gpuOutput[i];const V v(g[0],g[1],g[2]);
        if(!v.allFinite()||!std::isfinite(g[3]))++gpuNonfinite;
        if(clip){maxGpuFractionError=std::max(maxGpuFractionError,double(std::abs(cornerFraction[i]-g[3])));gpuClipDecisionMismatch+=(cornerFraction[i]<1)!=(g[3]<1);}
        else maxGpuPushError=std::max(maxGpuPushError,double((cornerPush[i]-v).norm()));
      }
    }
    for(size_t i=0;i<gpuOutput.size();++i){const auto& g=gpuOutput[i];if(clip){cornerNormal[i]=V(g[0],g[1],g[2]);cornerFraction[i]=g[3];}else cornerPush[i]=V(g[0],g[1],g[2]);}
  }
  void kernelFaces(const PBD::ParticleData& pd,bool clip){if(gpuKernel)kernelFacesGpu(pd,clip);else kernelFacesCpu(pd,clip);}
  int build(int begin,int end) {
    int index=int(tree.size()); Node node; node.begin=begin; node.end=end;
    for(int k=begin;k<end;++k) node.box.extend(obstacle[order[k]].box);
    tree.push_back(node);
    if(end-begin>8) {
      int axis; node.box.sizes().maxCoeff(&axis); int mid=(begin+end)/2;
      std::nth_element(order.begin()+begin,order.begin()+mid,order.begin()+end,[&](int a,int b){
        return obstacle[a].box.center()[axis]<obstacle[b].box.center()[axis]; });
      int left=build(begin,mid),right=build(mid,end);
      tree[index].left=left;tree[index].right=right;
    }
    return index;
  }
  void query(int i,Face& f) const {
    const Node& n=tree[i]; if(!n.box.intersects(f.region)) return;
    if(n.left>=0) {query(n.left,f);query(n.right,f);return;}
    for(int k=n.begin;k<n.end;++k) if(obstacle[order[k]].box.intersects(f.region)) f.nearby.push_back(order[k]);
  }
  static Real low(const Tri& p,const V& n) {return std::min({n.dot(p[0]),n.dot(p[1]),n.dot(p[2])});}
  static Real high(const Tri& p,const V& n) {return std::max({n.dot(p[0]),n.dot(p[1]),n.dot(p[2])});}

  // SAT axes include both face normals and all nine edge pair normals.
  // A shared plane is sufficient even when the cloth face rotates.
  static bool needsContact(const Tri& a,const Tri& b,const Obstacle& o,Plane& plane) {
    Real best=-std::numeric_limits<Real>::max();
    auto test=[&](const V& direction) {
      Real length=direction.norm(); if(length<Real(1e-12))return false;
      V n=direction/length;
      for(int side=0;side<2;++side,n=-n) {
        Real level=high(o.p,n), gap=low(a,n)-level;
        if(gap>=skin*.99f && low(b,n)-level>=skin*.99f) return true;
        if(gap>best){best=gap;plane={n,level};}
      }
      return false;
    };
    if(test(o.n))return false;
    V ea[3],eb[3]; for(int k=0;k<3;++k){ea[k]=a[(k+1)%3]-a[k];eb[k]=o.p[(k+1)%3]-o.p[k];}
    if(test(ea[0].cross(ea[1])))return false;
    for(const auto& e:ea)for(const auto& g:eb)if(test(e.cross(g)))return false;
    if(best<0) plane={o.n,high(o.p,o.n)}; // recover an initially intersecting face outwards
    return true;
  }
  void pass(PBD::ParticleData& pd,bool clip) {
    for(auto& f:cloth) {
      Tri a,b;Box bounds;
      for(int k=0;k<3;++k){a[k]=old[f.id[k]];b[k]=pd.getPosition(f.id[k]);bounds.extend(a[k]);bounds.extend(b[k]);}
      bounds.min().array()-=skin;bounds.max().array()+=skin;
      if(f.region.isEmpty() || !f.region.contains(bounds)){
        f.region=bounds; f.region.min().array()-=Real(.004);f.region.max().array()+=Real(.004);
        f.nearby.clear();query(0,f);
      }
      for(int j:f.nearby){
        const auto& o=obstacle[j];if(!o.box.intersects(bounds))continue;
        Plane plane;if(!needsContact(a,b,o,plane))continue;
        for(int k=0;k<3;++k){
          int id=f.id[k]; if(pd.getInvMass(id)==0)continue;
          Real end=plane.n.dot(b[k])-plane.level;
          if(end>=skin)continue;
          if(clip){
            Real start=plane.n.dot(a[k])-plane.level;
            if(start>0 && end<start) {
              Real candidate=std::clamp((start-skin*.9f)/(start-end),Real(0),Real(1));
              if(candidate<fraction[id]){fraction[id]=candidate;limitNormal[id]=plane.n;}
            }
          }else{
            b[k]+=(skin-end)*plane.n; pd.getPosition(id)=b[k];
            bounds.extend(b[k]);
          }
        }
      }
    }
  }
  // ---- 16-2: the same contact rule in two data-parallel kernels -------------
  // Face kernel: one cloth face per loop pass. Reads old and current positions,
  // writes only its own three corner slots. Vertex kernel: one vertex per loop
  // pass, reads the corner slots of its faces. No pass reads what another pass
  // writes, so the result is the same for any thread count or execution order.
  // experiments/2026-12-04/claude/gpu/face_kernel.comp is the face kernel as a
  // compute shader.
  void kernelFacesCpu(const PBD::ParticleData& pd,bool clip) {
    const int n=int(cloth.size());
    #pragma omp parallel for schedule(static)
    for(int fi=0;fi<n;++fi) {
      Face& f=cloth[fi];
      Tri a,b,b0;Box bounds;
      for(int k=0;k<3;++k){a[k]=old[f.id[k]];b[k]=pd.getPosition(f.id[k]);bounds.extend(a[k]);bounds.extend(b[k]);
        cornerPush[3*fi+k]=V::Zero();cornerFraction[3*fi+k]=1;}
      b0=b;
      bounds.min().array()-=skin;bounds.max().array()+=skin;
      if(f.region.isEmpty() || !f.region.contains(bounds)){
        f.region=bounds; f.region.min().array()-=Real(.004);f.region.max().array()+=Real(.004);
        f.nearby.clear();query(0,f);std::sort(f.nearby.begin(),f.nearby.end());
      }
      for(int j:f.nearby){
        const auto& o=obstacle[j];if(!o.box.intersects(bounds))continue;
        Plane plane;if(!needsContact(a,b,o,plane))continue;
        for(int k=0;k<3;++k){
          int id=f.id[k]; if(pd.getInvMass(id)==0)continue;
          Real end=plane.n.dot(b[k])-plane.level;
          if(end>=skin)continue;
          if(clip){
            Real start=plane.n.dot(a[k])-plane.level;
            if(start>0 && end<start){
              Real candidate=std::clamp((start-skin*.9f)/(start-end),Real(0),Real(1));
              if(candidate<cornerFraction[3*fi+k]){cornerFraction[3*fi+k]=candidate;cornerNormal[3*fi+k]=plane.n;}
            }
          }else{ b[k]+=(skin-end)*plane.n; bounds.extend(b[k]); }
        }
      }
      if(!clip)for(int k=0;k<3;++k)cornerPush[3*fi+k]=b[k]-b0[k];
    }
  }
  void kernelVertices(PBD::ParticleData& pd,bool clip) {
    const int n=int(pd.size());
    #pragma omp parallel for schedule(static)
    for(int i=0;i<n;++i){
      if(clip){
        Real best=1;V normal=V::Zero();
        for(int c=vertexStart[i];c<vertexStart[i+1];++c){int s=vertexCorner[c];if(cornerFraction[s]<best){best=cornerFraction[s];normal=cornerNormal[s];}}
        fraction[i]=best;limitNormal[i]=normal;
      }else{
        // the largest push among the faces sharing this vertex
        V largest=V::Zero();
        for(int c=vertexStart[i];c<vertexStart[i+1];++c){const V& d=cornerPush[vertexCorner[c]];if(d.squaredNorm()>largest.squaredNorm())largest=d;}
        // Limit the selected vector once, preserving its direction and the face ranking.
        if(maxPushMeters>0 && largest.squaredNorm()>maxPushMeters*maxPushMeters)
          largest *= maxPushMeters/largest.norm();
        if(largest.squaredNorm()>0)pd.getPosition(i)+=largest;
      }
    }
  }
  void push(PBD::ParticleData& pd) {
    if(parallelKernels){kernelFaces(pd,false);kernelVertices(pd,false);}
    else pass(pd,false);
  }
  // Independent endpoint diagnostic: a segment pierces the open triangle.
  static bool pierces(const V& a,const V& b,const Tri& t,Real& hitX) {
    Eigen::Vector3d e=(t[1]-t[0]).cast<double>(),f=(t[2]-t[0]).cast<double>();
    Eigen::Vector3d d=(b-a).cast<double>(),q=(a-t[0]).cast<double>();
    Eigen::Vector3d h=d.cross(f); double det=e.dot(h);
    if(std::abs(det)<1e-16)return false;
    double u=q.dot(h)/det,v=d.dot(q.cross(e))/det,s=f.dot(q.cross(e))/det;
    if(u<=1e-8||v<=1e-8||u+v>=1-1e-8||s<=1e-8||s>=1-1e-8)return false;
    hitX=a.x()+Real(s)*d.x();return true;
  }
 public:
  // Set before initialize(). Both false: the original 16 behaviour.
  std::function<void(const FaceContactGpuInput&,std::vector<FaceContactGpuInput::F4>&)> gpuKernel;
  bool verifyGpu=false;
  double maxGpuPushError=0,maxGpuFractionError=0;
  size_t gpuDispatches=0,gpuNonfinite=0,gpuClipDecisionMismatch=0;
  Real maxPushMeters=0; // per vertex per push pass, including initialization
  bool parallelKernels=false;   // 16-2, 16-1-7, 16-1-8, 17, 17-1
  bool slideClip=false;         // 16-1-6, 16-3, 17, 17-1: a limited vertex keeps the part of its move along the plane
  bool disableMotionLimit=false; // 16-1-9: retain push, skip whole-motion clipping
  void report(PBD::ParticleData& pd,int frame) {
    if(tree.empty())return;
    int crossed=0,toe=0;Real footTip=tree[0].box.min().x(),sockTip=std::numeric_limits<Real>::max();
    for(auto& f:cloth){
      Tri t;Box box;for(int k=0;k<3;++k){t[k]=pd.getPosition(f.id[k]);box.extend(t[k]);sockTip=std::min(sockTip,t[k].x());}
      if(!f.region.contains(box)){f.region=box;f.nearby.clear();query(0,f);}
      bool any=false,front=false;
      for(int j:f.nearby){const auto& o=obstacle[j];if(!box.intersects(o.box))continue;
        for(int k=0;k<3;++k){Real x;
          if(pierces(t[k],t[(k+1)%3],o.p,x)){any=true;front|=x<footTip+Real(.05);}
          if(pierces(o.p[k],o.p[(k+1)%3],t,x)){any=true;front|=x<footTip+Real(.05);}
        }
      }
      crossed+=any;toe+=front;
    }
    std::cout<<"FACE16,"<<frame<<","<<crossed<<","<<toe<<","<<std::max(Real(0),sockTip-footTip)*1000<<std::endl;
  }
  void addObstacle(const V& a,const V& b,const V& c) {
    V n=(b-a).cross(c-a); if(n.squaredNorm()<1e-20f)return;
    Obstacle o{{a,b,c},n.normalized(),Box()};o.box.extend(a);o.box.extend(b);o.box.extend(c);obstacle.push_back(o);
  }
  void addCloth(const Eigen::Vector3i& ids){cloth.push_back({ids,Box(),{}});}
  void initialize(PBD::ParticleData& pd) {
    if(obstacle.empty())return;
    order.resize(obstacle.size());std::iota(order.begin(),order.end(),0);build(0,int(order.size()));
    old.resize(pd.size());fraction.resize(pd.size());limitNormal.assign(pd.size(),V::Zero());
    cornerPush.assign(cloth.size()*3,V::Zero());cornerNormal.assign(cloth.size()*3,V::Zero());cornerFraction.assign(cloth.size()*3,Real(1));
    vertexStart.assign(pd.size()+1,0);
    for(const auto& f:cloth)for(int k=0;k<3;++k)++vertexStart[f.id[k]+1];
    for(unsigned i=0;i<pd.size();++i)vertexStart[i+1]+=vertexStart[i];
    vertexCorner.resize(cloth.size()*3);std::vector<int> next(vertexStart.begin(),vertexStart.end()-1);
    for(size_t fi=0;fi<cloth.size();++fi)for(int k=0;k<3;++k)vertexCorner[next[cloth[fi].id[k]]++]=int(3*fi+k);
    for(unsigned i=0;i<pd.size();++i)old[i]=pd.getPosition(i);
    for(int k=0;k<5;++k){push(pd);for(unsigned i=0;i<pd.size();++i)old[i]=pd.getPosition(i);}
  }
  void limitMotion(PBD::ParticleData& pd) {
    if(tree.empty())return;
    push(pd);
    if(disableMotionLimit){
      // The next swept query must start from this accepted, pushed position.
      for(unsigned i=0;i<pd.size();++i)old[i]=pd.getPosition(i);
      return;
    }
    if(parallelKernels){kernelFaces(pd,true);kernelVertices(pd,true);}
    else{std::fill(fraction.begin(),fraction.end(),Real(1));pass(pd,true);}
    for(unsigned i=0;i<pd.size();++i) {
      auto& x=pd.getPosition(i);
      if(fraction[i]<1){
        if(slideClip){
          const V move=x-old[i], normalPart=move.dot(limitNormal[i])*limitNormal[i];
          x=old[i]+(move-normalPart)+fraction[i]*normalPart;
        }else x=old[i]+fraction[i]*(x-old[i]);
      }
      old[i]=x;
    }
  }
};
