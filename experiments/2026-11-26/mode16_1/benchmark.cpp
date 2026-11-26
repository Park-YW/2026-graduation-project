#include <chrono>
#include <omp.h>
#include "mesh/FaceContactSchedule.h"
#include <cassert>
#include "mesh/SweptFaceContact.h"
// CPU-only forensic replay. Uses the project's original constraint/contact kernels.
// No changes to the GUI executable or to its physics parameters.
#include <Simulation/Simulation.h>
#include <Simulation/SimulationModel.h>
#include <Simulation/TimeStepController.h>
#include <Simulation/TimeManager.h>
#include <Simulation/CubicSDFCollisionDetection.h>
#include <PositionBasedDynamics/TimeIntegration.h>
#include <Discregrid/All>
#include "mesh/PBDConstraints.h"
#include "dependencies/cnpy/cnpy.h"
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <set>
#include <Utils/Timing.h>
INIT_LOGGING
INIT_TIMING
using namespace PBD;
namespace fs=std::filesystem;
std::string out, data;
template<class T> std::vector<T> arr(const std::string& file) {
 auto a=cnpy::npy_load(file); const T* p=a.data<T>();return {p,p+a.num_vals};
}
template<class T> void save(const std::string& name,const std::vector<T>& v,size_t width) {
 cnpy::npy_save(out+"/"+name+".npy",v.data(),{v.size()/width,width},"w");
}
int main(int argc,char** argv) {
 if(argc<5)return 2; omp_set_dynamic(0); omp_set_num_threads(1);data=argv[1];out=argv[2];fs::create_directories(out);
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
 // Build the same static foot and cubic grid as PBDSimulation::loadSDFObstacle.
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

 const int forkFrame=std::stoi(argv[3]), horizon=std::stoi(argv[4]);
 const int detailedFrames=3;
 const Real force=3.f;
 Real gravity[3]={0,-25,0};Simulation::getCurrent()->setVecValue<Real>(Simulation::GRAVITATION,gravity);
 TimeManager::getCurrent()->setTime(0);ts->setValue<unsigned int>(TimeStepController::MAX_ITERATIONS,25);
 model.initConstraintGroups();
 auto rootOut=out;
 auto saveState=[&](const std::string& name){
  std::string path=rootOut+"/"+name;fs::create_directories(path);out=path;
  std::vector<Real>p,v,oldp,lastp,a,rest,mass,invMass;std::vector<double>d;
  for(unsigned i=0;i<pd.size();i++){
   for(int k=0;k<3;k++){p.push_back(pd.getPosition(i)[k]);v.push_back(pd.getVelocity(i)[k]);oldp.push_back(pd.getOldPosition(i)[k]);lastp.push_back(pd.getLastPosition(i)[k]);a.push_back(pd.getAcceleration(i)[k]);rest.push_back(pd.getPosition0(i)[k]);}
   mass.push_back(pd.getMass(i));invMass.push_back(pd.getInvMass(i));d.push_back(sdf(pd.getPosition(i)));
  }
  save("position",p,3);save("velocity",v,3);save("old_position",oldp,3);save("last_position",lastp,3);save("acceleration",a,3);save("rest_position",rest,3);save("mass",mass,1);save("inv_mass",invMass,1);save("sdf",d,1);
  std::ofstream contacts(path+"/contacts.csv");contacts<<std::setprecision(17)<<"particle,body,stiffness,friction,sum_impulses";for(int k=0;k<15;k++)contacts<<",c"<<k;contacts<<"\n";
  for(auto& c:model.getParticleRigidBodyContactConstraints()){contacts<<c.m_bodies[0]<<","<<c.m_bodies[1]<<","<<c.m_stiffness<<","<<c.m_frictionCoeff<<","<<c.m_sum_impulses;for(int k=0;k<15;k++)contacts<<","<<c.m_constraintInfo(k/5,k%5);contacts<<"\n";}
  std::ofstream info(path+"/state.json");info<<std::setprecision(17)<<"{\"time\":"<<TimeManager::getCurrent()->getTime()<<",\"dt\":"<<h<<",\"force\":3,\"contacts\":"<<model.getParticleRigidBodyContactConstraints().size()<<"}";
  out=rootOut;
 };
 auto forceStep=[&](){for(auto i:selected)pd.getVelocity(i)+=(1.f/selected.size())*pd.getInvMass(i)*h*Vector3r(force*3,force*.5f,0);};
 auto summary=[&](std::ostream& stream,const std::string& branch,int frame){
  double minimum=1e100;int inside=0,invalid=0;Real lowx=std::numeric_limits<Real>::max(),speed=0;
  for(unsigned i=0;i<pd.size();i++){double d=sdf(pd.getPosition(i));if(!std::isfinite(d)||d>1e100){invalid++;}else{minimum=std::min(minimum,d);inside+=d<0;}lowx=std::min(lowx,pd.getPosition(i).x());speed=std::max(speed,pd.getVelocity(i).norm());}
  Real tip=std::numeric_limits<Real>::max();for(size_t i=0;i<ox.size();i+=3)tip=std::min(tip,Real(ox[i]));
  stream<<branch<<","<<frame<<","<<minimum<<","<<inside<<","<<invalid<<","<<std::max(Real(0),lowx-tip)*1000<<","<<speed<<"\n";
 };
 std::ofstream metrics(rootOut+"/metrics.csv");metrics<<std::setprecision(17)<<"branch,frame,min_sdf_m,inside_vertices,invalid_sdf_vertices,toe_escape_mm,max_speed_mps\n";
 for(int frame=1;frame<=forkFrame;frame++){forceStep();ts->step(model);}
 // Exact common branch state, including rest state, previous positions and contact impulses.
 const ParticleData checkpoint=pd;const Real checkpointTime=TimeManager::getCurrent()->getTime();
 const auto savedContacts=model.getParticleRigidBodyContactConstraints();
 assert(model.getRigidBodyContactConstraints().empty()&&model.getParticleSolidContactConstraints().empty());
 struct ClothState{Constraint* c;bool strain;Matrix2r inv;Matrix4r q;};
 std::vector<ClothState> states;
 std::ofstream defs(rootOut+"/constraint_state.csv");defs<<std::setprecision(17)<<"id,type,v0,v1,v2,v3";for(int k=0;k<16;k++)defs<<",a"<<k;defs<<"\n";
 for(size_t ci=0;ci<model.getConstraints().size();ci++){
  auto*c=model.getConstraints()[ci];ClothState state;state.c=c;
  auto*u=dynamic_cast<UVStrainTriangleConstraint*>(c);auto*b=dynamic_cast<IsometricBendingConstraint*>(c);
  if(!u&&!b)throw std::runtime_error("Unsupported stateful constraint");
  state.strain=u!=nullptr;if(u)state.inv=u->m_invRestMat;else state.q=b->m_Q;states.push_back(state);
  defs<<ci<<","<<(u?"strain":"bend");for(int k=0;k<4;k++)defs<<","<<(k<int(c->m_numberOfBodies)?int(c->m_bodies[k]):-1);
  for(int k=0;k<16;k++)defs<<","<<(u?(k<4?u->m_invRestMat(k/2,k%2):0):b->m_Q(k/4,k%4));defs<<"\n";
 }
 defs.close();saveState("checkpoint");
 auto restore=[&](){
  auto*address=&pd.getPosition(0);pd=checkpoint;assert(address==&pd.getPosition(0));
  model.getParticleRigidBodyContactConstraints()=savedContacts;
  TimeManager::getCurrent()->setTime(checkpointTime);
  for(auto&s:states){if(s.strain)static_cast<UVStrainTriangleConstraint*>(s.c)->m_invRestMat=s.inv;else static_cast<IsometricBendingConstraint*>(s.c)->m_Q=s.q;}
 };
 auto setup=[&](SweptFaceContact& c){
  for(size_t i=0;i<of.size();i+=3)c.addObstacle(Vector3r(ox[3*of[i]],ox[3*of[i]+1],ox[3*of[i]+2]),Vector3r(ox[3*of[i+1]],ox[3*of[i+1]+1],ox[3*of[i+1]+2]),Vector3r(ox[3*of[i+2]],ox[3*of[i+2]+1],ox[3*of[i+2]+2]));
  for(size_t i=0;i<faces.size();i+=3)c.addCloth(Eigen::Vector3i(faces[i],faces[i+1],faces[i+2]));
 };

 using Clock=std::chrono::steady_clock;
 auto ms=[](auto a,auto b){return std::chrono::duration<double,std::milli>(b-a).count();};
 std::ofstream times(rootOut+"/timings.csv");
 times<<std::setprecision(17)<<"trial,order,mode,frame,step_ms,hook_ms,calls,init_ms\n";
 // One warm-up per mode, then five balanced-order measured trials.
 for(int trial=-1;trial<5;++trial){
  for(int slot=0;slot<3;++slot){
   const int modes[3]={0,16,17};const int mode=modes[(slot+std::max(trial,0))%3];
   restore();SweptFaceContact contact;
   for(int frame=forkFrame+1;frame<=forkFrame+horizon;++frame){
    double initMs=0,hookMs=0;int calls=0;
    auto start=Clock::now();forceStep();
    if(mode && frame==forkFrame+1){auto a=Clock::now();setup(contact);contact.initialize(pd);initMs=ms(a,Clock::now());}
    auto hook=[&](unsigned iteration){if(shouldRunFaceContact(mode,iteration)){auto a=Clock::now();contact.limitMotion(pd);hookMs+=ms(a,Clock::now());++calls;}};
    if(mode)static_cast<TimeStepController*>(ts)->stepWithProjectionHook(model,hook);else ts->step(model);
    double elapsed=ms(start,Clock::now());
    if(calls!=(mode==16?26:mode==17?5:0))throw std::runtime_error("Wrong schedule");
    if(trial>=0)times<<trial<<","<<slot<<","<<mode<<","<<frame<<","<<elapsed<<","<<hookMs<<","<<calls<<","<<initMs<<"\n";
   }
   std::cout<<"Timing trial "<<trial<<" mode "<<mode<<std::endl;
  }
 }
 // Quality replay is separate: no diagnostic or state I/O in timed steps.
 for(int mode:{0,16,17}){
  const std::string branch=mode==0?"original":mode==16?"mode16":"mode16_1";
  restore();saveState(branch+"/input");SweptFaceContact contact;
  for(int frame=forkFrame+1;frame<=forkFrame+horizon;++frame){
   forceStep();if(mode && frame==forkFrame+1){setup(contact);contact.initialize(pd);}
   auto hook=[&](unsigned iteration){if(shouldRunFaceContact(mode,iteration))contact.limitMotion(pd);};
   if(mode)static_cast<TimeStepController*>(ts)->stepWithProjectionHook(model,hook);else ts->step(model);
   saveState(branch+"/frame_"+std::to_string(frame));summary(metrics,branch,frame);
  }
  std::cout<<"Quality complete "<<branch<<std::endl;
 }
 std::ofstream cfg(rootOut+"/experiment.json");
 cfg<<R"({"fork_frame":342,"first_frame":343,"last_frame":543,"dt":0.001,"iterations":25,"threads":1,"warmups_per_mode":1,"measured_repeats":5,"mode16_calls":26,"mode16_1_calls":5,"mode16_1_schedule":[5,10,15,20,25],"initialization_passes_both_modes":5,"timed_scope":"force + initialization if first frame + physics; excludes output, SDF diagnostics and rendering"})";
 return 0;
}
