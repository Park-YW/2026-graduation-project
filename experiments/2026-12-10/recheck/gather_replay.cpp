// CPU physics-only replay used for the 2026-12-04 studies (Claude).
// Same model construction as experiments/2026-12-04/snag/replay.cpp and
// PBDSimulation; the contact class is the experimental FaceContactLab.
//
//   lab DATA OUT FORK HORIZON [key=value ...]
//     mode=orig|face|sdf     contact inside the projection hook (default face)
//     period=N               run at iterations N,2N,...   (0: never periodically)
//     hook0=0|1              also right after the prediction (iteration 0)
//     last=0|1               also after the final iteration
//     solver=0|1 combine=0|1 sweeps=N clip=0|1|2|3 sort=0|1   see FaceContactLab.h
//     threads=N              OpenMP threads (default 1)
//     save=0|1               write positions/sdf for every frame (default 1)
//     diag=0|1               per-frame crossing/SDF diagnostics (default 1)
//     events=A-B             clip events for frames A..B
//     prod=NAME              use the production SweptFaceContact with sequence NAME (16, 16-1, 16-2, 16-1-1 ...)
//                            instead of FaceContactLab; period/hook0/last/solver/clip are then ignored
//     dump=FRAME:ITER        solver=1 only: raw kernel inputs/outputs of that call into OUT/dump
#include <omp.h>
#include "../../2026-12-04/claude/FaceContactLab.h"
#include "ProfiledFaceContact.h"
using SweptFaceContact=ProfiledFaceContact;
#include "mesh/FaceContactSchedule.h"
#include <Simulation/Simulation.h>
#include <Simulation/SimulationModel.h>
#include <Simulation/TimeStepController.h>
#include <Simulation/TimeManager.h>
#include <Simulation/CubicSDFCollisionDetection.h>
#include <Discregrid/All>
#include "mesh/PBDConstraints.h"
#include "dependencies/cnpy/cnpy.h"
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <map>
#include <Utils/Timing.h>
INIT_LOGGING
INIT_TIMING
using namespace PBD;
namespace fs=std::filesystem;
template<class T> std::vector<T> arr(const std::string& file) {
 auto a=cnpy::npy_load(file); const T* p=a.data<T>();return {p,p+a.num_vals};
}
int main(int argc,char** argv) {
 if(argc<5){std::cerr<<"lab DATA OUT FORK HORIZON [key=value ...]\n";return 2;}
 const std::string data=argv[1],out=argv[2];fs::create_directories(out);
 const int forkFrame=std::stoi(argv[3]),horizon=std::stoi(argv[4]);
 std::map<std::string,std::string> opt;
 for(int i=5;i<argc;++i){std::string s=argv[i];auto p=s.find('=');if(p!=std::string::npos)opt[s.substr(0,p)]=s.substr(p+1);}
 auto geti=[&](const char* k,int d){return opt.count(k)?std::stoi(opt[k]):d;};
 const std::string mode=opt.count("mode")?opt["mode"]:"face";
 const int period=geti("period",1),hook0=geti("hook0",1),last=geti("last",0),threads=geti("threads",1);
 const bool saveAll=geti("save",1),diag=geti("diag",1);
 omp_set_dynamic(0);omp_set_num_threads(threads);

 const std::string input=data+"/snapshot_000001/";
 auto x=arr<float>(input+"mesh_position.npy"), uv=arr<float>(input+"mesh_uv.npy");
 auto faces=arr<unsigned>(input+"mesh_faces.npy"),uf=arr<unsigned>(data+"/mesh_uv_faces.npy");
 auto masses=arr<double>(input+"particle_mass.npy"),vel=arr<double>(input+"particle_velocity.npy");
 auto selected=arr<unsigned>(input+"force_vertices.npy");
 SimulationModel model;model.init();Simulation::getCurrent()->setModel(&model);
 auto* ts=Simulation::getCurrent()->getTimeStep();
 const Real h=0.001f;TimeManager::getCurrent()->setTimeStepSize(h);
 std::vector<Vector3r> points(x.size()/3);
 for(size_t i=0;i<points.size();++i)points[i]=Vector3r(x[3*i],x[3*i+1],x[3*i+2]);
 TriangleModel::ParticleMesh::UVs uvs;for(size_t i=0;i<uv.size();i+=2)uvs.push_back(Vector2r(uv[i],uv[i+1]));
 model.addTriangleModel(points.size(),faces.size()/3,points.data(),faces.data(),uf,uvs);
 auto& pd=model.getParticles();
 for(unsigned i=0;i<pd.size();++i){pd.setMass(i,Real(masses[i]));pd.getVelocity(i)=Vector3r(vel[3*i],vel[3*i+1],vel[3*i+2]);}
 for(size_t i=0;i<uf.size();i+=3){auto* c=new UVStrainTriangleConstraint();
  bool ok=c->initConstraint(model,uvs[uf[i]],uvs[uf[i+1]],uvs[uf[i+2]]);
  for(int k=0;k<3;++k)c->m_bodies[k]=faces[i+k];
  if(ok)model.getConstraints().push_back(c);else delete c;
 }
 auto& mesh=model.getTriangleModels()[0]->getParticleMesh();
 for(auto& e:mesh.getEdges())if(e.m_face[0]!=0xffffffff&&e.m_face[1]!=0xffffffff){
  int a=-1,b=-1;for(int j=0;j<3;++j){auto v=faces[3*e.m_face[0]+j];if(v!=e.m_vert[0]&&v!=e.m_vert[1]){a=v;break;}}
  for(int j=0;j<3;++j){auto v=faces[3*e.m_face[1]+j];if(v!=e.m_vert[0]&&v!=e.m_vert[1]){b=v;break;}}
  if(a>=0&&b>=0)model.addIsometricBendingConstraint(a,b,e.m_vert[0],e.m_vert[1]);
 }
 model.setValue<Real>(SimulationModel::CLOTH_STIFFNESS_XX,0.1f);
 model.setValue<Real>(SimulationModel::CLOTH_STIFFNESS_XY,0.1f);
 model.setValue<Real>(SimulationModel::CLOTH_STIFFNESS_YY,0.1f);
 model.setValue<Real>(SimulationModel::CLOTH_BENDING_STIFFNESS,0.05f);
 model.setContactStiffnessParticleRigidBody(3000.f);
 auto ox=arr<float>(data+"/obstacle_vertices.npy");auto of=arr<unsigned>(data+"/obstacle_faces.npy");
 Utilities::IndexedFaceMesh om;VertexData vd;om.initMesh(ox.size()/3,of.size()/3*2,of.size()/3);
 for(size_t i=0;i<ox.size();i+=3)vd.addVertex(Vector3r(ox[i],ox[i+1],ox[i+2]));
 for(size_t i=0;i<of.size();i+=3){int f[3]={int(of[i]),int(of[i+1]),int(of[i+2])};om.addFace(f);}
 om.buildNeighbors();om.updateNormals(vd,0);om.updateVertexNormals(vd);
 auto* rb=new RigidBody();model.getRigidBodies().push_back(rb);
 rb->initBody(1,Vector3r::Zero(),Quaternionr(1,0,0,0),vd,om,Vector3r::Ones());rb->setMass(0);
 auto grid=std::make_shared<CubicSDFCollisionDetection::Grid>(data+"/native/foot.cdf");
 auto sdf=[&](const Vector3r& p){return grid->interpolate(0,p.cast<double>());};
 CubicSDFCollisionDetection cd;cd.setTolerance(.005f);ts->setCollisionDetection(model,&cd);
 auto* vertices=rb->getGeometry().getVertexDataLocal().getVertices();
 cd.addCubicSDFCollisionObject(0,CollisionDetection::CollisionObject::RigidBodyCollisionObjectType,vertices->data(),vertices->size(),grid,Vector3r::Ones(),true,false);
 auto* tm=model.getTriangleModels()[0];tm->setFrictionCoeff(.1f);tm->setRestitutionCoeff(.05f);
 cd.addCollisionObjectWithoutGeometry(0,CollisionDetection::CollisionObject::TriangleModelCollisionObjectType,&pd.getPosition(0),pd.size(),true);
 const Real force=3.f;const unsigned total=25;
 Real gravity[3]={0,-25,0};Simulation::getCurrent()->setVecValue<Real>(Simulation::GRAVITATION,gravity);
 TimeManager::getCurrent()->setTime(0);ts->setValue<unsigned int>(TimeStepController::MAX_ITERATIONS,total);
 model.initConstraintGroups();
 auto forceStep=[&](){for(auto i:selected)pd.getVelocity(i)+=(1.f/selected.size())*pd.getInvMass(i)*h*Vector3r(force*3,force*.5f,0);};

 FaceContactLab contact;                      // physics
 const int prod=opt.count("prod")?physicsSequenceFromName(opt["prod"]):-1;
 SweptFaceContact production;bool productionReady=false;
 if(prod>=0){if(!isFaceContactSequence(prod)){std::cerr<<"prod must be a triangle contact sequence\n";return 2;}
  production.parallelKernels=faceContactMode(prod)->parallelKernels;production.slideClip=faceContactMode(prod)->slideClip;
  if(geti("gpu",0)){
    if(!production.parallelKernels){std::cerr<<"gpu requires a parallel contact mode";return 2;}
    auto gpu=std::make_shared<FaceContactGpu>();
    production.gpuKernel=[gpu](const FaceContactGpuInput& in,std::vector<FaceContactGpuInput::F4>& out){gpu->run(in,out);};
    production.verifyGpu=geti("verify_gpu",0)!=0;
  }
  for(size_t i=0;i<of.size();i+=3)production.addObstacle(Vector3r(ox[3*of[i]],ox[3*of[i]+1],ox[3*of[i]+2]),Vector3r(ox[3*of[i+1]],ox[3*of[i+1]+1],ox[3*of[i+1]+2]),Vector3r(ox[3*of[i+2]],ox[3*of[i+2]+1],ox[3*of[i+2]+2]));
  for(size_t i=0;i<faces.size();i+=3)production.addCloth(Eigen::Vector3i(faces[i],faces[i+1],faces[i+2]));}
 FaceContactLab observer;                     // diagnostics only, never moves a vertex
 contact.sortNearby=geti("sort",0);contact.solver=geti("solver",0);contact.combine=geti("combine",0);
 contact.sweeps=geti("sweeps",1);contact.clip=geti("clip",0);
 for(auto* c:{&contact,&observer}){
  for(size_t i=0;i<of.size();i+=3)c->addObstacle(Vector3r(ox[3*of[i]],ox[3*of[i]+1],ox[3*of[i]+2]),Vector3r(ox[3*of[i+1]],ox[3*of[i+1]+1],ox[3*of[i+1]+2]),Vector3r(ox[3*of[i+2]],ox[3*of[i+2]+1],ox[3*of[i+2]+2]));
  for(size_t i=0;i<faces.size();i+=3)c->addCloth(Eigen::Vector3i(faces[i],faces[i+1],faces[i+2]));
 }
 observer.prepare(pd);
 if(opt.count("dump")){auto s=opt["dump"];auto p=s.find(':');contact.dumpFrame=std::stoi(s.substr(0,p));contact.dumpIteration=std::stoi(s.substr(p+1));
  contact.dumpDir=out+"/dump";fs::create_directories(contact.dumpDir);}
 std::ofstream events;
 if(opt.count("events")){auto s=opt["events"];auto p=s.find('-');contact.eventFrom=std::stoi(s.substr(0,p));contact.eventTo=std::stoi(s.substr(p+1));
  events.open(out+"/clip_events.csv");events<<std::setprecision(12)<<"frame,iteration,vertex,cloth_face,obstacle_face,start_mm,end_mm,fraction,proposed_motion_mm\n";contact.events=&events;}
 auto scheduled=[&](unsigned it){
  if(it==0)return hook0!=0;
  if(last&&it==total)return true;
  return period>0&&it%unsigned(period)==0;
 };
 // Same arithmetic as PBDSimulation::applySequenceContact(1): move a vertex with a negative SDF to the surface.
 auto sdfProject=[&](){
  for(unsigned i=0;i<pd.size();++i){ if(pd.getInvMass(i)==0)continue; auto& pos=pd.getPosition(i);
   double d=grid->interpolate(0,pos.cast<double>()); if(d>=0)continue;
   for(int attempt=0;attempt<10;++attempt){Eigen::Vector3d g;d=grid->interpolate(0,pos.cast<double>(),&g);
    if(d>=0||!g.allFinite()||g.squaredNorm()<1e-12)break; pos+=((0-d+1e-6)*g/g.squaredNorm()).cast<Real>();}
  }
 };
 std::ofstream stats(out+"/frames.csv");
 stats<<std::setprecision(10)<<"frame,step_ms,hook_ms,calls,box_pairs,contacts,pushes,clips,zeros,requeries,min_sdf_mm,inside,invalid,crossed_faces,max_speed,frozen_vertices\n";
 std::vector<float> allPos;std::vector<double> allSdf;std::vector<int> savedFrames;
 std::vector<Vector3r> before(pd.size());
 auto record=[&](int frame,double stepMs){
  double minimum=1e100;int inside=0,invalid=0;Real speed=0;
  for(unsigned i=0;i<pd.size();i++){double d=sdf(pd.getPosition(i));if(!std::isfinite(d)||d>1e100)invalid++;else{minimum=std::min(minimum,d);inside+=d<0;}speed=std::max(speed,pd.getVelocity(i).norm());
   if(saveAll){for(int k=0;k<3;k++)allPos.push_back(pd.getPosition(i)[k]);allSdf.push_back(d);}}
  int frozen=0;for(unsigned i=0;i<pd.size();i++)frozen+=(pd.getPosition(i)-before[i]).squaredNorm()==0;
  int crossed=diag?observer.crossedFaces(pd):-1;
  auto& c=contact.count;
  stats<<frame<<","<<stepMs<<","<<c.ms<<","<<c.calls<<","<<c.boxPairs<<","<<c.contacts<<","<<c.pushes<<","<<c.clips<<","<<c.zeros<<","<<c.requeries<<","<<minimum*1000<<","<<inside<<","<<invalid<<","<<crossed<<","<<speed<<","<<frozen<<"\n";
  c=FaceContactLab::Counters{};
  if(saveAll)savedFrames.push_back(frame);
 };
 for(int frame=1;frame<=forkFrame;frame++){forceStep();ts->step(model);}
 for(unsigned i=0;i<pd.size();i++)before[i]=pd.getPosition(i);
 record(forkFrame,0);
 for(int frame=forkFrame+1;frame<=forkFrame+horizon;++frame){
  for(unsigned i=0;i<pd.size();i++)before[i]=pd.getPosition(i);
  contact.frame=frame;contact.beginFrame(pd.size());
  auto t0=std::chrono::steady_clock::now();
  forceStep();
  if(prod>=0){
   if(!productionReady){production.initialize(pd);productionReady=true;}
   static_cast<TimeStepController*>(ts)->stepWithProjectionHook(model,[&](unsigned it){
    if(!shouldRunFaceContact(prod,it,total))return;
    auto a=std::chrono::steady_clock::now();production.limitMotion(pd);
    contact.count.ms+=std::chrono::duration<double,std::milli>(std::chrono::steady_clock::now()-a).count();++contact.count.calls;});
  }
  else if(mode=="orig")ts->step(model);
  else{
   if(mode=="face"&&!contact.ready())contact.initialize(pd);
   static_cast<TimeStepController*>(ts)->stepWithProjectionHook(model,[&](unsigned it){
    if(!scheduled(it))return; contact.iteration=int(it);
    if(mode=="face")contact.limitMotion(pd);else sdfProject();});
  }
  double ms=std::chrono::duration<double,std::milli>(std::chrono::steady_clock::now()-t0).count();
  record(frame,ms);
 }
 if(saveAll){
  cnpy::npy_save(out+"/positions.npy",allPos.data(),{savedFrames.size(),size_t(pd.size()),3},"w");
  cnpy::npy_save(out+"/sdf.npy",allSdf.data(),{savedFrames.size(),size_t(pd.size())},"w");
  cnpy::npy_save(out+"/frames.npy",savedFrames.data(),{savedFrames.size()},"w");
 }
 std::ofstream check(out+"/gpu_check.csv");check<<std::setprecision(12)<<"dispatches,max_push_error_m,max_fraction_error,clip_decision_mismatches,nonfinite\n"<<production.gpuDispatches<<","<<production.maxGpuPushError<<","<<production.maxGpuFractionError<<","<<production.gpuClipDecisionMismatch<<","<<production.gpuNonfinite<<"\n";
 std::ofstream cfg(out+"/config.txt");for(int i=0;i<argc;++i)cfg<<argv[i]<<"\n";
 std::ofstream breakdown(out+"/breakdown.csv");breakdown<<"face_cpu_ms,vertex_gather_ms,steps\n"<<std::setprecision(12)<<production.faceCpuMs<<","<<production.vertexGatherMs<<","<<horizon<<"\n";
 return 0;
}
