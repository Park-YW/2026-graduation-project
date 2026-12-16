#pragma once
#include <array>
#include <vector>
#include <memory>
#include <string>
// Plain packed transfer records; no Eigen alignment assumptions cross the GPU boundary.
struct FaceContactGpuInput {
  using F4 = std::array<float,4>;
  std::vector<F4> oldPosition, position, obstacle0, obstacle1, obstacle2, normal;
  std::vector<std::array<int,4>> faces;
  std::vector<int> starts, pairs;
  bool clip=false;
  double prepareMs=0; // opt-in profiling: CPU packing and candidate lookup
};
// Owns a hidden, isolated OpenGL context. Rendering state is never modified.
// The same backend is used by the GUI and the headless verification runner.
class FaceContactGpu {
 public:
  FaceContactGpu();
  ~FaceContactGpu();
  FaceContactGpu(const FaceContactGpu&)=delete;
  FaceContactGpu& operator=(const FaceContactGpu&)=delete;
  void run(const FaceContactGpuInput&,std::vector<FaceContactGpuInput::F4>&);
  const std::string& renderer() const;
 private:
  struct Impl;
  std::unique_ptr<Impl> impl;
};
