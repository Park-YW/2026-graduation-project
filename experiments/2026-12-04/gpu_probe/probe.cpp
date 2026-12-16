// Isolated SAT microbenchmark: frozen recorded inputs, no simulation integration.
#include <windows.h>
#include <GL/gl.h>
#include <fstream>
#include <iostream>
#include <iomanip>
#include <vector>
#include <string>
#include <chrono>
#include <algorithm>
#include <stdexcept>
#include <cmath>
#include "CapturedContact.h"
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
GL_FN(void,glUniform1ui,GLint,GLuint);
GL_FN(void,glGenBuffers,GLsizei,GLuint*);
GL_FN(void,glBindBuffer,GLenum,GLuint);
GL_FN(void,glBufferData,GLenum,ptrdiff_t,const void*,GLenum);
GL_FN(void,glBufferSubData,GLenum,ptrdiff_t,ptrdiff_t,const void*);
GL_FN(void,glGetBufferSubData,GLenum,ptrdiff_t,ptrdiff_t,void*);
GL_FN(void,glBindBufferBase,GLenum,GLuint,GLuint);
GL_FN(void,glDispatchCompute,GLuint,GLuint,GLuint);
GL_FN(void,glMemoryBarrier,GLbitfield);
GL_FN(void,glGenQueries,GLsizei,GLuint*);
GL_FN(void,glBeginQuery,GLenum,GLuint);
GL_FN(void,glEndQuery,GLenum);
GL_FN(void,glGetQueryObjectui64v,GLuint,GLenum,unsigned long long*);
#define LOAD(name) name=reinterpret_cast<T_##name>(wglGetProcAddress(#name));if(!name)throw std::runtime_error(#name)
using Clock=std::chrono::steady_clock;
double elapsed(Clock::time_point a){return std::chrono::duration<double,std::milli>(Clock::now()-a).count();}
double median(std::vector<double> a){std::sort(a.begin(),a.end());return a[a.size()/2];}
LRESULT CALLBACK windowProc(HWND w,UINT m,WPARAM a,LPARAM b){return DefWindowProcW(w,m,a,b);}
int main(int argc,char**argv){try{
 if(argc<4)throw std::runtime_error("Usage: probe pairs.bin sat.comp output_prefix");
 std::ifstream f(argv[1],std::ios::binary|std::ios::ate);if(!f)throw std::runtime_error("missing pair file");auto bytes=f.tellg();f.seekg(0);std::vector<float> input(size_t(bytes)/4);f.read(reinterpret_cast<char*>(input.data()),bytes);if(input.size()%45)throw std::runtime_error("bad records");
 size_t total=input.size()/45;
 WNDCLASSW wc={};wc.style=CS_OWNDC;wc.lpfnWndProc=windowProc;wc.hInstance=GetModuleHandleW(nullptr);wc.lpszClassName=L"CodexHiddenSATProbe";RegisterClassW(&wc);
 HWND w=CreateWindowW(wc.lpszClassName,L"SAT diagnostic",WS_OVERLAPPEDWINDOW,0,0,16,16,nullptr,nullptr,wc.hInstance,nullptr); // never shown
 if(!w)throw std::runtime_error("hidden window creation failed");HDC dc=GetDC(w);
 PIXELFORMATDESCRIPTOR pfd={};pfd.nSize=sizeof(pfd);pfd.nVersion=1;pfd.dwFlags=PFD_DRAW_TO_WINDOW|PFD_SUPPORT_OPENGL|PFD_DOUBLEBUFFER;pfd.iPixelType=PFD_TYPE_RGBA;pfd.cColorBits=24;
 int fmt=ChoosePixelFormat(dc,&pfd);if(!fmt||!SetPixelFormat(dc,fmt,&pfd))throw std::runtime_error("pixel format failed");
 HGLRC context=wglCreateContext(dc);if(!context||!wglMakeCurrent(dc,context))throw std::runtime_error("OpenGL context failed");
 std::string renderer=(const char*)glGetString(GL_RENDERER),version=(const char*)glGetString(GL_VERSION);
 LOAD(glCreateShader);LOAD(glShaderSource);LOAD(glCompileShader);LOAD(glGetShaderiv);LOAD(glGetShaderInfoLog);LOAD(glCreateProgram);LOAD(glAttachShader);LOAD(glLinkProgram);LOAD(glGetProgramiv);LOAD(glGetProgramInfoLog);LOAD(glUseProgram);LOAD(glGetUniformLocation);LOAD(glUniform1ui);LOAD(glGenBuffers);LOAD(glBindBuffer);LOAD(glBufferData);LOAD(glBufferSubData);LOAD(glGetBufferSubData);LOAD(glBindBufferBase);LOAD(glDispatchCompute);LOAD(glMemoryBarrier);LOAD(glGenQueries);LOAD(glBeginQuery);LOAD(glEndQuery);LOAD(glGetQueryObjectui64v);
 std::ifstream sf(argv[2]);std::string source((std::istreambuf_iterator<char>(sf)),{});const char* src=source.c_str();GLuint sh=glCreateShader(0x91B9);glShaderSource(sh,1,&src,nullptr);glCompileShader(sh);GLint ok=0;glGetShaderiv(sh,0x8B81,&ok);char log[8192]={};if(!ok){glGetShaderInfoLog(sh,8192,nullptr,log);throw std::runtime_error(log);}
 GLuint prog=glCreateProgram();glAttachShader(prog,sh);glLinkProgram(prog);glGetProgramiv(prog,0x8B82,&ok);if(!ok){glGetProgramInfoLog(prog,8192,nullptr,log);throw std::runtime_error(log);}glUseProgram(prog);
 GLuint buffers[2],query;glGenBuffers(2,buffers);glGenQueries(1,&query);
 const GLenum SSBO=0x90D2,DYNAMIC_COPY=0x88EA,TIME_ELAPSED=0x88BF,QUERY_RESULT=0x8866;
 std::ofstream csv(std::string(argv[3])+".csv");csv<<std::setprecision(10)<<"pairs,cpu_ms,gpu_kernel_ms,gpu_upload_dispatch_readback_ms,flag_mismatches,cpu_capture_mismatches,max_plane_component_error\n";
 for(size_t n:std::vector<size_t>{256,1024,total}){
  if(n>total)continue;
  std::vector<float> cpu(n*5),gpu(n*5);size_t mismatches=0,refMismatch=0;double maxerr=0;
  glBindBuffer(SSBO,buffers[0]);glBufferData(SSBO,n*45*4,input.data(),DYNAMIC_COPY);glBindBufferBase(SSBO,0,buffers[0]);
  glBindBuffer(SSBO,buffers[1]);glBufferData(SSBO,n*5*4,nullptr,DYNAMIC_COPY);glBindBufferBase(SSBO,1,buffers[1]);glUniform1ui(glGetUniformLocation(prog,"count"),GLuint(n));
  auto dispatch=[&](){glDispatchCompute(GLuint((n+127)/128),1,1);glMemoryBarrier(0x2000|0x0200);};
  for(int warm=0;warm<5;warm++)dispatch();glFinish();
  std::vector<double> cpuTimes,kernelTimes,totalTimes;
  for(int trial=0;trial<31;trial++){
   auto t=Clock::now();for(size_t i=0;i<n;i++)SweptFaceContact::evaluateRecord(input.data()+i*45,cpu.data()+i*5);cpuTimes.push_back(elapsed(t));
   glBeginQuery(TIME_ELAPSED,query);dispatch();glEndQuery(TIME_ELAPSED);unsigned long long ns=0;glGetQueryObjectui64v(query,QUERY_RESULT,&ns);kernelTimes.push_back(double(ns)/1e6);
   t=Clock::now();glBindBuffer(SSBO,buffers[0]);glBufferSubData(SSBO,0,n*45*4,input.data());dispatch();glBindBuffer(SSBO,buffers[1]);glGetBufferSubData(SSBO,0,n*5*4,gpu.data());totalTimes.push_back(elapsed(t));
  }
  for(size_t i=0;i<n;i++){
   mismatches+=cpu[i*5]!=gpu[i*5];refMismatch+=cpu[i*5]!=input[i*45+40];
   if(cpu[i*5]&&gpu[i*5])for(int k=1;k<5;k++)maxerr=std::max(maxerr,double(std::abs(cpu[i*5+k]-gpu[i*5+k])));
  }
  GLenum err=glGetError();if(err)throw std::runtime_error("GL error "+std::to_string(err));
  csv<<n<<","<<median(cpuTimes)<<","<<median(kernelTimes)<<","<<median(totalTimes)<<","<<mismatches<<","<<refMismatch<<","<<maxerr<<"\n";
 }
 std::ofstream meta(std::string(argv[3])+"_machine.txt");meta<<"renderer="<<renderer<<"\nOpenGL="<<version<<"\npairs="<<total<<"\n31 trials, median; 5 GPU warmups; CPU single thread; fixed inputs from first-frame mode16-1 frames 35,100,500.\nKernel-only GPU timer excludes transfers; wall time includes upload, dispatch, barrier and synchronous CPU readback. CPU loop includes input unpacking and output packing.\nThis is NOT an integrated simulation benchmark. Shared-vertex writes and serial correction dependencies are NOT parallelized.\n";
 wglMakeCurrent(nullptr,nullptr);wglDeleteContext(context);ReleaseDC(w,dc);DestroyWindow(w);std::cout<<renderer<<" / "<<version<<" / pairs "<<total<<std::endl;return 0;
 }catch(const std::exception&e){std::cerr<<e.what()<<std::endl;return 1;}}
