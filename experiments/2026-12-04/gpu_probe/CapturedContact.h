#pragma once
#include <Simulation/SimulationModel.h>
#include <algorithm>
#include <array>
#include <numeric>
#include <ostream>

// Static foot against moving cloth. A separating plane shared by the old
// and proposed triangle certifies separation throughout linear interpolation.
class SweptFaceContact {
 public:
  int frame=0, iteration=0, variant=0;
  std::ostream* events=nullptr;
  std::ostream* capture=nullptr;
  struct Stats {int projections=0, clips=0, zeros=0; double pushed=0, removed=0; float minFraction=1; int owner=-1, obstacleId=-1;};
  std::vector<Stats> stats;
  void resetStats(unsigned n){stats.assign(n,Stats{});}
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
  std::vector<V> old;
  std::vector<Real> fraction;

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
        Plane plane;bool needed=needsContact(a,b,o,plane);
        if(capture && (frame==35 || frame==100 || frame==500)) {
          float record[45]={};int at=0;
          for(const Tri* t : std::array<const Tri*,3>{&a,&b,&o.p})for(int k=0;k<3;k++){for(int c=0;c<3;c++)record[at++]=(*t)[k][c];record[at++]=0;}
          for(int c=0;c<3;c++)record[36+c]=o.n[c];record[40]=needed?1.f:0.f;
          if(needed){for(int c=0;c<3;c++)record[41+c]=plane.n[c];record[44]=plane.level;}
          capture->write(reinterpret_cast<const char*>(record),sizeof(record));
        }
        if(!needed)continue;
        for(int k=0;k<3;++k){
          int id=f.id[k]; if(pd.getInvMass(id)==0)continue;
          Real end=plane.n.dot(b[k])-plane.level;
          if(end>=skin)continue;
          if(clip){
            Real start=plane.n.dot(a[k])-plane.level;
            if(start>0 && end<start) {
              Real candidate=std::clamp((start-skin*.9f)/(start-end),Real(0),Real(1));
              if(candidate<fraction[id] && events && frame<=344) *events<<frame<<","<<iteration<<","<<id<<","<<int(&f-cloth.data())<<","<<j<<","<<start*1000<<","<<end*1000<<","<<candidate<<","<<(b[k]-a[k]).norm()*1000<<"\n";
              if(candidate<fraction[id] && stats.size()==pd.size()) {stats[id].owner=int(&f-cloth.data());stats[id].obstacleId=j;}
              fraction[id]=std::min(fraction[id],candidate);
            }
          }else{
            if(stats.size()==pd.size()){stats[id].projections++;stats[id].pushed+=double(skin-end);}
            b[k]+=(skin-end)*plane.n; pd.getPosition(id)=b[k];
            bounds.extend(b[k]);
          }
        }
      }
    }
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
  static void evaluateRecord(const float* r,float* out) {
    Tri a,b;Obstacle o;for(int k=0;k<3;k++)for(int c=0;c<3;c++){a[k][c]=r[k*4+c];b[k][c]=r[12+k*4+c];o.p[k][c]=r[24+k*4+c];}
    o.n=V(r[36],r[37],r[38]);Plane plane;bool needed=needsContact(a,b,o,plane);out[0]=needed?1.f:0.f;
    for(int c=1;c<5;c++)out[c]=0;
    if(needed){for(int c=0;c<3;c++)out[1+c]=plane.n[c];out[4]=plane.level;}
  }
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
    old.resize(pd.size());fraction.resize(pd.size());
    for(unsigned i=0;i<pd.size();++i)old[i]=pd.getPosition(i);
    for(int k=0;k<5;++k){pass(pd,false);for(unsigned i=0;i<pd.size();++i)old[i]=pd.getPosition(i);}
  }
  void limitMotion(PBD::ParticleData& pd) {
    if(tree.empty())return;
    pass(pd,false);std::fill(fraction.begin(),fraction.end(),Real(1));pass(pd,true);
    for(unsigned i=0;i<pd.size();++i) {
      auto& x=pd.getPosition(i);
      if(fraction[i]<1){
        if(stats.size()==pd.size()){stats[i].clips++;stats[i].zeros+=fraction[i]==0;stats[i].minFraction=std::min(stats[i].minFraction,float(fraction[i]));stats[i].removed+=double((Real(1)-fraction[i])*(x-old[i]).norm());}
        if(variant!=1 && !(variant==2 && frame>=500 && i==9))x=old[i]+fraction[i]*(x-old[i]);
      }
      old[i]=x;
    }
  }
};
