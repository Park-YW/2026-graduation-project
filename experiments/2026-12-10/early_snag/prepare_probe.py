from pathlib import Path
P=Path(__file__).resolve().parent;R=P.parents[2]
old=R/'experiments/2026-12-04/snag'
h=(old/'TracedContact.h').read_text()
h=h.replace('int frame=0, iteration=0, variant=0;','int frame=0, iteration=0, variant=0;\n  int releaseVertex=-1, releaseFrom=176;')
h=h.replace('b[k]+=(skin-end)*plane.n; pd.getPosition(id)=b[k];','if(int(id)==releaseVertex && frame>=releaseFrom)continue;\n            b[k]+=(skin-end)*plane.n; pd.getPosition(id)=b[k];')
(P/'TracedContact.h').write_text(h)
c=(old/'replay.cpp').read_text()
c=c.replace('const Real force=3.f;', 'const Real force=argc>8?Real(std::stof(argv[8])):3.f;')
c=c.replace('restore();SweptFaceContact contact;contact.variant=variant;setup(contact);','restore();SweptFaceContact contact;contact.variant=variant;contact.releaseVertex=argc>7?std::stoi(argv[7]):-1;setup(contact);')
c=c.replace('std::vector<Vector3r> before(pd.size());', '''std::ofstream stages(rootOut+"/stages.csv");stages<<std::setprecision(12)<<"frame,iteration,phase,vertex,x,y,z,vx,vy,vz,sdf_mm\\n";
 auto stage=[&](int f,int it,const char* phase){if(f<170||f>190)return;for(unsigned id:{42u,501u,502u,504u,505u}){auto x=pd.getPosition(id),v=pd.getVelocity(id);stages<<f<<","<<it<<","<<phase<<","<<id<<","<<x.x()<<","<<x.y()<<","<<x.z()<<","<<v.x()<<","<<v.y()<<","<<v.z()<<","<<sdf(x)*1000<<"\\n";}};
 std::vector<Vector3r> before(pd.size());''')
c=c.replace('forceStep();if(frame==forkFrame+1)', 'stage(frame,-1,"frame_start");forceStep();if(frame==forkFrame+1)')
c=c.replace('if(shouldRunFaceContact(mode,iteration))contact.limitMotion(pd);','if(shouldRunFaceContact(mode,iteration)){stage(frame,iteration,"before_face");contact.limitMotion(pd);stage(frame,iteration,"after_face");}')
c=c.replace('ts)->stepWithProjectionHook(model,hook);','ts)->stepWithProjectionHook(model,hook);stage(frame,26,"frame_end");')
(P/'replay.cpp').write_text(c)
