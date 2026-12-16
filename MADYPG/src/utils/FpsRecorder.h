#pragma once
#include <chrono>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <deque>
#include <numeric>
#include <sstream>
#include <stdexcept>
#include <locale>

// One file per reset/new simulation. Pauses break the interval chain, never the run.
// Completion-to-completion FPS includes rendering, capture and loop pacing.
// The first sample after start/pause has no interval and leaves FPS empty.
class FpsRecorder {
 public:
  using Clock = std::chrono::steady_clock;
  using Time = Clock::time_point;
  ~FpsRecorder() { close(); }
  void close() {
    if (stream.is_open()) { stream.flush(); stream.close(); }
    idle(); intervals.clear(); rows=0; fps=0; filename.clear();
  }
  void idle() { previousValid=false; intervals.clear(); fps=0; }
  void start(const std::filesystem::path& root, const std::string& metadata) {
    close(); stream.clear();
    std::filesystem::create_directories(root);
    const auto stamp=std::chrono::duration_cast<std::chrono::microseconds>(
      std::chrono::system_clock::now().time_since_epoch()).count();
    std::filesystem::path dir;
    for (unsigned n=0;;++n) {
      dir=root/("run_"+std::to_string(stamp)+"_"+std::to_string(n));
      if(std::filesystem::create_directory(dir)) break;
    }
    std::ofstream config(dir/"config.json"); config<<metadata<<'\n';config.close();
    if(!config) throw std::runtime_error("Cannot save FPS config");
    filename=std::filesystem::absolute(dir/"fps.csv").string();
    stream.open(dir/"fps.csv"); stream.imbue(std::locale::classic());
    stream<<"sample,simulation_frame,run_elapsed_s,interval_ms,fps,fps_mean_60,frame_work_ms,update_ms,rendered,auto_capture,loop_limit_ms,contact_active\n";
    if(!stream) throw std::runtime_error("Cannot open FPS CSV");
    stream.flush(); epoch=Clock::now();
  }
  void record(int frame,Time begin,Time end,double updateMs,bool rendered,bool capture,int loopMs,bool contactActive) {
    if(!stream.is_open())return;
    const double interval=previousValid?ms(end-previous):0;
    if(interval>0){intervals.push_back(interval);if(intervals.size()>60)intervals.pop_front();
      fps=1000.0*intervals.size()/std::accumulate(intervals.begin(),intervals.end(),0.0);}
    stream<<std::setprecision(12)<<++rows<<','<<frame<<','<<std::chrono::duration<double>(end-epoch).count()<<',';
    if(interval>0) stream<<interval<<','<<1000.0/interval<<','<<fps;
    else stream<<",,";
    stream<<','<<ms(end-begin)<<','<<updateMs<<','<<rendered<<','<<capture<<','<<loopMs<<','<<contactActive<<'\n';
    previous=end;previousValid=true;
    if(rows%60==0)stream.flush();
    if(!stream)throw std::runtime_error("FPS CSV write failed");
  }
  void flush(){if(stream.is_open()){stream.flush();if(!stream)throw std::runtime_error("FPS CSV flush failed");}}
  bool active()const{return stream.is_open();}
  double meanFps()const{return fps;}
  const std::string& path()const{return filename;}
  static double ms(Clock::duration d){return std::chrono::duration<double,std::milli>(d).count();}
 private:
  std::ofstream stream;
  std::string filename;
  Time epoch{},previous{};
  bool previousValid=false;
  unsigned long long rows=0;
  double fps=0;
  std::deque<double> intervals;
};
