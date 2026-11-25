#include <Magnum/Platform/Sdl2Application.h>
#include <Magnum/GL/GL.h>
#include "yarns/YarnMapper.h"
#include <iostream>
#include <limits>
#include <cmath>

class Diagnostics : public Magnum::Platform::Sdl2Application {
public:
  explicit Diagnostics(const Arguments& args): Sdl2Application{args, Magnum::NoCreate} {
    Configuration conf;
    conf.setSize({64,64}).setWindowFlags(Configuration::WindowFlag::Hidden);
    create(conf);
  }
  void drawEvent() override {}
  int run() {
    YarnMapper ym;
    ym.m_settings.provider_type = YarnMapper::Settings::PBD;
    ym.m_settings.modelfolder = "data/yarnmodels/model_rib_9";
    ym.initialize();
    for(int frame=0;frame<=1000;++frame) {
      if(frame) { ym.m_settings.repeat_frame=false; ym.step(); }
      if(frame!=0 && frame!=1 && frame!=10 && frame!=100 && frame!=1000) continue;
      auto& mesh=ym.getMeshSimulation()->getMesh();
      float lo=1e30f,hi=-1e30f; size_t bad=0;
      for(auto& p:mesh.X.cpu()) { if(!p.map().allFinite()) ++bad; lo=std::min(lo,p.y); hi=std::max(hi,p.y); }
      std::cout<<"DIAG frame="<<frame<<" mesh y=["<<lo<<","<<hi<<"] nonfinite="<<bad<<std::endl;
      ym.m_settings.repeat_frame=true;
      for(bool gpu:{true,false}) for(bool shell:{false,true}) {
        ym.m_settings.gpu_compute=gpu; ym.m_settings.shell_map=shell; ym.step();
        glMemoryBarrier(GL_ALL_BARRIER_BITS);
        auto bytes=ym.getVertexBuffer().getGPUData();
        auto verts=Corrade::Containers::arrayCast<VertexWSData>(bytes);
        Vector3s mn=Vector3s::Constant(1e30f),mx=-mn; size_t invalid=0, normals=0,n=0;
        for(auto i:ym.getIndexBuffer().cpu()) {
          if(i==std::numeric_limits<uint32_t>::max()) continue;
          auto& p=verts[i]; ++n;
          if(!p.mapX().allFinite()) ++invalid;
          else {mn=mn.cwiseMin(p.mapX());mx=mx.cwiseMax(p.mapX());}
          if(!p.mapN().allFinite()) ++normals;
        }
        std::cout<<"DIAG gpu="<<gpu<<" shell="<<shell<<" n="<<n<<" badpos="<<invalid<<" badnormal="<<normals<<" min="<<mn.transpose()<<" max="<<mx.transpose()<<std::endl;
      }
      ym.m_settings.gpu_compute=true; ym.m_settings.shell_map=true;
    }
    return 0;
  }
};
int main(int argc,char** argv) { Diagnostics app({argc,argv}); return app.run(); }
