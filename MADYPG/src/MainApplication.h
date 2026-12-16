#ifndef __MAINAPPLICATION__H__
#define __MAINAPPLICATION__H__

#include <Corrade/Containers/Optional.h>
#include <Corrade/PluginManager/Manager.h>
#include <Corrade/Utility/Arguments.h>
#include <Corrade/Utility/Directory.h>
#include <Corrade/Utility/Resource.h>
#include <Magnum/DebugTools/FrameProfiler.h>
#include <Magnum/GL/DefaultFramebuffer.h>
#include <Magnum/GL/Framebuffer.h>
#include <Magnum/GL/Mesh.h>
#include <Magnum/GL/MultisampleTexture.h>
#include <Magnum/GL/Renderbuffer.h>
#include <Magnum/GL/Renderer.h>
#include <Magnum/GL/Texture.h>
#include <Magnum/GL/TextureFormat.h>
#include <Magnum/ImageView.h>
#include <Magnum/Math/Color.h>
#include <Magnum/Math/Matrix3.h>
#include <Magnum/Math/Matrix4.h>
#include <Magnum/MeshTools/Compile.h>
#include <Magnum/PixelFormat.h>
#include <Magnum/Platform/Sdl2Application.h>
#include <Magnum/Primitives/Axis.h>
#include <Magnum/Trade/AbstractImporter.h>
#include <Magnum/Trade/ImageData.h>
#include <Magnum/Trade/MeshData.h>
#include <imgui.h>
#include <Magnum/Shaders/Flat.h>

#include <Magnum/ImGuiIntegration/Context.hpp>
#include <memory>
#include <random>

#include "arcball/ArcBall.h"
#include "dependencies/imfilebrowser/imfilebrowser.h"
#include "render/MeshDrawable.h"
#include "render/ObsMeshDrawable.h"
#include "render/YarnDrawable.h"
#include "render/render_definitions.h"
#include "render/shaders/GroundShader.h"
#include "render/shaders/MeshShader.h"
#include "render/shaders/ObsMeshShader.h"
#include "render/shaders/SsaoApplyShader.h"
#include "render/shaders/SsaoShader.h"
#include "render/shaders/YarnShader.h"
#include "utils/debug_includes.h"
#include "utils/FpsRecorder.h"
#include "yarns/YarnMapper.h"

namespace Magnum {

using namespace Math::Literals;

class MainApplication : public Platform::Application {
 public:
  explicit MainApplication(const Arguments &arguments);

  struct ApplicationSettings {
  } _settings;

 private:
  void drawEvent() override;
  void startFpsRecording();
  FpsRecorder _fpsRecorder;
  std::string _fpsOutputDir = "fps_logs", _fpsError;
  unsigned _fpsGeneration = 0;
  void saveDebugSnapshot();
  void drawDebugWorkbench();
  void prepareCollisionOverlay();
  void updateYarnCollisionOverlay();
  bool _showYarnCollision=true;
  int _yarnCollisionFrame=-1;
  size_t _yarnCollisionInside=0, _yarnCollisionContact=0, _yarnCollisionUnknown=0;
  Shaders::Flat3D _yarnCollisionShader{NoCreate};
  GL::Buffer _yarnCollisionVertices{NoCreate}, _yarnCollisionIndices{NoCreate};
  GL::Mesh _yarnCollisionMesh{NoCreate};
  bool _showCollision=false, _collisionReady=false;
  double _collisionTolerance=0.005;
  Shaders::Flat3D _collisionShader{NoCreate};
  GL::Buffer _collisionSurfaceBuffer{NoCreate}, _collisionBoundaryBuffer{NoCreate};
  GL::Mesh _collisionSurface{NoCreate}, _collisionBoundary{NoCreate};
  void beginDebugSession();
  void writeDebugConfig();
  std::string captureDirectory() const;
  bool _debugMode = true, _hiddenDebug = false, _batchMode = false;
  bool _autoCapture = true, _captureInitial = true, _renderDirty = true;
  int _runUntil = -1, _runCount = 100, _sessionIndex = -1;
  int _sequenceStart = 1, _draftSequenceStart = 1;
  int _physicsSequence = 0, _draftSequenceIndex = 0;
  int _debugIterations = 25, _draftIterations = 25;
  float _draftForce = 0, _draftDt = 0.001f, _draftFriction = 0.1f;
  std::vector<int> _captureFrames;
  std::string _sessionDir, _configStatus;

  int _debugFrames = 300, _saveEvery = 10, _saveSequence = 0;
  float _guiForce = 0;
  int _selectedScene = -1;
  float _debugForce = 0, _debugDt = 0.001f, _debugFriction = 0.1f;
  std::string _outputDir = "debug_output", _saveStatus;


  void viewportEvent(ViewportEvent &event) override;

  void keyPressEvent(KeyEvent &event) override;
  void keyReleaseEvent(KeyEvent &event) override;

