#include "FaceContactGpu.h"
#include "FaceContactGpuShader.h"
#include <stdexcept>
#include <iostream>
#include <algorithm>
#include <chrono>
#include <cstdlib>
#include <fstream>
#include <iomanip>
#ifdef _WIN32
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#include <GL/gl.h>
struct FaceContactGpu::Impl {
#define GL_FN(ret,name,...) using T_##name=ret(APIENTRY*)(__VA_ARGS__); T_##name name=nullptr
GL_FN(GLuint,glCreateShader,GLenum);
GL_FN(void,glShaderSource,GLuint,GLsizei,const char* const*,const GLint*);
GL_FN(void,glCompileShader,GLuint);
GL_FN(void,glGetShaderiv,GLuint,GLenum,GLint*);
GL_FN(void,glGetShaderInfoLog,GLuint,GLsizei,GLsizei*,char*);
GL_FN(GLuint,glCreateProgram,void);
GL_FN(void,glAttachShader,GLuint,GLuint);
GL_FN(void,glLinkProgram,GLuint);
GL_FN(void,glGetProgramiv,GLuint,GLenum,GLint*);
GL_FN(void,glGetProgramInfoLog,GLuint,GLsizei,GLsizei*,char*);
GL_FN(void,glUseProgram,GLuint);
GL_FN(GLint,glGetUniformLocation,GLuint,const char*);
GL_FN(void,glUniform1i,GLint,GLint);
GL_FN(void,glGenBuffers,GLsizei,GLuint*);
GL_FN(void,glBindBuffer,GLenum,GLuint);
GL_FN(void,glBufferData,GLenum,ptrdiff_t,const void*,GLenum);
GL_FN(void,glBufferSubData,GLenum,ptrdiff_t,ptrdiff_t,const void*);
GL_FN(void,glGetBufferSubData,GLenum,ptrdiff_t,ptrdiff_t,void*);
GL_FN(void,glBindBufferBase,GLenum,GLuint,GLuint);
GL_FN(void,glDispatchCompute,GLuint,GLuint,GLuint);
GL_FN(void,glMemoryBarrier,GLbitfield);
GL_FN(void,glGenQueries,GLsizei,GLuint*);
GL_FN(void,glDeleteQueries,GLsizei,const GLuint*);
GL_FN(void,glBeginQuery,GLenum,GLuint);
GL_FN(void,glEndQuery,GLenum);
GL_FN(void,glGetQueryObjectui64v,GLuint,GLenum,unsigned long long*);
GL_FN(void,glDeleteShader,GLuint);
GL_FN(void,glDeleteProgram,GLuint);
GL_FN(void,glDeleteBuffers,GLsizei,const GLuint*);

