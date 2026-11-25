#pragma once
#include <Simulation/CubicSDFCollisionDetection.h>
#include <chrono>
#include <cstdlib>
#include <fstream>
#include <iomanip>
#include <limits>
namespace orderstudy {
using Grid=PBD::CubicSDFCollisionDetection::Grid;
inline bool project(const Grid& grid,Eigen::Vector3d& x,double d,double margin){
 if(d>=margin)return false;
 const auto orig=x;
 for(int it=0;it<12&&d<margin;++it){
  Eigen::Vector3d g;grid.interpolate(0,x,&g);
  if(!g.allFinite()||g.squaredNorm()<1e-12)break;
  Eigen::Vector3d step=(margin+2e-6-d)*g/g.squaredNorm();
  bool improved=false;
  for(int half=0;half<9;++half){
   Eigen::Vector3d trial=(x+step).cast<float>().cast<double>();
   double nd=grid.interpolate(0,trial);
   if(nd<1e100&&nd>d){x=trial;d=nd;improved=true;break;}
   step*=.5;
  }
  if(!improved)break;
 }
 if(d<margin){
  double best=1e100;auto target=x;
  for(int axis=0;axis<3;++axis)for(int sign:{-1,1}){
   Eigen::Vector3d dir=Eigen::Vector3d::Unit(axis)*sign;
   for(double radius=.00025;radius<=.064;radius*=2){
    if(radius>=best)break;
    double nd=grid.interpolate(0,x+radius*dir);
    if(nd<margin+2e-6||nd>=1e100)continue;
    double lo=0,hi=radius;
    for(int j=0;j<16;++j){double mid=(lo+hi)/2;double val=grid.interpolate(0,x+mid*dir);if(val>=margin+2e-6&&val<1e100)hi=mid;else lo=mid;}
    best=hi;target=x+hi*dir;break;
   }
  }
  x=target.cast<float>().cast<double>();
 }
 return (x-orig).squaredNorm()>0;
}
}
