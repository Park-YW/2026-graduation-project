 const std::string mode=argv[3]; const int frames=std::stoi(argv[4]);
 if(mode!="original"&&mode!="vertex26"&&mode!="face26"&&mode!="face6"&&mode!="face2")return 3;
 Real gravity[3]={0,-25,0};Simulation::getCurrent()->setVecValue<Real>(Simulation::GRAVITATION,gravity);
 TimeManager::getCurrent()->setTime(0);ts->setValue<unsigned int>(TimeStepController::MAX_ITERATIONS,25);
 auto saveState=[&](const std::string& name){std::vector<Real>p,v,oldp,lastp,a;
  for(unsigned i=0;i<pd.size();i++)for(int k=0;k<3;k++){p.push_back(pd.getPosition(i)[k]);v.push_back(pd.getVelocity(i)[k]);oldp.push_back(pd.getOldPosition(i)[k]);lastp.push_back(pd.getLastPosition(i)[k]);a.push_back(pd.getAcceleration(i)[k]);}
  save(name+"_position",p,3);save(name+"_velocity",v,3);save(name+"_old",oldp,3);save(name+"_last",lastp,3);save(name+"_acceleration",a,3);
 };
 saveState("input");
 SweptFaceContact face, diagnostic;
 auto setup=[&](SweptFaceContact& c){for(size_t i=0;i<of.size();i+=3)c.addObstacle(Vector3r(ox[3*of[i]],ox[3*of[i]+1],ox[3*of[i]+2]),Vector3r(ox[3*of[i+1]],ox[3*of[i+1]+1],ox[3*of[i+1]+2]),Vector3r(ox[3*of[i+2]],ox[3*of[i+2]+1],ox[3*of[i+2]+2]));for(size_t i=0;i<faces.size();i+=3)c.addCloth(Eigen::Vector3i(faces[i],faces[i+1],faces[i+2]));};
 setup(diagnostic);auto clone=pd;diagnostic.initialize(clone);
 auto initBegin=std::chrono::steady_clock::now();
 if(mode.rfind("face",0)==0){setup(face);face.initialize(pd);}
 double initMs=std::chrono::duration<double,std::milli>(std::chrono::steady_clock::now()-initBegin).count();
 saveState("initialized");
 std::ofstream metrics(out+"/metrics.csv"),stages(out+"/stages.csv");
 metrics<<std::setprecision(10)<<"frame,step_ms,hook_ms,hook_calls,min_vertex_sdf,inside_vertices,max_displacement,max_speed\n";
 stages<<std::setprecision(10)<<"frame,iteration,max_contact_correction\n";
 // Same projection rule as PBDSimulation::applySequenceContact(1), copied below.
 auto vertex=[&](){for(unsigned i=0;i<pd.size();++i){if(pd.getInvMass(i)==0)continue;auto& pos=pd.getPosition(i);double d=grid->interpolate(0,pos.cast<double>());if(d>=0)continue;for(int attempt=0;attempt<10;++attempt){Eigen::Vector3d g;d=grid->interpolate(0,pos.cast<double>(),&g);if(d>=0||!g.allFinite()||g.squaredNorm()<1e-12)break;pos+=((-d+1e-6)*g/g.squaredNorm()).cast<Real>();}}};
 for(int frame=1;frame<=frames;frame++){
  std::vector<Vector3r> before(pd.size());for(unsigned i=0;i<pd.size();i++)before[i]=pd.getPosition(i);
  Real force=3.32399988f;Vector3r applied(force*3,force*.5f,0);Real factor=1.f/selected.size();
  for(auto i:selected)pd.getVelocity(i)+=factor*pd.getInvMass(i)*h*applied;
  double hookMs=0;int calls=0;std::vector<std::pair<unsigned,Real>> corrections;
  auto hook=[&](unsigned it){bool active=mode=="vertex26"||mode=="face26"||(mode=="face6"&&(it%5==0))||(mode=="face2"&&(it==0||it==25));if(!active)return;
   auto begin=std::chrono::steady_clock::now();std::vector<Vector3r> prior(pd.size());for(unsigned i=0;i<pd.size();i++)prior[i]=pd.getPosition(i);
   if(mode=="vertex26")vertex();else face.limitMotion(pd);
   Real largest=0;for(unsigned i=0;i<pd.size();i++)largest=std::max(largest,(pd.getPosition(i)-prior[i]).norm());
   hookMs+=std::chrono::duration<double,std::milli>(std::chrono::steady_clock::now()-begin).count();calls++;corrections.emplace_back(it,largest);
  };
  auto start=std::chrono::steady_clock::now();
  if(mode=="original")ts->step(model);else static_cast<TimeStepController*>(ts)->stepWithProjectionHook(model,hook);
  double stepMs=std::chrono::duration<double,std::milli>(std::chrono::steady_clock::now()-start).count();
  Real displacement=0,speed=0;double minSdf=1e100;int inside=0;
  for(unsigned i=0;i<pd.size();i++){double d=sdf(pd.getPosition(i));if(std::isfinite(d)&&d<1e100){minSdf=std::min(minSdf,d);inside+=d<0;}displacement=std::max(displacement,(pd.getPosition(i)-before[i]).norm());speed=std::max(speed,pd.getVelocity(i).norm());}
  metrics<<frame<<","<<stepMs<<","<<hookMs<<","<<calls<<","<<minSdf<<","<<inside<<","<<displacement<<","<<speed<<"\n";
  for(auto c:corrections)stages<<frame<<","<<c.first<<","<<c.second<<"\n";
  if(frame<=3||frame==frames)saveState("frame_"+std::to_string(frame));
  diagnostic.report(pd,frame);
 }
 std::ofstream conditions(out+"/conditions.json");conditions<<"{\"mode\":\""<<mode<<"\",\"frames\":"<<frames<<",\"dt\":0.001,\"force\":3.32399988,\"position_iterations\":25,\"initialization_ms\":"<<initMs<<",\"particles\":"<<pd.size()<<",\"cloth_faces\":"<<faces.size()/3<<",\"obstacle_faces\":"<<of.size()/3<<",\"sizeof_real\":"<<sizeof(Real)<<",\"scope\":\"CPU reconstructed recorded snapshot; not full GUI replay\"}";
 return 0;
}