  HWND window=nullptr; HDC dc=nullptr; HGLRC context=nullptr;
  GLuint program=0,buffers[10]={}; size_t capacity[10]={}; bool staticUploaded=false;
  std::string renderer;
  std::ofstream profile;
  GLuint timer=0;
  size_t profileCall=0;
  struct Current {
    HDC dc=wglGetCurrentDC(); HGLRC context=wglGetCurrentContext();
    ~Current(){wglMakeCurrent(dc,context);}
  };
  static LRESULT CALLBACK proc(HWND w,UINT m,WPARAM a,LPARAM b){return DefWindowProcW(w,m,a,b);}
  void init(){
    Current previous;
    WNDCLASSW wc={};wc.style=CS_OWNDC;wc.lpfnWndProc=proc;wc.hInstance=GetModuleHandleW(nullptr);wc.lpszClassName=L"MADYPGFaceCompute";
    if(!RegisterClassW(&wc)&&GetLastError()!=ERROR_CLASS_ALREADY_EXISTS)throw std::runtime_error("GPU window class");
    window=CreateWindowW(wc.lpszClassName,L"Face compute",WS_OVERLAPPEDWINDOW,0,0,16,16,nullptr,nullptr,wc.hInstance,nullptr);
    if(!window)throw std::runtime_error("GPU hidden context window"); dc=GetDC(window);
    PIXELFORMATDESCRIPTOR p={};p.nSize=sizeof(p);p.nVersion=1;p.dwFlags=PFD_DRAW_TO_WINDOW|PFD_SUPPORT_OPENGL|PFD_DOUBLEBUFFER;p.iPixelType=PFD_TYPE_RGBA;p.cColorBits=24;
    int format=ChoosePixelFormat(dc,&p);if(!format||!SetPixelFormat(dc,format,&p))throw std::runtime_error("GPU pixel format");
    context=wglCreateContext(dc);if(!context||!wglMakeCurrent(dc,context))throw std::runtime_error("GPU context");
    renderer=reinterpret_cast<const char*>(glGetString(GL_RENDERER));
#define LOAD(name) name=reinterpret_cast<T_##name>(wglGetProcAddress(#name));if(!name||reinterpret_cast<intptr_t>(name)<=3||reinterpret_cast<intptr_t>(name)==-1)throw std::runtime_error(#name)
    LOAD(glCreateShader);
    LOAD(glShaderSource);
    LOAD(glCompileShader);
    LOAD(glGetShaderiv);
    LOAD(glGetShaderInfoLog);
    LOAD(glCreateProgram);
    LOAD(glAttachShader);
    LOAD(glLinkProgram);
    LOAD(glGetProgramiv);
    LOAD(glGetProgramInfoLog);
    LOAD(glUseProgram);
    LOAD(glGetUniformLocation);
    LOAD(glUniform1i);
    LOAD(glGenBuffers);
    LOAD(glBindBuffer);
    LOAD(glBufferData);
    LOAD(glBufferSubData);
    LOAD(glGetBufferSubData);
    LOAD(glBindBufferBase);
    LOAD(glDispatchCompute);
    LOAD(glMemoryBarrier);
    LOAD(glGenQueries);
    LOAD(glDeleteQueries);
    LOAD(glBeginQuery);
    LOAD(glEndQuery);
    LOAD(glGetQueryObjectui64v);
    LOAD(glDeleteShader);
    LOAD(glDeleteProgram);
    LOAD(glDeleteBuffers);
#undef LOAD
    GLint count=0;glGetIntegerv(0x90DB,&count);if(count<10)throw std::runtime_error("GPU needs ten compute SSBO blocks");
    glGetIntegerv(0x90DD,&count);if(count<10)throw std::runtime_error("GPU needs ten SSBO bindings");
    GLuint shader=glCreateShader(0x91B9);const char* source=kFaceContactShader;glShaderSource(shader,1,&source,nullptr);glCompileShader(shader);
    GLint ok=0;char log[8192]={};glGetShaderiv(shader,0x8B81,&ok);
    if(!ok){glGetShaderInfoLog(shader,sizeof(log),nullptr,log);glDeleteShader(shader);throw std::runtime_error(log);}
    program=glCreateProgram();glAttachShader(program,shader);glLinkProgram(program);glDeleteShader(shader);glGetProgramiv(program,0x8B82,&ok);
    if(!ok){glGetProgramInfoLog(program,sizeof(log),nullptr,log);throw std::runtime_error(log);}
    glGenBuffers(10,buffers);glUseProgram(program);
    if(const char* path=std::getenv("MADYPG_GPU_PROFILE")) {
      profile.open(path);if(!profile)throw std::runtime_error("Cannot open GPU profile CSV");
      profile<<"call,clip,pairs,prepare_ms,context_ms,upload_ms,dispatch_ms,readback_wait_ms,gpu_elapsed_ms,restore_ms,backend_ms\n";
      glGenQueries(1,&timer);
    }
    std::cout<<"FACE_GPU_BACKEND,"<<renderer<<",OpenGL="<<glGetString(GL_VERSION)<<std::endl;
  }
  void upload(int slot,const void* data,size_t bytes){
    constexpr GLenum SSBO=0x90D2;
    glBindBuffer(SSBO,buffers[slot]);
    if(capacity[slot]<std::max(bytes,size_t(16))){capacity[slot]=std::max(bytes,size_t(16));glBufferData(SSBO,capacity[slot],nullptr,0x88EA);}
    if(data&&bytes)glBufferSubData(SSBO,0,bytes,data);
    glBindBufferBase(SSBO,slot,buffers[slot]);
  }
  void run(const FaceContactGpuInput& in,std::vector<FaceContactGpuInput::F4>& out){
    using Clock=std::chrono::steady_clock;
    const bool timed=profile.is_open();
    auto stamp=[&](){return timed?Clock::now():Clock::time_point{};};
    auto ms=[](Clock::duration d){return std::chrono::duration<double,std::milli>(d).count();};
    const auto t0=stamp();
    Current previous;if(!wglMakeCurrent(dc,context))throw std::runtime_error("GPU activation");
    const auto t1=stamp();
    glUseProgram(program);
    upload(0,in.oldPosition.data(),in.oldPosition.size()*16);upload(1,in.position.data(),in.position.size()*16);
    if(!staticUploaded){
      upload(2,in.faces.data(),in.faces.size()*16);upload(3,in.obstacle0.data(),in.obstacle0.size()*16);upload(4,in.obstacle1.data(),in.obstacle1.size()*16);upload(5,in.obstacle2.data(),in.obstacle2.size()*16);upload(6,in.normal.data(),in.normal.size()*16);staticUploaded=true;
    }
    upload(7,in.starts.data(),in.starts.size()*4);upload(8,in.pairs.data(),in.pairs.size()*4);
    out.resize(in.faces.size()*3);upload(9,nullptr,out.size()*16);
    glUniform1i(glGetUniformLocation(program,"clipPass"),in.clip?1:0);glUniform1i(glGetUniformLocation(program,"faceCount"),int(in.faces.size()));
    const auto t2=stamp();
    if(timed)glBeginQuery(0x88BF,timer); // GL_TIME_ELAPSED, GPU command interval
    glDispatchCompute(GLuint((in.faces.size()+63)/64),1,1);
    if(timed)glEndQuery(0x88BF);
    const auto t3=stamp();
    // BUFFER_UPDATE barrier makes shader stores visible to synchronous CPU readback.
    glMemoryBarrier(0x0200|0x2000);glBindBuffer(0x90D2,buffers[9]);glGetBufferSubData(0x90D2,0,out.size()*16,out.data());
    const auto t4=stamp();
    GLenum error=glGetError();if(error)throw std::runtime_error("Face GPU GL error "+std::to_string(error));
    if(timed) {
      unsigned long long ns=0;glGetQueryObjectui64v(timer,0x8866,&ns);
      const auto restoreBegin=stamp();wglMakeCurrent(previous.dc,previous.context);const auto t5=stamp();
      profile<<std::setprecision(12)<<++profileCall<<','<<in.clip<<','<<in.pairs.size()<<','<<in.prepareMs<<','
        <<ms(t1-t0)<<','<<ms(t2-t1)<<','<<ms(t3-t2)<<','<<ms(t4-t3)<<','<<double(ns)/1e6<<','<<ms(t5-restoreBegin)<<','<<ms(t5-t0)<<'\n';
      // gpu_elapsed overlaps CPU readback waiting; it must not be added to the wall phases.
    }
  }
  ~Impl(){
    Current previous;
    if(context&&wglMakeCurrent(dc,context)){if(timer&&glDeleteQueries)glDeleteQueries(1,&timer);if(glDeleteBuffers)glDeleteBuffers(10,buffers);if(program&&glDeleteProgram)glDeleteProgram(program);wglMakeCurrent(nullptr,nullptr);wglDeleteContext(context);}
    if(dc&&window)ReleaseDC(window,dc);if(window)DestroyWindow(window);
  }
};
#else
struct FaceContactGpu::Impl {std::string renderer;void init(){throw std::runtime_error("16-2 GPU backend currently requires Windows WGL");}void run(const FaceContactGpuInput&,std::vector<FaceContactGpuInput::F4>&){}};
#endif
FaceContactGpu::FaceContactGpu():impl(new Impl){impl->init();}
FaceContactGpu::~FaceContactGpu()=default;
void FaceContactGpu::run(const FaceContactGpuInput& i,std::vector<FaceContactGpuInput::F4>& o){impl->run(i,o);}
const std::string& FaceContactGpu::renderer()const{return impl->renderer;}
