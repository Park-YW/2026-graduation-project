#include <iostream>
#include <iomanip>
#include <chrono>
#include <fstream>
#include "mesh/SweptFaceContact.h"
using V=Vector3r;
static Real boxSdf(const V& p){V q=p.cwiseAbs()-V::Constant(.5f);return q.cwiseMax(0).norm()+std::min(q.maxCoeff(),Real(0));}
int main(int argc,char**argv){
  if(argc!=2)return 2;
  std::ofstream csv(argv[1]);csv<<std::setprecision(10)<<"case,vertex,initial_x,initial_y,initial_z,proposed_x,proposed_y,proposed_z,vertex_sdf,face_x,face_y,face_z\n";
  V corners[8];for(int i=0;i<8;i++)corners[i]=V((i&1)?.5f:-.5f,(i&2)?.5f:-.5f,(i&4)?.5f:-.5f);
  int faces[12][3]={{0,2,3},{0,3,1},{4,5,7},{4,7,6},{0,1,5},{0,5,4},{2,6,7},{2,7,3},{0,4,6},{0,6,2},{1,3,7},{1,7,5}};
  // All endpoints are outside a CLOSED box, but the proposed triangle crosses it.
  V proposed[3]={V(-2,0,.8f),V(2,0,.8f),V(0,0,-.8f)};
  PBD::ParticleData pd;for(auto p:proposed){pd.addVertex(p+V(0,0,2));pd.setMass(pd.size()-1,1);}
  SweptFaceContact c;for(auto&f:faces)c.addObstacle(corners[f[0]],corners[f[1]],corners[f[2]]);c.addCloth(Eigen::Vector3i(0,1,2));c.initialize(pd);
  V initial[3];for(int i=0;i<3;i++){initial[i]=pd.getPosition(i);pd.getPosition(i)=proposed[i];}
  c.limitMotion(pd);
  Real maxMove=0;bool verticesOutside=true;
  for(int i=0;i<3;i++){verticesOutside&=boxSdf(proposed[i])>0;maxMove=std::max(maxMove,(pd.getPosition(i)-proposed[i]).norm());csv<<"face_crossing,"<<i;for(int k=0;k<3;k++)csv<<","<<initial[i][k];for(int k=0;k<3;k++)csv<<","<<proposed[i][k];csv<<","<<boxSdf(proposed[i]);for(int k=0;k<3;k++)csv<<","<<pd.getPosition(i)[k];csv<<"\n";}
  // Independent geometric witness: (0,0,0) is inside the proposed triangle and box.
  // It has barycentric coordinates (0.25,0.25,0.5), so vertex-only SDF misses it.
  const V witness=.25f*proposed[0]+.25f*proposed[1]+.5f*proposed[2];
  bool witnessInside=boxSdf(witness)<0;
  std::cout<<"vertices_outside="<<verticesOutside<<" interior_witness_sdf="<<boxSdf(witness)<<" max_correction="<<maxMove<<"\n";
  c.report(pd,1);
  // Far-separated motion must remain unmodified.
  PBD::ParticleData far;for(auto p:proposed){far.addVertex(p+V(0,0,5));far.setMass(far.size()-1,1);}
  SweptFaceContact clear;for(auto&f:faces)clear.addObstacle(corners[f[0]],corners[f[1]],corners[f[2]]);clear.addCloth(Eigen::Vector3i(0,1,2));clear.initialize(far);
  for(int i=0;i<3;i++)far.getPosition(i)+=V(.1f,0,0);
  V expected[3];for(int i=0;i<3;i++)expected[i]=far.getPosition(i);clear.limitMotion(far);
  Real farError=0;for(int i=0;i<3;i++)farError=std::max(farError,(far.getPosition(i)-expected[i]).norm());
  std::cout<<"far_separated_max_error="<<farError<<"\n";
  return verticesOutside&&witnessInside&&maxMove>0&&farError<1e-6?0:1;
}
