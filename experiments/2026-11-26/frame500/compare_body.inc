
 const int forkFrame=std::stoi(argv[3]), horizon=std::stoi(argv[4]);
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
 saveState("baseline/frame_0");
 for(int frame=1;frame<=forkFrame;frame++){
  forceStep();ts->step(model);
  summary(metrics,"baseline",frame);
  if(frame>=std::max(1,forkFrame-20))saveState("baseline/frame_"+std::to_string(frame));
 }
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
 // original_check is an independent restore-and-replay check against original.
 for(const std::string branch:{"original","mode16","original_check"}){
  restore();saveState(branch+"/input");SweptFaceContact contact;
  for(int frame=forkFrame+1;frame<=forkFrame+horizon;frame++){
   forceStep();saveState(branch+"/frame_"+std::to_string(frame)+"_forced");
   if(branch=="mode16"&&frame==forkFrame+1){setup(contact);contact.initialize(pd);}
   saveState(branch+"/frame_"+std::to_string(frame)+"_initialized");
   auto hook=[&](unsigned iteration){
    std::string step=branch+"/stages/frame_"+std::to_string(frame)+"_iteration_"+std::to_string(iteration);
    saveState(step+"_before");
    if(branch=="mode16")contact.limitMotion(pd);
    saveState(step+"_after");
   };
   if(branch=="original_check")ts->step(model);
   else static_cast<TimeStepController*>(ts)->stepWithProjectionHook(model,hook);
   saveState(branch+"/frame_"+std::to_string(frame));summary(metrics,branch,frame);
  }
 }
 std::ofstream cfg(rootOut+"/experiment.json");cfg<<"{\"fork_frame\":"<<forkFrame<<",\"first_output_frame\":"<<forkFrame+1<<",\"horizon\":"<<horizon<<",\"force\":3,\"dt\":0.001,\"position_iterations\":25,\"mode16_contact_calls_per_step\":26,\"initialization_projection_passes\":5,\"state_restore\":\"ParticleData + contact impulses + cloth rest matrices + time; static foot\",\"implementation\":\"original production TimeStepController and SweptFaceContact\"}";
 std::cout<<"Completed same-state comparison at frame "<<forkFrame<<std::endl;
 return 0;
}

