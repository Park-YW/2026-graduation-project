// Fixed-input precision ablation. Never used by the GUI or as a simulation mode.
#include "mesh/SweptFaceContact.h"
#include "dependencies/cnpy/cnpy.h"
#include <fstream>
#include <iostream>
#include <iomanip>
#include <filesystem>
#include <chrono>
template<class T>std::vector<T> load(const std::string&p){auto a=cnpy::npy_load(p);return {a.data<T>(),a.data<T>()+a.num_vals};}
int main(int argc,char**argv){try{
 if(argc!=4)throw std::runtime_error("DATA POSITIONS OUTPUT");
 std::string d=argv[1],dir=argv[3];std::filesystem::create_directories(dir);
 auto x=load<float>(argv[2]);auto f=load<unsigned>(d+"/snapshot_000001/mesh_faces.npy");
 auto ox=load<float>(d+"/obstacle_vertices.npy");auto of=load<unsigned>(d+"/obstacle_faces.npy");
 auto mass=load<double>(d+"/snapshot_000001/particle_mass.npy");
 PBD::ParticleData pd;for(size_t i=0;i<x.size()/3;++i){pd.addVertex(Vector3r(x[i*3],x[i*3+1],x[i*3+2]));pd.setMass(i,Real(mass[i]));}
 SweptFaceContact contact;contact.parallelKernels=true;FaceContactGpuInput input;
 for(size_t i=0;i<f.size();i+=3)contact.addCloth(Eigen::Vector3i(f[i],f[i+1],f[i+2]));
 auto v=[&](unsigned i){return Vector3r(ox[3*i],ox[3*i+1],ox[3*i+2]);};
 for(size_t i=0;i<of.size();i+=3)contact.addObstacle(v(of[i]),v(of[i+1]),v(of[i+2]));
 // Capture a real production input without allowing either precision variant to alter it.
 contact.gpuKernel=[&](const FaceContactGpuInput&i,std::vector<FaceContactGpuInput::F4>&o){input=i;o.assign(i.faces.size()*3,{0,0,0,0});};
 contact.initialize(pd);
 FaceContactGpu gpu;std::vector<FaceContactGpuInput::F4> output;
 std::ofstream csv(dir+"/timings.csv");csv<<"sample,backend_ms\n";
 for(int i=0;i<110;++i){auto t=std::chrono::steady_clock::now();gpu.run(input,output);double ms=std::chrono::duration<double,std::milli>(std::chrono::steady_clock::now()-t).count();if(i>=10)csv<<i-10<<','<<std::setprecision(12)<<ms<<'\n';}
 std::ofstream out(dir+"/output.bin",std::ios::binary);out.write(reinterpret_cast<const char*>(output.data()),output.size()*sizeof(output[0]));
 std::cout<<"faces="<<input.faces.size()<<", pairs="<<input.pairs.size()<<", fixed_input_samples=100\n";
}catch(const std::exception&e){std::cerr<<e.what()<<'\n';return 1;}}