  void mousePressEvent(MouseEvent &event) override;
  void mouseReleaseEvent(MouseEvent &event) override;
  void mouseMoveEvent(MouseMoveEvent &event) override;
  void mouseScrollEvent(MouseScrollEvent &event) override;
  void textInputEvent(TextInputEvent &event) override;

  void setupFramebuffer(const Vector2i &size);
  void drawGUIStats();
  void drawGUISettings();
  void drawGUIRender();
  void drawGUISliders();
  void drawGUISimple();

  void reset_simulation();

  int _target_num_yarnMappers = 1;
  std::vector<YarnDrawable> _yarnDrawable;
  std::vector<MeshDrawable<MeshShader>> _meshdrawables;
  std::vector<std::vector<ObsMeshDrawable<ObsMeshShader>>> _obsmeshdrawables;
  std::vector<std::shared_ptr<YarnMapper>> _yarnMappers;
  std::vector<YarnMapper::Settings> _yarnMapperSettings;
  std::unique_ptr<ImGui::FileBrowser> _fileDialog;
  std::unique_ptr<ImGui::FileBrowser> _folderDialog;
  GL::Texture2D _matcapObs{NoCreate};
  GL::Texture2D _matcapMesh{NoCreate};
  GL::Texture2D _matcap{NoCreate};
  GL::Texture2D _clothTexture{NoCreate};
  GL::Texture2D _gridTexture{NoCreate};
  GL::Texture2D _normalMap{NoCreate};
  bool _simple_gui               = false;
  bool _paused                   = false;
  int _pauseAt                   = -1;
  int _frame                     = 0;
  int _min_loop_ms               = 16;
  bool _single_step              = false;
  bool _render_mesh              = false;
  bool _render_yarns             = true;
  bool _render_obstacles         = true;
  bool _render_ground            = false;
  bool _rotate_scene             = false;
  std::string _matcap_file       = "data/textures/matcaps/glossyc.jpg";
  std::string _matcapObs_file    = "data/textures/matcaps/lighting1.jpg";
  std::string _matcapMesh_file   = "data/textures/matcaps/blue.jpg";
  std::string _clothtexture_file = "data/textures/colorgridy.jpg";
  std::string _gridtexture_file  = "data/textures/groundgrid.jpg";
  std::string _normalMap_file = "data/textures/PLY.jpg";
  float _render_radius_mult   = 1.0f;
  float _render_nmtwist       = 1.0f;
  float _render_nmnum         = 4.0f;
  float _render_nmheight      = 0.4f;  // relative to radius
  float _render_nmlen         = 6.0f;  // relative to radius and 1/num
  float _mesh_dz              = 0.0f;
  float _clothUV_scale        = 1.0f;
  Vector2 _clothUV_offset     = Vector2(0.0f);
  Color4 _bgColor             = Color4(1.0f);  // Color4(Color3(0.2f), 1.0f);

  GroundShader _ground{NoCreate};
  MeshShader _meshShader{NoCreate};
  ObsMeshShader _obsMeshShader{NoCreate};
  YarnShader _yarnGeometryShader{NoCreate};
  SsaoApplyShader _ssaoApplyShader{NoCreate};
  SsaoShader _ssaoShader{NoCreate};

  std::unique_ptr<ArcBall> _arcball;
  Matrix4 _projection;
  Deg _proj_fov    = 45.0_degf;
  float _proj_near = 0.01f;
  float _proj_far  = 10.0f;

  GL::Mesh _screenAlignedTriangle{NoCreate};

  GL::Framebuffer _fbo_gbuffer{NoCreate};
  GL::Framebuffer _fbo_ssao{NoCreate};
  GL::Framebuffer _fbo_supersample{NoCreate};

#ifdef MSAA
  GL::MultisampleTexture2D _albedo{NoCreate};
  GL::MultisampleTexture2D _positions{NoCreate};
  GL::MultisampleTexture2D _normals{NoCreate};
  GL::MultisampleTexture2D _depth{NoCreate};
#else
  GL::Texture2D _albedo{NoCreate};
  GL::Texture2D _positions{NoCreate};
  GL::Texture2D _normals{NoCreate};
  GL::Texture2D _depth{NoCreate};
#endif
  GL::Texture2D _occlusion{NoCreate};
  GL::Texture2D _noise{NoCreate};

  /* Profiling */
  DebugTools::GLFrameProfiler _profiler;

#ifdef MSAA
  Float _ao_radius = 0.015f;  // m
  Float _ao_bias   = 0.001f;  // m
  Float _ao_pow    = 1.8f;
#else
  Float _ao_radius = 0.004f;   // m
  Float _ao_bias   = 0.0003f;  // m
  Float _ao_pow    = 2.0f;
#endif
  int _ao_blur_radius    = 0;      // pixels
  float _ao_blur_feature = 25.0f;  // 1/m

  SsaoApplyShader::Flag _ssaoApplyFlag = {};

  ImGuiIntegration::Context _imgui{NoCreate};
};
}  // namespace Magnum

#endif  // __MAINAPPLICATION__H__
