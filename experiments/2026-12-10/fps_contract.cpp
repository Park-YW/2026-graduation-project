#include "../../MADYPG/src/utils/FpsRecorder.h"
#include <iostream>
#include <vector>
#include <cmath>
static void require(bool x,const char* why){if(!x)throw std::runtime_error(why);}
static std::vector<std::string> lines(const std::string& p){std::ifstream f(p);std::vector<std::string> a;std::string s;while(std::getline(f,s))a.push_back(s);return a;}
int main(int argc,char**argv){try{
 require(argc==2,"output path required");FpsRecorder f;
 f.start(argv[1],"{\"test\":true}");const auto first=f.path();auto t=FpsRecorder::Clock::now();
 using namespace std::chrono;
 f.record(1,t,t+milliseconds(10),3,true,false,16,false);
 f.record(2,t+milliseconds(20),t+milliseconds(30),3,true,false,16,false);
 require(std::abs(f.meanFps()-50)<1e-8,"completion interval FPS");
 f.idle();require(f.meanFps()==0,"pause clears display");
 f.record(3,t+hours(1),t+hours(1)+milliseconds(10),3,true,false,16,true);
 f.flush();auto a=lines(first);require(a.size()==4,"one row per simulation step");
 require(a[1].find(",,,,10,3,1,0,16,0")!=std::string::npos,"first interval empty");
 require(a[2].find(",20,50,50,10,3,1,0,16,0")!=std::string::npos,"second interval");
 require(a[3].find(",,,,10,3,1,0,16,1")!=std::string::npos,"pause excluded");
 f.start(argv[1],"{}");require(f.path()!=first,"no overwrite on restart");
 const auto second=f.path();f.record(1,t,t+milliseconds(1),1,false,true,16,false);f.close();
 require(lines(first).size()==4 && lines(second).size()==2,"restart preserves previous run");
 const auto bad=std::filesystem::path(argv[1])/"not_a_directory";{std::ofstream out(bad);out<<"preserve";}
 bool failed=false;try{f.start(bad,"{}");}catch(const std::exception&){failed=true;}
 require(failed,"write failure surfaces");
 std::cout<<"PASS: interval FPS, pause, restart, unique files, flush, write failure\n";
}catch(const std::exception&e){std::cerr<<e.what()<<'\n';return 1;}}
