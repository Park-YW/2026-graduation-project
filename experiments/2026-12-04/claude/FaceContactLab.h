#pragma once
// Experimental copy of MADYPG/src/mesh/SweptFaceContact.h (2026-12-04, Claude).
// The production header is not modified. Every difference is behind an option;
// with the default options the arithmetic is the same as the production class.
#include <Simulation/SimulationModel.h>
#include <algorithm>
#include <array>
#include <chrono>
#include <numeric>
#include <ostream>
#include <fstream>
#include <string>

class FaceContactLab {
 public:
  // ---- options -----------------------------------------------------------
  bool sortNearby = false;   // deterministic obstacle order (std::nth_element differs per compiler)
  int  solver     = 0;       // 0: in-place sequential pushes (production). 1: data-parallel (two kernels),
                             //    obstacles of one face applied one after another. 2: data-parallel, every
                             //    obstacle judged against the same input, largest push kept per corner
  int  combine    = 0;       // solver 1 only. 0: average of non-zero corner pushes, 1: largest push
  int  sweeps     = 1;       // solver 1 only. number of push sweeps per call
  int  clip       = 0;       // 0: cancel whole motion (production). 1: slide (keep tangential part)
                             // 2: slide, then production clip as a safety pass. 3: no clip at all
  // ---- instrumentation ---------------------------------------------------
  struct Counters { long calls=0, boxPairs=0, satTests=0, contacts=0, pushes=0, clips=0, zeros=0, requeries=0; double ms=0; };
  Counters count;
  int frame=0, iteration=0;
  std::ostream* events=nullptr; int eventFrom=0, eventTo=-1;
  std::vector<int> zeroHits;           // per vertex: number of fraction==0 in the current frame
  void beginFrame(unsigned n){zeroHits.assign(n,0);}
  // solver 1 only: write the inputs and outputs of both face kernels of one call as raw float32
  std::string dumpDir; int dumpFrame=-1, dumpIteration=-1;
 private:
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
  std::vector<V> old, limitNormal;
  std::vector<Real> fraction;
  // data-parallel buffers: one slot per face corner, gathered per vertex
  std::vector<V> cornerPush; std::vector<Real> cornerFraction; std::vector<V> cornerNormal;
  std::vector<int> vertexStart, vertexCorner;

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
    if(best<0) plane={o.n,high(o.p,o.n)};
    return true;
  }
  void refresh(Face& f,const Box& bounds,long& requeries) {
    if(f.region.isEmpty() || !f.region.contains(bounds)){
      f.region=bounds; f.region.min().array()-=Real(.004);f.region.max().array()+=Real(.004);
      f.nearby.clear();query(0,f); if(sortNearby)std::sort(f.nearby.begin(),f.nearby.end()); ++requeries;
    }
  }
  // Production order: faces one after another, positions overwritten immediately.
  void pass(PBD::ParticleData& pd,bool clipPass) {
    for(auto& f:cloth) {
      Tri a,b;Box bounds;
      for(int k=0;k<3;++k){a[k]=old[f.id[k]];b[k]=pd.getPosition(f.id[k]);bounds.extend(a[k]);bounds.extend(b[k]);}
      bounds.min().array()-=skin;bounds.max().array()+=skin;
      refresh(f,bounds,count.requeries);
      for(int j:f.nearby){
        const auto& o=obstacle[j];if(!o.box.intersects(bounds))continue;
        ++count.boxPairs;++count.satTests;
        Plane plane;if(!needsContact(a,b,o,plane))continue;
        ++count.contacts;
        for(int k=0;k<3;++k){
          int id=f.id[k]; if(pd.getInvMass(id)==0)continue;
          Real end=plane.n.dot(b[k])-plane.level;
          if(end>=skin)continue;
          if(clipPass){
            Real start=plane.n.dot(a[k])-plane.level;
            if(start>0 && end<start) {
              Real candidate=std::clamp((start-skin*.9f)/(start-end),Real(0),Real(1));
              if(events && frame>=eventFrom && frame<=eventTo && candidate<fraction[id])
                *events<<frame<<","<<iteration<<","<<id<<","<<int(&f-cloth.data())<<","<<j<<","<<start*1000<<","<<end*1000<<","<<candidate<<","<<(b[k]-a[k]).norm()*1000<<"\n";
              if(candidate<fraction[id]){fraction[id]=candidate;limitNormal[id]=plane.n;}
            }
          }else{
            ++count.pushes;
            b[k]+=(skin-end)*plane.n; pd.getPosition(id)=b[k];
            bounds.extend(b[k]);
          }
        }
      }
    }
  }
  // Data-parallel form. Kernel 1 runs once per cloth face and only writes its own
  // three corner slots. Kernel 2 runs once per vertex and only reads corner slots.
  // No thread reads a value another thread writes, so the result does not depend
  // on the order or on the number of threads. This is the structure a GPU needs.
  void kernelFaces(const PBD::ParticleData& pd,bool clipPass) {
    const int n=int(cloth.size()); long boxPairs=0,contacts=0,pushes=0,requeries=0;
    #pragma omp parallel for schedule(static) reduction(+:boxPairs,contacts,pushes,requeries)
    for(int fi=0;fi<n;++fi) {
      Face& f=cloth[fi];
      Tri a,b,b0;Box bounds;
      for(int k=0;k<3;++k){a[k]=old[f.id[k]];b[k]=pd.getPosition(f.id[k]);bounds.extend(a[k]);bounds.extend(b[k]);
        cornerPush[3*fi+k]=V::Zero();cornerFraction[3*fi+k]=1;}
      b0=b;
      bounds.min().array()-=skin;bounds.max().array()+=skin;
      refresh(f,bounds,requeries);
      for(int j:f.nearby){
        const auto& o=obstacle[j];if(!o.box.intersects(bounds))continue;
        ++boxPairs;
        Plane plane;if(!needsContact(a,b,o,plane))continue;
        ++contacts;
        for(int k=0;k<3;++k){
          int id=f.id[k]; if(pd.getInvMass(id)==0)continue;
          Real end=plane.n.dot(b[k])-plane.level;
          if(end>=skin)continue;
          if(clipPass){
            Real start=plane.n.dot(a[k])-plane.level;
            if(start>0 && end<start){
              Real candidate=std::clamp((start-skin*.9f)/(start-end),Real(0),Real(1));
              if(candidate<cornerFraction[3*fi+k]){cornerFraction[3*fi+k]=candidate;cornerNormal[3*fi+k]=plane.n;}
            }
          }else if(solver==2){ ++pushes; V d=(skin-end)*plane.n; if(d.squaredNorm()>cornerPush[3*fi+k].squaredNorm())cornerPush[3*fi+k]=d; }
          else{ ++pushes; b[k]+=(skin-end)*plane.n; bounds.extend(b[k]); }
        }
      }
      if(!clipPass&&solver!=2)for(int k=0;k<3;++k)cornerPush[3*fi+k]=b[k]-b0[k];
    }
    count.boxPairs+=boxPairs;count.satTests+=boxPairs;count.contacts+=contacts;count.pushes+=pushes;count.requeries+=requeries;
  }
  void kernelVertices(PBD::ParticleData& pd,bool clipPass) {
    const int n=int(pd.size());
    #pragma omp parallel for schedule(static)
    for(int i=0;i<n;++i){
      if(clipPass){
        Real best=1;V nrm=V::Zero();
        for(int c=vertexStart[i];c<vertexStart[i+1];++c){int s=vertexCorner[c];if(cornerFraction[s]<best){best=cornerFraction[s];nrm=cornerNormal[s];}}
        fraction[i]=best;limitNormal[i]=nrm;
      }else{
        V sum=V::Zero(),largest=V::Zero();int used=0;
        for(int c=vertexStart[i];c<vertexStart[i+1];++c){const V& d=cornerPush[vertexCorner[c]];
          if(d.squaredNorm()>0){sum+=d;++used;if(d.squaredNorm()>largest.squaredNorm())largest=d;}}
        if(used)pd.getPosition(i)+=combine==1?largest:V(sum/Real(used));
      }
    }
  }
  void applyClip(PBD::ParticleData& pd,bool slide) {
    for(unsigned i=0;i<pd.size();++i) {
      auto& x=pd.getPosition(i);
      if(fraction[i]<1){
        ++count.clips; if(fraction[i]==0){++count.zeros;if(i<zeroHits.size())++zeroHits[i];}
        V m=x-old[i];
        if(slide){ V normalPart=m.dot(limitNormal[i])*limitNormal[i]; x=old[i]+(m-normalPart)+fraction[i]*normalPart; }
        else x=old[i]+fraction[i]*m;
      }
    }
  }
  static bool pierces(const V& a,const V& b,const Tri& t) {
    Eigen::Vector3d e=(t[1]-t[0]).cast<double>(),f=(t[2]-t[0]).cast<double>();
    Eigen::Vector3d d=(b-a).cast<double>(),q=(a-t[0]).cast<double>();
    Eigen::Vector3d h=d.cross(f); double det=e.dot(h);
    if(std::abs(det)<1e-16)return false;
    double u=q.dot(h)/det,v=d.dot(q.cross(e))/det,s=f.dot(q.cross(e))/det;
    return !(u<=1e-8||v<=1e-8||u+v>=1-1e-8||s<=1e-8||s>=1-1e-8);
  }
 public:
  bool ready() const {return !tree.empty();}
  // Number of cloth faces whose edges pierce a foot triangle or vice versa (same test as report()).
  int crossedFaces(PBD::ParticleData& pd,std::vector<int>* list=nullptr) {
    int crossed=0;long dummy=0;
    for(auto& f:cloth){
      Tri t;Box box;for(int k=0;k<3;++k){t[k]=pd.getPosition(f.id[k]);box.extend(t[k]);}
      Box grown=box;grown.min().array()-=skin;grown.max().array()+=skin;refresh(f,grown,dummy);
      bool any=false;
      for(int j:f.nearby){const auto& o=obstacle[j];if(!box.intersects(o.box))continue;
        for(int k=0;k<3&&!any;++k) any=pierces(t[k],t[(k+1)%3],o.p)||pierces(o.p[k],o.p[(k+1)%3],t);
        if(any)break;
      }
      crossed+=any; if(any&&list)list->push_back(int(&f-cloth.data()));
    }
    return crossed;
  }
  void addObstacle(const V& a,const V& b,const V& c) {
    V n=(b-a).cross(c-a); if(n.squaredNorm()<1e-20f)return;
    Obstacle o{{a,b,c},n.normalized(),Box()};o.box.extend(a);o.box.extend(b);o.box.extend(c);obstacle.push_back(o);
  }
  void addCloth(const Eigen::Vector3i& ids){cloth.push_back({ids,Box(),{}});}
  void prepare(PBD::ParticleData& pd) {   // tree and buffers only, positions untouched
    if(obstacle.empty()||!tree.empty())return;
    order.resize(obstacle.size());std::iota(order.begin(),order.end(),0);build(0,int(order.size()));
    old.resize(pd.size());fraction.assign(pd.size(),1);limitNormal.assign(pd.size(),V::Zero());
    cornerPush.assign(cloth.size()*3,V::Zero());cornerFraction.assign(cloth.size()*3,1);cornerNormal.assign(cloth.size()*3,V::Zero());
    vertexStart.assign(pd.size()+1,0);
    for(auto& f:cloth)for(int k=0;k<3;++k)++vertexStart[f.id[k]+1];
    for(unsigned i=0;i<pd.size();++i)vertexStart[i+1]+=vertexStart[i];
    vertexCorner.resize(cloth.size()*3);std::vector<int> fill(vertexStart.begin(),vertexStart.end()-1);
    for(size_t fi=0;fi<cloth.size();++fi)for(int k=0;k<3;++k)vertexCorner[fill[cloth[fi].id[k]]++]=int(3*fi+k);
    for(unsigned i=0;i<pd.size();++i)old[i]=pd.getPosition(i);
  }
  void push(PBD::ParticleData& pd){
    if(solver==0)pass(pd,false);
    else for(int s=0;s<sweeps;++s){kernelFaces(pd,false);kernelVertices(pd,false);}
  }
  void measure(PBD::ParticleData& pd){
    if(solver==0){std::fill(fraction.begin(),fraction.end(),Real(1));pass(pd,true);}
    else{kernelFaces(pd,true);kernelVertices(pd,true);}
  }
  void initialize(PBD::ParticleData& pd) {
    prepare(pd);
    for(int k=0;k<5;++k){push(pd);for(unsigned i=0;i<pd.size();++i)old[i]=pd.getPosition(i);}
  }
  template<class T> static void raw(const std::string& file,const std::vector<T>& v){
    std::ofstream o(file,std::ios::binary);o.write(reinterpret_cast<const char*>(v.data()),std::streamsize(v.size()*sizeof(T)));}
  void dumpCall(PBD::ParticleData& pd){
    std::vector<V> cur(pd.size());for(unsigned i=0;i<pd.size();++i)cur[i]=pd.getPosition(i);
    raw(dumpDir+"/old.f32",old);raw(dumpDir+"/cur.f32",cur);
    kernelFaces(pd,false);raw(dumpDir+"/corner_push.f32",cornerPush);
    kernelVertices(pd,false);
    for(unsigned i=0;i<pd.size();++i)cur[i]=pd.getPosition(i);raw(dumpDir+"/pushed.f32",cur);
    kernelFaces(pd,true);raw(dumpDir+"/corner_fraction.f32",cornerFraction);
    for(unsigned i=0;i<pd.size();++i)pd.getPosition(i)=V(0,0,0);   // restored below
    std::ifstream in(dumpDir+"/cur.f32",std::ios::binary);std::vector<V> back(pd.size());
    in.read(reinterpret_cast<char*>(back.data()),std::streamsize(back.size()*sizeof(V)));
    for(unsigned i=0;i<pd.size();++i)pd.getPosition(i)=back[i];
  }
  void limitMotion(PBD::ParticleData& pd) {
    if(tree.empty())return;
    if(solver>=1&&frame==dumpFrame&&iteration==dumpIteration&&!dumpDir.empty()){Counters keep=count;dumpCall(pd);count=keep;}
    auto t0=std::chrono::steady_clock::now(); ++count.calls;
    push(pd);
    if(clip!=3){
      measure(pd);
      applyClip(pd,clip==1||clip==2);
      if(clip==2){measure(pd);applyClip(pd,false);}
    }
    for(unsigned i=0;i<pd.size();++i)old[i]=pd.getPosition(i);
    count.ms+=std::chrono::duration<double,std::milli>(std::chrono::steady_clock::now()-t0).count();
  }
};
