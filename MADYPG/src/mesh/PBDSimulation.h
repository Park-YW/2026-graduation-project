#ifndef __PBDSIMULATION__H__
#define __PBDSIMULATION__H__

#include <Simulation/CubicSDFCollisionDetection.h>
#include <Simulation/DistanceFieldCollisionDetection.h>
#include <Simulation/SimulationModel.h>

#include "AbstractMeshProvider.h"

// Position-Based Dynamics cloth simulation
class SweptFaceContact;
class PBDSimulation : public AbstractMeshProvider {
 public:
  struct Settings {
    int physicsSequence = 0;
    int sequenceStart = 1;
    int simulationMethod    = 4;
    int bendingMethod       = 2;
    float stiffness[3]      = {0.1f, 0.1f, 0.1f};
    float bending_stiffness = 0.05f;
    float contact_stiffness = 3000.0f;
    int iterations          = 25;  // default 5
    int substeps            = 1;
    float timestep          = 0.001;
    float friction = 0.1f;
    float density           = 0.3;  // doesn't do anything in pbd :(
    float sdf_samples_per_m = 200;
    float gravity[3]        = {0.0f, -25.0f, 0.0f};  // -9.81

  } m_settings;

  PBDSimulation(const Settings& settings);
  ~PBDSimulation();

  // step the simulation
  void update();
  void saveDebugData(const std::string& dir);
  double obstacleDistance(float x, float y, float z) const;
  double collisionTolerance() const { return m_cd2.getTolerance(); }
  std::vector<Mesh::WSVertex> collisionContours(double iso) const;
  // apply force to a (currently hard-coded) selection of vertices
  void applyForce(float fx, float fy, float fz);

 private:
  std::shared_ptr<PBD::SimulationModel> m_model;
  PBD::DistanceFieldCollisionDetection m_cd;
  PBD::CubicSDFCollisionDetection m_cd2;
  std::vector<std::shared_ptr<PBD::CubicSDFCollisionDetection::Grid>> m_rbsdfs;
  std::vector<uint32_t> m_selected;

  std::unique_ptr<SweptFaceContact> faceContact;
  int completedFrames = 0;
  void applySequenceContact(int mode);
  bool loadClothMesh(const std::string& filepath);
  bool loadBoxObstacle(const std::string& filepath);
  bool loadSDFObstacle(const std::string& filepath);
};

#endif  // __PBDSIMULATION__H__