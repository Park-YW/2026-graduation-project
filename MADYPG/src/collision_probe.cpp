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
std::string out;
template<class T> std::vector<T> arr(const std::string& file) {
 auto a=cnpy::npy_load(file); const T* p=a.data<T>();return {p,p+a.num_vals};
}
template<class T> void save(const std::string& name,const std::vector<T>& v,size_t width) {
 cnpy::npy_save(out+"/"+name+".npy",v.data(),{v.size()/width,width},"w");
}
int main(int argc,char** argv) {
 if(argc<2)return 2;out=argv[1];fs::create_directories(out+"/native");
 const std::string input=out+"/snapshot_000001/";
 auto x=arr<float>(input+"mesh_position.npy"), uv=arr<float>(input+"mesh_uv.npy");
 auto faces=arr<unsigned>(input+"mesh_faces.npy"),uf=arr<unsigned>(out+"/mesh_uv_faces.npy");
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
 auto ox=arr<float>(out+"/obstacle_vertices.npy");auto of=arr<unsigned>(out+"/obstacle_faces.npy");
 Utilities::IndexedFaceMesh om;VertexData vd;om.initMesh(ox.size()/3,of.size()/3*2,of.size()/3);
 for(size_t i=0;i<ox.size();i+=3)vd.addVertex(Vector3r(ox[i],ox[i+1],ox[i+2]));
 for(size_t i=0;i<of.size();i+=3){int f[3]={int(of[i]),int(of[i+1]),int(of[i+2])};om.addFace(f);}
 om.buildNeighbors();om.updateNormals(vd,0);om.updateVertexNormals(vd);
 auto* rb=new RigidBody();model.getRigidBodies().push_back(rb);
 rb->initBody(1,Vector3r::Zero(),Quaternionr(1,0,0,0),vd,om,Vector3r::Ones());rb->setMass(0);
 std::vector<double> doubles(ox.begin(),ox.end());
 Discregrid::TriangleMesh sm(doubles.data(),of.data(),vd.size(),of.size()/3);Discregrid::MeshDistance md(sm);
 Eigen::AlignedBox3d domain;for(auto& p:sm.vertices())domain.extend(p);
 auto ext=(domain.max()-domain.min()).eval();std::array<unsigned,3> res;
 for(int k=0;k<3;++k)res[k]=unsigned(float(ext[k])*200.f)+1;
 domain.max()+=0.01*Eigen::Vector3d::Ones();domain.min()-=0.01*Eigen::Vector3d::Ones();
 auto grid=std::make_shared<CubicSDFCollisionDetection::Grid>(domain,res);
 grid->addFunction([&](const Eigen::Vector3d& p){return md.signedDistanceCached(p);},true);
 grid->save(out+"/native/foot.cdf");
 auto sdf=[&](const Vector3r& p){return grid->interpolate(0,p.cast<double>());};
 if(argc==4&&std::string(argv[2])=="--evaluate"){
  auto q=arr<float>(argv[3]);std::vector<double>d;
  for(size_t i=0;i<q.size();i+=3)d.push_back(sdf(Vector3r(q[i],q[i+1],q[i+2])));
  cnpy::npy_save(std::string(argv[3])+".sdf.npy",d.data(),{d.size()},"w");return 0;
 }
 CubicSDFCollisionDetection cd;cd.setTolerance(.005f);ts->setCollisionDetection(model,&cd);
 auto* vertices=rb->getGeometry().getVertexDataLocal().getVertices();
 cd.addCubicSDFCollisionObject(0,CollisionDetection::CollisionObject::RigidBodyCollisionObjectType,vertices->data(),vertices->size(),grid,Vector3r::Ones(),true,false);
 auto* tm=model.getTriangleModels()[0];tm->setFrictionCoeff(.1f);tm->setRestitutionCoeff(.05f);
 cd.addCollisionObjectWithoutGeometry(0,CollisionDetection::CollisionObject::TriangleModelCollisionObjectType,&pd.getPosition(0),pd.size(),true);
 auto snapshot=[&](const std::string& name){std::vector<Real>p,v;std::vector<double>d;
  for(unsigned i=0;i<pd.size();++i){for(int k=0;k<3;++k){p.push_back(pd.getPosition(i)[k]);v.push_back(pd.getVelocity(i)[k]);}d.push_back(sdf(pd.getPosition(i)));}
  save("native/"+name+"_position",p,3);save("native/"+name+"_velocity",v,3);save("native/"+name+"_sdf",d,1);
 };
 model.initConstraintGroups();auto& cs=model.getConstraints();auto& groups=model.getConstraintGroups();
 std::ofstream defs(out+"/native/constraints.csv");defs<<std::setprecision(10)<<"id,group,type,v0,v1,v2,v3";for(int k=0;k<16;++k)defs<<",a"<<k;defs<<"\n";
 for(size_t g=0;g<groups.size();++g){std::set<unsigned>used;
  for(auto ci:groups[g]){auto* c=cs[ci];for(unsigned j=0;j<c->m_numberOfBodies;++j)if(!used.insert(c->m_bodies[j]).second)throw std::runtime_error("group shares vertex");
   auto* strain=dynamic_cast<UVStrainTriangleConstraint*>(c);auto* bend=dynamic_cast<IsometricBendingConstraint*>(c);
   if(!strain&&!bend)throw std::runtime_error("unsupported constraint");
   defs<<ci<<","<<g<<","<<(strain?"strain":"bend");for(int k=0;k<4;++k)defs<<","<<(k<int(c->m_numberOfBodies)?int(c->m_bodies[k]):-1);
   for(int k=0;k<16;++k)defs<<","<<(strain?(k<4?strain->m_invRestMat(k/2,k%2):0):bend->m_Q(k/4,k%4));defs<<"\n";
  }
 }defs.close();
 std::ofstream events(out+"/native/crossings.csv"),watch(out+"/native/watched.csv"),transitions(out+"/native/transitions.csv");
 transitions<<std::setprecision(17)<<"iteration0,group0,constraint0,type,vertex0,direction,before_sdf_m,after_sdf_m\n";
 events<<std::setprecision(17)<<"iteration0,group0,constraint0,type,vertex0,before_sdf_m,after_sdf_m,before_x,before_y,before_z,after_x,after_y,after_z\n";
 watch<<std::setprecision(17)<<"iteration0,group0,vertex0,x_m,y_m,z_m,sdf_m\n";
 snapshot("initial");
 Real force=3.32399988f;Vector3r applied(force*3,force*.5f,0);Real factor=1.f/selected.size();
 for(auto i:selected)pd.getVelocity(i)+=factor*pd.getInvMass(i)*h*applied;
 snapshot("forced");
 for(unsigned i=0;i<pd.size();++i){pd.getOldPosition(i)=pd.getPosition(i);TimeIntegration::semiImplicitEuler(h,pd.getMass(i),pd.getPosition(i),pd.getVelocity(i),Vector3r(0,-25,0));}
 snapshot("predicted");
 for(auto* c:cs)c->initConstraintBeforeProjection(model);
 size_t crossingCount=0;
 for(unsigned it=0;it<25;++it){for(size_t g=0;g<groups.size();++g){
  for(auto ci:groups[g]){auto* c=cs[ci];Vector3r before[4];double d[4];
   for(unsigned j=0;j<c->m_numberOfBodies;++j){before[j]=pd.getPosition(c->m_bodies[j]);d[j]=sdf(before[j]);}
   c->updateConstraint(model);c->solvePositionConstraint(model,it);
   for(unsigned j=0;j<c->m_numberOfBodies;++j){auto vi=c->m_bodies[j];auto p=pd.getPosition(vi);double after=sdf(p);
    if(d[j]<1e100&&after<1e100&&((d[j]<0)!=(after<0)))transitions<<it<<","<<g<<","<<ci<<","<<(dynamic_cast<UVStrainTriangleConstraint*>(c)?"strain":"bend")<<","<<vi<<","<<(after<0?"enter":"exit")<<","<<d[j]<<","<<after<<"\n";
    if(d[j]>=0&&d[j]<1e100&&after<0){++crossingCount;
     if(crossingCount==1){Vector3r afterAll[4];for(unsigned k=0;k<c->m_numberOfBodies;++k){afterAll[k]=pd.getPosition(c->m_bodies[k]);pd.getPosition(c->m_bodies[k])=before[k];}snapshot("first_before");for(unsigned k=0;k<c->m_numberOfBodies;++k)pd.getPosition(c->m_bodies[k])=afterAll[k];snapshot("first_after");}
     events<<it<<","<<g<<","<<ci<<","<<(dynamic_cast<UVStrainTriangleConstraint*>(c)?"strain":"bend")<<","<<vi<<","<<d[j]<<","<<after;
     for(int k=0;k<3;++k)events<<","<<before[j][k];for(int k=0;k<3;++k)events<<","<<p[k];events<<"\n";}
   }
  }
  for(unsigned vi:{1298u,1432u,1440u,1460u,1463u}){auto p=pd.getPosition(vi);watch<<it<<","<<g<<","<<vi<<","<<p.x()<<","<<p.y()<<","<<p.z()<<","<<sdf(p)<<"\n";}
 }snapshot("iteration_"+std::to_string(it));}
 snapshot("projected");
 for(unsigned i=0;i<pd.size();++i)TimeIntegration::velocityUpdateFirstOrder(h,pd.getMass(i),pd.getPosition(i),pd.getOldPosition(i),pd.getVelocity(i));
 snapshot("before_contact");cd.collisionDetection(model);
 std::ofstream contacts(out+"/native/contacts.csv");contacts<<std::setprecision(10)<<"vertex0,body,stiffness,friction";for(int k=0;k<15;++k)contacts<<",c"<<k;contacts<<"\n";
 for(auto& c:model.getParticleRigidBodyContactConstraints()){contacts<<c.m_bodies[0]<<","<<c.m_bodies[1]<<","<<c.m_stiffness<<","<<c.m_frictionCoeff;for(int k=0;k<15;++k)contacts<<","<<c.m_constraintInfo(k/5,k%5);contacts<<"\n";}
 for(auto* c:cs)c->updateConstraint(model);
 for(unsigned it=0;it<5;++it){for(auto& group:groups)for(auto ci:group)cs[ci]->solveVelocityConstraint(model,it);for(auto& c:model.getParticleRigidBodyContactConstraints())c.solveVelocityConstraint(model,it);}
 snapshot("final");
 // Independent orchestration check: the original unmodified TimeStepController.
 for(unsigned i=0;i<pd.size();++i){pd.getPosition(i)=points[i];pd.getOldPosition(i)=points[i];pd.getLastPosition(i)=points[i];pd.getVelocity(i)=Vector3r(vel[3*i],vel[3*i+1],vel[3*i+2]);}
 for(auto i:selected)pd.getVelocity(i)+=factor*pd.getInvMass(i)*h*applied;
 Real gravity[3]={0,-25,0};Simulation::getCurrent()->setVecValue<Real>(Simulation::GRAVITATION,gravity);
 TimeManager::getCurrent()->setTime(0);ts->setValue<unsigned int>(TimeStepController::MAX_ITERATIONS,25);
 ts->step(model);snapshot("original_controller_final");
 std::ofstream info(out+"/native/conditions.json");info<<"{\"dt\":0.001,\"force_multiplier\":3.32399988,\"position_iterations\":25,\"velocity_iterations\":5,\"substeps\":1,\"groups\":"<<groups.size()<<",\"constraints\":"<<cs.size()<<",\"contacts\":"<<model.getParticleRigidBodyContactConstraints().size()<<",\"crossing_events\":"<<crossingCount<<",\"sizeof_Real\":"<<sizeof(Real)<<",\"group_disjointness_verified\":true}";
 std::cout<<"probe complete: "<<crossingCount<<" crossings, "<<groups.size()<<" groups"<<std::endl;
 return 0;
}
