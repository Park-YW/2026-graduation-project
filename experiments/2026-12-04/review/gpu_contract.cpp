#include "mesh/SweptFaceContact.h"
#include <iostream>
#include <stdexcept>
int main(){
 try{
  auto backend=std::make_shared<FaceContactGpu>();
  PBD::ParticleData a,b;
  const Vector3r points[]={Vector3r(-.02f,-.02f,.0001f),Vector3r(.02f,-.02f,.001f),Vector3r(0,.02f,.001f),Vector3r(.03f,.02f,.001f)};
  for(auto p:points){a.addVertex(p);b.addVertex(p);}
  for(int i=0;i<4;++i){a.setMass(i,i?1.f:0.f);b.setMass(i,i?1.f:0.f);}
  SweptFaceContact cpu,gpu;
  for(auto* c:{&cpu,&gpu}){
   c->parallelKernels=true;
   c->addObstacle(Vector3r(-1,-1,0),Vector3r(1,-1,0),Vector3r(0,1,0));
   c->addCloth(Eigen::Vector3i(0,1,2));c->addCloth(Eigen::Vector3i(1,3,2));
  }
  gpu.gpuKernel=[backend](const FaceContactGpuInput& in,std::vector<FaceContactGpuInput::F4>& out){backend->run(in,out);};gpu.verifyGpu=true;
  cpu.initialize(a);gpu.initialize(b);
  for(int k=0;k<8;++k){for(int i=1;i<4;++i){a.getPosition(i).z()-=.001f;b.getPosition(i).z()-=.001f;}cpu.limitMotion(a);gpu.limitMotion(b);}
  double error=0;for(int i=0;i<4;++i)error=std::max(error,double((a.getPosition(i)-b.getPosition(i)).norm()));
  if((b.getPosition(0)-points[0]).norm()!=0||error>1e-6||gpu.gpuNonfinite||gpu.maxGpuFractionError>1e-3||gpu.maxGpuPushError>1e-6)throw std::runtime_error("GPU contract mismatch");
  std::cout<<"PASS fixed vertex, shared corners, push/clip; max_position_error="<<error<<",dispatches="<<gpu.gpuDispatches<<std::endl;return 0;
 }catch(const std::exception& e){std::cerr<<e.what()<<std::endl;return 1;}
}
