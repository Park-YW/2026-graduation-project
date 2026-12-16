#include <imgui.h>
#include <imgui_stdlib.h>
#include "MainApplication.h"

#include "io/load_scene.h"
#include "mesh/FaceContactSchedule.h"

#include <iomanip>
#include <sstream>
#include <fstream>
#include <cmath>
#include <stdexcept>
#include <chrono>
#include <cstdlib>
#include <omp.h>
#include <cnpy/cnpy.h>
#include <algorithm>

using namespace Magnum;
using namespace Math::Literals;

void setupTexture(GL::Texture2D &texture, Magnum::Vector2i const &size,
                  GL::TextureFormat format);
void setupTexture(GL::Texture2D &texture, Magnum::Vector2i const &size,
                  GL::TextureFormat format) {
  texture = GL::Texture2D{};
  texture.setMagnificationFilter(GL::SamplerFilter::Linear)
      .setMinificationFilter(GL::SamplerFilter::Linear)
      .setWrapping(GL::SamplerWrapping::ClampToEdge)
      .setStorage(1, format, size);
}
#ifdef MSAA
void setupTexture(GL::MultisampleTexture2D &texture,
                  Magnum::Vector2i const &size, GL::TextureFormat format);
void setupTexture(GL::MultisampleTexture2D &texture,
                  Magnum::Vector2i const &size, GL::TextureFormat format) {
  texture = GL::MultisampleTexture2D{};
  texture.setStorage(MSAA, format, size);
}
#endif

void makeDefaultTexture(GL::Texture2D &tex2D);
void makeDefaultTexture(GL::Texture2D &tex2D) {
  Containers::Array<Vector4> data(Containers::NoInit, 1);
  data[0] = Vector4(1.0f);
  ImageView2D view{PixelFormat::RGBA32F, {1, 1}, data};

  tex2D = GL::Texture2D{};
  tex2D.setMagnificationFilter(GL::SamplerFilter::Linear)
      .setMinificationFilter(GL::SamplerFilter::Linear)
      .setWrapping(GL::SamplerWrapping::Repeat)
      .setStorage(1, GL::TextureFormat::RGBA32F, view.size())
      .setSubImage(0, {}, view);
}

#include <functional>
namespace ImGui {
bool TextBrowser(
    const std::string &label, ImGui::FileBrowser &browser, std::string &txt,
    std::function<void()> onChange = []() {});
bool TextBrowser(const std::string &label, ImGui::FileBrowser &browser,
                 std::string &txt, std::function<void()> onChange) {
  ImGui::PushID(&txt);
  ImGui::PushItemWidth(150);
  if (ImGui::InputText(label.c_str(), &txt,
                       ImGuiInputTextFlags_EnterReturnsTrue)) {
    onChange();
    ImGui::PopItemWidth();
    ImGui::SameLine();
    ImGui::Button(u8"찾기");
    ImGui::PopID();
    return true;
  }
  ImGui::PopItemWidth();
  ImGui::SameLine();
  if (ImGui::Button(u8"찾기")) {
    browser.SetPwd(std::filesystem::path(txt).parent_path());
    browser.Open();
  }
  browser.Display();
  if (browser.HasSelected()) {
    txt = std::filesystem::relative(browser.GetSelected()).string();
    browser.ClearSelected();
    onChange();
    ImGui::PopID();
    return true;
  }
  ImGui::PopID();
  return false;
}
}  // namespace ImGui

bool loadTexture(const std::string &file, GL::Texture2D &tex2D,
                 GL::SamplerWrapping wrapping = GL::SamplerWrapping::Repeat);
bool loadTexture1D(const std::string &file, GL::Texture1D &tex1D,
                   GL::SamplerWrapping wrapping = GL::SamplerWrapping::Repeat);
bool loadTexture(const std::string &file, GL::Texture2D &tex2D,
                 GL::SamplerWrapping wrapping) {
  PluginManager::Manager<Trade::AbstractImporter> manager;
  auto importer = manager.loadAndInstantiate("AnyImageImporter");
  if (!importer || !importer->openFile(file)) {
    ::Debug::error("Couldn't load texture:", file);
    makeDefaultTexture(tex2D);
    return false;
  }
  Containers::Optional<Trade::ImageData2D> image = importer->image2D(0);
  CORRADE_INTERNAL_ASSERT(image);
  if (!image) {
    ::Debug::error("Couldn't load texture image:", file);
    makeDefaultTexture(tex2D);
    return false;
  }
  tex2D = GL::Texture2D();
  tex2D.setWrapping(wrapping)
      .setMagnificationFilter(GL::SamplerFilter::Linear)
      .setMinificationFilter(GL::SamplerFilter::Linear,
                             GL::SamplerMipmap::Linear)
      .setStorage(Math::log2(image->size().min()) + 1,
                  GL::textureFormat(image->format()), image->size())
      .setSubImage(0, {}, *image)
      .generateMipmap();
  return true;
}
bool loadTexture1D(const std::string &file, GL::Texture1D &tex1D,
                   GL::SamplerWrapping wrapping) {
  PluginManager::Manager<Trade::AbstractImporter> manager;
  auto importer = manager.loadAndInstantiate("AnyImageImporter");
  if (!importer || !importer->openFile(file)) {
    ::Debug::error("Couldn't load texture:", file);
    return false;
  }
  Containers::Optional<Trade::ImageData2D> image = importer->image2D(0);
  CORRADE_INTERNAL_ASSERT(image);
  if (!image) {
    ::Debug::error("Couldn't load texture image:", file);
    return false;
  }
  // 1D view on the first row
  ImageView1D image1D{image->format(), image->size().x(), image->data()};
  tex1D = GL::Texture1D();
  tex1D.setWrapping(wrapping)
      .setMagnificationFilter(GL::SamplerFilter::Linear)
      .setMinificationFilter(GL::SamplerFilter::Linear,
                             GL::SamplerMipmap::Linear)
      .setStorage(Math::log2(image1D.size()[0]) + 1,
                  GL::textureFormat(image1D.format()), image1D.size())
      .setSubImage(0, {}, image1D)
      .generateMipmap();
  return true;
}

void MainApplication::reset_simulation() {
  _fpsRecorder.close(); _fpsError.clear(); ++_fpsGeneration;
  _yarnMappers.clear();
  _yarnDrawable.clear();
  _meshdrawables.clear();
  _obsmeshdrawables.clear();
  for (auto &settings : _yarnMapperSettings) {
    if (_debugMode) {
      settings.pbd_settings.timestep = _debugDt;
      settings.pbd_settings.friction = _debugFriction;
      settings.pbd_settings.iterations = _debugIterations;
      settings.pbd_settings.physicsSequence = _physicsSequence;
      settings.pbd_settings.sequenceStart = _sequenceStart;
      settings.repeat_frame = false;
    }
    // generate, copy settings, initialize yarnmapper
    _yarnMappers.emplace_back(std::make_shared<YarnMapper>());
    auto ym        = _yarnMappers.back();
    ym->m_settings = settings;
    ym->initialize();

    // add drawables (yarns, mesh, obstacles)
    _yarnDrawable.emplace_back(_yarnGeometryShader, ym->getVertexBuffer(),
                               ym->getIndexBuffer());

    auto &mesh = ym->getMeshSimulation()->getMesh();
    _meshdrawables.emplace_back(_meshShader, mesh.F, mesh.X);

    _obsmeshdrawables.emplace_back();  // new vector of drawable per obstacle
    auto &obsd = _obsmeshdrawables.back();
    for (const auto &obs : ym->getMeshSimulation()->getObstacles()) {
      obsd.emplace_back(_obsMeshShader);
      obsd.back().setIndices(obs.mesh.F);
      obsd.back().setVertices(obs.mesh.X);
    }
  }

  _collisionReady = false;
  _yarnCollisionFrame = -1;
  _frame = 0;
  _single_step = false;
  _paused = !_batchMode;
  _runUntil = -1;
  _renderDirty = true;
  if (_debugMode) beginDebugSession();
}

MainApplication::MainApplication(const Arguments &arguments)
    : Platform::Application{arguments, NoCreate} {
#ifdef MSAA
  ::Debug::logf("Using %dx MSAA\n", MSAA);
  GL::Renderer::enable(GL::Renderer::Feature::Multisampling);
#endif
#ifdef SUPERSAMPLING
  ::Debug::logf("Using %dx SSAA\n", SUPERSAMPLING);
#endif

  // parse arguments
  int select_scene = -1;
  bool hidden = false, outputSpecified = false;
  for (int i = 1; i < arguments.argc; ++i) {
    std::string a(arguments.argv[i]);
    auto eq = a.find('=');
    auto key = a.substr(0, eq);
    auto val = eq == std::string::npos ? std::string() : a.substr(eq+1);
    if (a == "--collision-overlay") _showCollision = true;
    else if (a == "--hidden") hidden = true;
    else if (a == "--debug") _batchMode = true;
    else if (key == "--outputdir") { _outputDir = val; outputSpecified = true; }
    else if (key == "--fps-outputdir") { if(val.empty())throw std::runtime_error("Empty FPS output directory"); _fpsOutputDir=val; }
    else if (key == "--sequence-start") _sequenceStart = std::stoi(val);
    else if (key == "--physics-sequence") _physicsSequence = physicsSequenceFromName(val);
    else if (key == "--iterations") _debugIterations = std::stoi(val);
    else if (key == "--capture-frames") {
      std::istringstream values(val); std::string frame;
      while (std::getline(values,frame,',')) {
        const int f = std::stoi(frame);
        if (f < 0) throw std::runtime_error("Capture frames must be non-negative");
        _captureFrames.push_back(f);
      }
    }
    else if (key == "--frames") _debugFrames = std::stoi(val);
    else if (key == "--save-every") _saveEvery = std::stoi(val);
    else if (key == "--force") _debugForce = std::stof(val);
    else if (key == "--dt") _debugDt = std::stof(val);
    else if (key == "--friction") _debugFriction = std::stof(val);
    else if (key == "--scene") select_scene = std::stoi(val);
    else if (a.size() && a[0] != '-') select_scene = std::stoi(a);
    else throw std::runtime_error("Unknown argument: " + a);
  }
  if (_debugIterations < 1 || _debugIterations > 1000 || _debugFrames < 1 || _saveEvery < 1 || !std::isfinite(_debugDt) ||
      _debugDt <= 0 || !std::isfinite(_debugForce) || !std::isfinite(_debugFriction) ||
      _debugFriction < 0 || _outputDir.empty())
    throw std::runtime_error("Invalid debug parameters");
  if (!outputSpecified) {
    const auto stamp=std::chrono::duration_cast<std::chrono::milliseconds>(
        std::chrono::system_clock::now().time_since_epoch()).count();
    _outputDir = "debug_runs/session_" + std::to_string(stamp);
  }
  if (hidden) _batchMode = true;
  if (_debugMode) {
    if (select_scene == -1) select_scene = 3;
    if (select_scene != 3) throw std::runtime_error("Debug mode currently supports sock scene 3 only");
    if (std::filesystem::exists(_outputDir))
      throw std::runtime_error("Choose a new output directory to preserve previous results");
  }  

  if (hidden && !_debugMode) throw std::runtime_error("--hidden requires --debug");
  _hiddenDebug = hidden;
  _draftForce = _debugForce; _draftDt = _debugDt;
  if (_physicsSequence < 0 || _physicsSequence > kLastPhysicsSequence) throw std::runtime_error("Invalid physics sequence");
  if (_sequenceStart < 1) throw std::runtime_error("Invalid sequence start");
  _draftSequenceStart = _sequenceStart;
  _draftSequenceIndex = _physicsSequence;
  _draftFriction = _debugFriction; _draftIterations = _debugIterations;
  _selectedScene = select_scene;
  /* Setup window */
  {
    const Vector2 dpiScaling = this->dpiScaling({});
    Configuration conf;
    // conf.setSize({1200, 800}, dpiScaling);
    // conf.setSize({1920, 1080}, dpiScaling);
    conf.setSize({1600, 1000}, dpiScaling);
    conf.setTitle("MADYPG Debug Workbench")
        .setSize(conf.size(), dpiScaling)
        .setWindowFlags(Configuration::WindowFlag::Maximized |
                        // Configuration::WindowFlag::Borderless |
                        Configuration::WindowFlag::Resizable);
    if (hidden) conf.setWindowFlags(Configuration::WindowFlag::Hidden);
    GLConfiguration glConf;
    glConf.setSampleCount(0);
    if (!tryCreate(conf, glConf)) {
      create(conf, glConf.setSampleCount(0));
    }
  }

  GL::Renderer::enable(GL::Renderer::Feature::DepthTest);
  GL::Renderer::enable(GL::Renderer::Feature::FaceCulling);

  /* setup imgui context and proper blending */
  {
    _imgui = ImGuiIntegration::Context(Vector2{windowSize()} / dpiScaling(),
                                       windowSize(), framebufferSize());
    ImGui::SetCurrentContext(_imgui.context());
    auto& io = ImGui::GetIO();
    const char* windowsDir = std::getenv("WINDIR");
    const std::string koreanFont = std::string(windowsDir ? windowsDir : "C:/Windows") + "/Fonts/malgun.ttf";
    if (!std::filesystem::exists(koreanFont))
      throw std::runtime_error("Korean UI requires Windows Malgun Gothic: " + koreanFont);
    io.Fonts->Clear();
    auto* font = io.Fonts->AddFontFromFileTTF(koreanFont.c_str(), 17.0f, nullptr, io.Fonts->GetGlyphRangesKorean());
    if (!font) throw std::runtime_error("Could not load Korean UI font");
    _imgui.relayout(Vector2{windowSize()} / dpiScaling(),windowSize(),framebufferSize());
    for (ImWchar ch : {ImWchar(0xD55C), ImWchar(0xAE00), ImWchar(0xC815), ImWchar(0xC7A5)})
      if (!font->FindGlyphNoFallback(ch)) throw std::runtime_error("Korean UI font is missing required glyphs");
    std::cout << "Korean UI font loaded and glyphs verified" << std::endl;

    GL::Renderer::setBlendEquation(GL::Renderer::BlendEquation::Add,
                                   GL::Renderer::BlendEquation::Add);
    GL::Renderer::setBlendFunction(
        GL::Renderer::BlendFunction::SourceAlpha,
        GL::Renderer::BlendFunction::OneMinusSourceAlpha);
  }

  /* SSAO and other setup */
  {
    _screenAlignedTriangle = GL::Mesh{};
    _screenAlignedTriangle.setCount(3);

    Containers::Array<Vector4> noise(Containers::NoInit, 16);
    std::random_device device;
    std::default_random_engine engine(device());
    // uniform sampling: square
    // std::uniform_real_distribution<float> distr(-1, 1);
    // for (Vector4 &n : noise)
    //   n = Vector4{distr(engine), distr(engine), 0, 0};
    // uniform sampling: circle
    std::normal_distribution<float> ndistr(0.0f, 0.4f);
    for (Vector4 &n : noise) {
      n = Vector4{ndistr(engine), ndistr(engine), 0, 0}.normalized();
    }

    _noise = GL::Texture2D{};
    ImageView2D view{PixelFormat::RGBA32F, {4, 4}, noise};
    _noise.setMagnificationFilter(GL::SamplerFilter::Linear)
        .setMinificationFilter(GL::SamplerFilter::Linear)
        .setWrapping(GL::SamplerWrapping::Repeat)
        .setStorage(1, GL::TextureFormat::RGBA32F, {4, 4})
        .setSubImage(0, {}, view);

    const Range2Di viewport = GL::defaultFramebuffer.viewport();
    const Vector2i vpSize   = viewport.size();

    _fbo_gbuffer = GL::Framebuffer{viewport};
#ifdef MSAA
    _fbo_ssao = GL::Framebuffer{viewport};
#endif

    // #ifdef SUPERSAMPLING
    // GL::defaultFramebuffer.setViewport({{}, vpSize});
    //     _fbo_gbuffer.setViewport({{}, vpSize * SUPERSAMPLING});
    //     _fbo_ssao.setViewport({{}, vpSize * SUPERSAMPLING});
    // #ifdef MSAA
    //     _fbo_ssao = GL::Framebuffer{viewport};
    // #endif
    // setupFramebuffer(vpSize * SUPERSAMPLING);
    // #else
    setupFramebuffer(vpSize);
    // #endif

    _yarnGeometryShader = YarnShader{};
    _meshShader         = MeshShader{};
    _ground             = GroundShader{};
    _obsMeshShader      = ObsMeshShader{};
    _ssaoShader         = SsaoShader{SSAO_SAMPLES};
    _ssaoApplyShader    = SsaoApplyShader{};


    /* Set up the arcball and projection */
    {
      const Vector3 eye =
          2.0f * Vector3(+0.4f, 0.3f, 0.5f);  // Vector3::yAxis(1.0f);
      const Vector3 center{};
      const Vector3 up = Vector3::yAxis();
      ;
      _arcball = std::make_unique<ArcBall>(eye, center, up, 45.0_degf, windowSize());
      _arcball->setLagging(0.85f);

      _projection = Matrix4::perspectiveProjection(
          _proj_fov, Vector2{framebufferSize()}.aspectRatio(), _proj_near,
          _proj_far);
    }
    
    // initial scene setup
    load_scene(select_scene,
               _yarnMapperSettings, _rotate_scene, _render_ground, _ground.dY, _ground.scale, _clothtexture_file, *_arcball.get());

    _folderDialog = std::make_unique<ImGui::FileBrowser>(
        ImGuiFileBrowserFlags_SelectDirectory |
        ImGuiFileBrowserFlags_CloseOnEsc);
    _folderDialog->SetTitle(u8"폴더 선택");
    _fileDialog =
        std::make_unique<ImGui::FileBrowser>(ImGuiFileBrowserFlags_CloseOnEsc);
    _fileDialog->SetTitle(u8"파일 선택");

    reset_simulation();

    // PluginManager::Manager<Trade::AbstractImporter> manager;
    // Trade::AnyImageImporter importer = Trade::AnyImageImporter(manager);
    loadTexture(_matcap_file, _matcap, GL::SamplerWrapping::ClampToEdge);
    loadTexture(_matcapObs_file, _matcapObs, GL::SamplerWrapping::ClampToEdge);
    loadTexture(_matcapMesh_file, _matcapMesh,
                GL::SamplerWrapping::ClampToEdge);
    loadTexture(_clothtexture_file, _clothTexture, GL::SamplerWrapping::Repeat);
    loadTexture(_gridtexture_file, _gridTexture, GL::SamplerWrapping::Repeat);
    // loadTexture1D(_normalMap_file, _normalMap, GL::SamplerWrapping::Repeat);
    loadTexture(_normalMap_file, _normalMap, GL::SamplerWrapping::Repeat);
  }

  _profiler = DebugTools::GLFrameProfiler{
      DebugTools::GLFrameProfiler::Value::FrameTime |
          DebugTools::GLFrameProfiler::Value::GpuDuration |
          DebugTools::GLFrameProfiler::Value::CpuDuration,
      60};

  setSwapInterval(0);                  // 0 no vsync, 1 vsync
  setMinimalLoopPeriod(_min_loop_ms);  // limit fps (default: ~60)
}

void MainApplication::drawEvent() {
  const auto frameBegin=FpsRecorder::Clock::now();
  const auto fpsGeneration=_fpsGeneration;
  const bool sampleCapture=_autoCapture;
  double updateMs=0;
  const bool advancing=!_paused || _single_step;
  if(!advancing) {
    _fpsRecorder.idle();
    try{_fpsRecorder.flush();}catch(const std::exception& e){_fpsError=e.what();_fpsRecorder.close();}
  }
  else if(!_fpsRecorder.active() && _fpsError.empty())startFpsRecording();
  auto finishFps=[&](bool rendered,bool changed) {
    if(!changed || fpsGeneration!=_fpsGeneration)return;
    try {
      _fpsRecorder.record(_frame,frameBegin,FpsRecorder::Clock::now(),updateMs,rendered,sampleCapture,_min_loop_ms,
                          _physicsSequence!=0 && _frame>=_sequenceStart);
      if(_paused || _batchMode)_fpsRecorder.flush();
    } catch(const std::exception& e) { _fpsError=e.what();_fpsRecorder.close();std::cerr<<"FPS: "<<_fpsError<<std::endl; }
  };
  _profiler.beginFrame();
  if (_showCollision && !_collisionReady) prepareCollisionOverlay();
  if (_showCollision && _showYarnCollision && _yarnCollisionFrame != _frame) updateYarnCollisionOverlay();
  if (_captureInitial) {
    _captureInitial = false;
    if (_autoCapture) saveDebugSnapshot();
  }

  // propagate some 'global' settings
  for (size_t i = 1; i < _yarnMapperSettings.size(); ++i) {
    _yarnMapperSettings[i].repeat_frame = _yarnMapperSettings[0].repeat_frame;
  }

  // update simulation
  bool simChanged = false;
  if (!_paused || _single_step) {  // SIM
    const auto updateBegin=FpsRecorder::Clock::now();

    for (size_t i = 0; i < _yarnMappers.size(); ++i) {
      auto ym = _yarnMappers[i];
      if (!ym->isInitialized())
        continue;

      // force update some settings
      ym->m_settings = _yarnMapperSettings[i];

      // Apply once per simulation step, independent of rendering/UI cadence.
      if (_debugMode && !ym->m_settings.repeat_frame)
        ym->applyForce(_debugForce * 3, _debugForce * 0.5f, 0);
      // actual update
      ym->step();

      const auto &mesh = ym->getMeshSimulation()->getMesh();
      // if (ym->getMeshSimulation()->meshIndicesDirty())
      _meshdrawables[i].updateIndexCount(mesh.F.getGPUSize() * 3);
    }

    updateMs=FpsRecorder::ms(FpsRecorder::Clock::now()-updateBegin);
    _single_step = false;
    simChanged   = true;

    if (_pauseAt == _frame)
      _paused = true;

    if (!_yarnMapperSettings[0]
             .repeat_frame)  // NOTE: global setting from 1st entry
      ++_frame;
  }

  if (_showCollision && _showYarnCollision && simChanged) updateYarnCollisionOverlay();
  if (_debugMode && simChanged) {
    const bool runFinished = _runUntil >= 0 && _frame >= _runUntil;
    const bool batchFinished = _batchMode && _frame >= _debugFrames;
    const bool explicitFrame = std::find(_captureFrames.begin(),_captureFrames.end(),_frame) != _captureFrames.end();
    const bool regularFrame = _captureFrames.empty() && (_frame % _saveEvery == 0);
    if (_autoCapture && (explicitFrame || regularFrame || runFinished || batchFinished)) saveDebugSnapshot();
    if (runFinished) { _paused = true; _runUntil = -1; }
    if (batchFinished && _hiddenDebug) { finishFps(false,simChanged);_fpsRecorder.close();_profiler.endFrame(); exit(); return; }
  }
  if (_hiddenDebug) { finishFps(false,simChanged);_profiler.endFrame(); redraw(); return; }
  const bool camChanged = _arcball->updateTransformation();

  GL::defaultFramebuffer.clear(GL::FramebufferClear::Color |
                               GL::FramebufferClear::Depth);
  bool require_redraw = simChanged || camChanged || _renderDirty;
  _renderDirty = false;
  if (require_redraw) {
    Matrix4 tf = _arcball->viewMatrix();

    /* render the scene into g-buffer */
    // ie. render colors, positions, normals as textures to use for SSAO
    _fbo_gbuffer
        .mapForDraw(
            {{YarnShader::AlbedoOutput, GL::Framebuffer::ColorAttachment{0}},
             {YarnShader::PositionsOutput, GL::Framebuffer::ColorAttachment{1}},
             {YarnShader::NormalsOutput, GL::Framebuffer::ColorAttachment{2}}})
        // .clear(GL::FramebufferClear::Depth | GL::FramebufferClear::Color)
        .clearColor(0, _bgColor)
        .clearColor(
            1, Color4(0.0, 0.0, -1000.0,
                      1.0))  // NOTE: using arbitrary -1000 as background depth
        .clearColor(2, Color4(0.0, 0.0, 1.0, 1.0))
        .clearDepth(1.0)
        .bind();

    if (_render_ground) {  // NOTE: before rotating rest of scene
      _ground.bindTexture(_gridTexture);
      _ground.renderQuad(tf, _projection);
    }

    if (_rotate_scene) {
      tf = tf * Matrix4::rotation(Rad(-1.57079632679f), Vector3::xAxis());
    }

    for (size_t i = 0; i < _yarnMappers.size(); ++i) {
      auto ym = _yarnMappers[i];
      if (_render_yarns && ym->isInitialized()) {
        _yarnGeometryShader.bindMatCap(_matcap);
        _yarnGeometryShader.bindClothTexture(_clothTexture);
        _yarnGeometryShader.bindNormalMap(_normalMap);
        _yarnGeometryShader.setProjection(_projection);
        _yarnGeometryShader.setTextureScale(_clothUV_scale);
        _yarnGeometryShader.setTextureOffset(_clothUV_offset);
        _yarnDrawable[i].m_radius   = ym->getRadius() * _render_radius_mult;
        _yarnDrawable[i].m_nmtwist  = _render_nmtwist;
        _yarnDrawable[i].m_nmnum    = _render_nmnum;
        _yarnDrawable[i].m_nmheight = _render_nmheight;
        _yarnDrawable[i].m_nmlen    = _render_nmlen;
        for (auto &yd : _yarnDrawable) yd.draw(tf);
      }

      if (_render_mesh) {
        // for debug rendering only: overwrite mesh shader data with material
        // space
        auto &mesh = ym->getMeshSimulation()->getMesh();
        if (!_yarnMapperSettings[i].shell_map && _render_mesh) {
          // m_mesh.F.
          // draw instead: Fms & U+0
          std::vector<Mesh::WSVertex> tmpX;
          tmpX.reserve(mesh.U.getCPUSize());
          for (const auto &u : mesh.U.cpu()) tmpX.push_back({u.u, u.v, 0});
          std::vector<Mesh::Face> tmpF;
          tmpF.reserve(mesh.Fms.getCPUSize());
          for (const auto &f : mesh.Fms.cpu()) tmpF.push_back(f);
          mesh.X.gpu().setData({tmpX.data(), uint32_t(tmpX.size())});
          mesh.F.gpu().setData({tmpF.data(), uint32_t(tmpF.size())});

          _meshdrawables[i].updateIndexCount(mesh.Fms.getGPUSize() * 3);
        }

        _meshShader.bindMatCap(_matcapMesh);
        _meshShader.setProjection(_projection);
        {  // ad hoc texture implementation
          _meshShader.bindClothTexture(_clothTexture);
          _meshShader.setTextureScale(_clothUV_scale);
          _meshShader.setTextureOffset(_clothUV_offset);
          _meshShader.bindUBuffer(mesh.U.gpu()).bindFmsBuffer(mesh.Fms.gpu());
        }
        GL::Renderer::disable(GL::Renderer::Feature::FaceCulling);
        _meshdrawables[i].draw(tf);
        GL::Renderer::enable(GL::Renderer::Feature::FaceCulling);

        // undo debug render
        if (!_yarnMapperSettings[i].shell_map && _render_mesh) {
          mesh.F.bufferData();
        }
      }

      if (_render_obstacles) {
        _obsMeshShader.bindMatCap(_matcapObs);
        _obsMeshShader.setProjection(_projection);

        const auto &obs = ym->getMeshSimulation()->getObstacles();
        ::Debug::msgassert(
            "Different number of obstacles and obstacle drawables!",
            obs.size() == _obsmeshdrawables[i].size());
        for (size_t j = 0; j < obs.size(); j++) {
          _obsmeshdrawables[i][j].draw(tf, obs[j].transformation);
        }
      }
    }  // end for (yarnmappers)

    // Compute SSAO occlusion from positions and normals
    _ssaoShader.bindNormalTexture(_normals)
        .bindNoiseTexture(_noise)
        .bindPositionTexture(_positions)
        .setProjectionMatrix(_projection)
        .setSampleRadius(_ao_radius)
        .setBias(_ao_bias);

#ifdef MSAA
    _fbo_ssao
        .mapForDraw({{SsaoShader::AmbientOcclusionOutput,
                      GL::Framebuffer::ColorAttachment{0}}})
        .clear(GL::FramebufferClear::Color)
        .bind();

    _ssaoShader.draw(_screenAlignedTriangle);
#else
    _fbo_gbuffer
        .mapForDraw({{SsaoShader::AmbientOcclusionOutput,
                      GL::Framebuffer::ColorAttachment{3}}})
        .clear(GL::FramebufferClear::Color);
    _ssaoShader.draw(_screenAlignedTriangle);
#endif
  }

  // combine color and occlusion for final image
  GL::defaultFramebuffer.bind();
  _ssaoApplyShader.bindAlbedoTexture(_albedo)
      .bindOcclusionTexture(_occlusion)
      .bindPositionTexture(_positions)
      .setAOBlurRadius(_ao_blur_radius)
      .setAOBlurFeature(_ao_blur_feature)
      .setAOPow(_ao_pow)
      .draw(_screenAlignedTriangle);

  if (_showCollision && _collisionReady) {
    GL::defaultFramebuffer.bind();
    Matrix4 view = _arcball->viewMatrix();
    if (_rotate_scene) view = view * Matrix4::rotation(Rad(-1.57079632679f), Vector3::xAxis());
    // Diagnostic X-ray contours: explicitly independent of occlusion by the foot.
    GL::Renderer::disable(GL::Renderer::Feature::DepthTest);
    _collisionShader.setTransformationProjectionMatrix(_projection * view)
        .setColor(Color4(0.0f,0.65f,0.95f,1.0f)).draw(_collisionSurface);
    _collisionShader.setColor(Color4(1.0f,0.35f,0.0f,1.0f)).draw(_collisionBoundary);
    if (_showYarnCollision && _yarnCollisionFrame == _frame)
      _yarnCollisionShader.setTransformationProjectionMatrix(_projection * view)
          .setColor(Color4(1.0f)).draw(_yarnCollisionMesh);
    GL::Renderer::enable(GL::Renderer::Feature::DepthTest);
  }

  // draw GUI on top
  _imgui.newFrame();
  if (ImGui::GetIO().WantTextInput && !isTextInputActive())
    startTextInput();
  else if (!ImGui::GetIO().WantTextInput && isTextInputActive())
    stopTextInput();

  drawDebugWorkbench();
  drawGUIRender();

  _imgui.updateApplicationCursor(*this);

  GL::Renderer::enable(GL::Renderer::Feature::Blending);
  GL::Renderer::enable(GL::Renderer::Feature::ScissorTest);
  GL::Renderer::disable(GL::Renderer::Feature::FaceCulling);
  GL::Renderer::disable(GL::Renderer::Feature::DepthTest);

  _imgui.drawFrame();

  GL::Renderer::enable(GL::Renderer::Feature::DepthTest);
  GL::Renderer::enable(GL::Renderer::Feature::FaceCulling);
  GL::Renderer::disable(GL::Renderer::Feature::ScissorTest);
  GL::Renderer::disable(GL::Renderer::Feature::Blending);

  swapBuffers();

  _profiler.endFrame();
  finishFps(true,simChanged);
  if(_batchMode && _frame>=_debugFrames){_fpsRecorder.close();exit();return;}
  redraw();
}

void MainApplication::startFpsRecording() {
  try {
    const auto* mode=faceContactMode(_physicsSequence);
    std::ostringstream config;config.imbue(std::locale::classic());
    config<<std::setprecision(9)<<"{\"schema_version\":1,\"scene\":"<<_selectedScene
      <<",\"physics_sequence\":"<<_physicsSequence<<",\"mode\":\""<<(mode?mode->name:std::to_string(_physicsSequence))
      <<"\",\"sequence_start\":"<<_sequenceStart<<",\"force\":"<<_debugForce
      <<",\"dt\":"<<_debugDt<<",\"friction\":"<<_debugFriction<<",\"iterations\":"<<_debugIterations
      <<",\"hidden\":"<<(_hiddenDebug?"true":"false")<<",\"loop_limit_ms\":"<<_min_loop_ms
      <<",\"cpu_max_threads\":"<<omp_get_max_threads()<<",\"render_yarns\":"<<(_render_yarns?"true":"false")
      <<",\"render_mesh\":"<<(_render_mesh?"true":"false")<<",\"auto_capture_at_start\":"<<(_autoCapture?"true":"false")
      <<",\"fps_definition\":\"simulation completion intervals including render/capture/pacing; first after start or pause is empty\""
      <<",\"update_ms_definition\":\"YarnMapper step and mesh update; not physics-only; GPU completion not forced\"}";
    _fpsRecorder.start(_fpsOutputDir,config.str());
    std::cout<<"FPS_LOG "<<_fpsRecorder.path()<<std::endl;
  }catch(const std::exception& e){_fpsError=e.what();std::cerr<<"FPS: "<<_fpsError<<std::endl;}
}

void MainApplication::viewportEvent(ViewportEvent &event) {
  const Vector2i fbSize = event.framebufferSize();
  const Vector2i wSize  = event.windowSize();

  GL::defaultFramebuffer.setViewport({{}, fbSize});

#ifdef SUPERSAMPLING
  _fbo_gbuffer.setViewport({{}, fbSize * SUPERSAMPLING});
#ifdef MSAA
  _fbo_ssao.setViewport({{}, fbSize * SUPERSAMPLING});
#endif
#else
  _fbo_gbuffer.setViewport({{}, fbSize});
#ifdef MSAA
  _fbo_ssao.setViewport({{}, fbSize});
#endif
#endif

  _arcball->reshape(wSize);
  _projection = Matrix4::perspectiveProjection(
      _proj_fov, Vector2{framebufferSize()}.aspectRatio(), _proj_near,
      _proj_far);

#ifdef SUPERSAMPLING
  setupFramebuffer(fbSize * SUPERSAMPLING);
#else
  setupFramebuffer(fbSize);
#endif

  _imgui.relayout(Vector2{wSize} / event.dpiScaling(), event.windowSize(),
                  fbSize);
}

void MainApplication::setupFramebuffer(const Vector2i &size) {
  setupTexture(_albedo, size, GL::TextureFormat::RGBA32F);
  setupTexture(_positions, size, GL::TextureFormat::RGBA32F);
  setupTexture(_normals, size, GL::TextureFormat::RGBA32F);
  setupTexture(_occlusion, size, GL::TextureFormat::R32F);
  setupTexture(_depth, size, GL::TextureFormat::DepthComponent32F);

#ifdef MSAA
  _fbo_gbuffer.attachTexture(GL::Framebuffer::BufferAttachment::Depth, _depth)
      .attachTexture(GL::Framebuffer::ColorAttachment{0}, _albedo)
      .attachTexture(GL::Framebuffer::ColorAttachment{1}, _positions)
      .attachTexture(GL::Framebuffer::ColorAttachment{2}, _normals);
#else
  _fbo_gbuffer
      .attachTexture(GL::Framebuffer::BufferAttachment::Depth, _depth, 0)
      .attachTexture(GL::Framebuffer::ColorAttachment{0}, _albedo, 0)
      .attachTexture(GL::Framebuffer::ColorAttachment{1}, _positions, 0)
      .attachTexture(GL::Framebuffer::ColorAttachment{2}, _normals, 0)
      .attachTexture(GL::Framebuffer::ColorAttachment{3}, _occlusion, 0);
#endif
  CORRADE_INTERNAL_ASSERT(
      _fbo_gbuffer.checkStatus(GL::FramebufferTarget::Draw) ==
      GL::Framebuffer::Status::Complete);

#ifdef MSAA
  _fbo_ssao
      // .attachTexture(GL::Framebuffer::ColorAttachment{1}, _positions)
      // .attachTexture(GL::Framebuffer::ColorAttachment{2}, _normals)
      .attachTexture(GL::Framebuffer::ColorAttachment{0}, _occlusion, 0);
  CORRADE_INTERNAL_ASSERT(
      _fbo_gbuffer.checkStatus(GL::FramebufferTarget::Read) ==
      GL::Framebuffer::Status::Complete);
  CORRADE_INTERNAL_ASSERT(_fbo_ssao.checkStatus(GL::FramebufferTarget::Draw) ==
                          GL::Framebuffer::Status::Complete);
  CORRADE_INTERNAL_ASSERT(_fbo_ssao.checkStatus(GL::FramebufferTarget::Read) ==
                          GL::Framebuffer::Status::Complete);
#endif
}

void MainApplication::drawGUIStats() {
  ImGui::SetNextWindowPos(ImVec2(10, 10), ImGuiCond_FirstUseEver);
  ImGui::SetNextWindowSize(ImVec2(270, 300), ImGuiCond_FirstUseEver);
  ImGui::Begin("Stats/Playback");
  constexpr float spacing = 10;
  ImGui::PushStyleVar(ImGuiStyleVar_ItemSpacing, ImVec2(spacing, spacing));
  // ImGui::PushItemWidth(100.0f);

  if (_profiler.isMeasurementAvailable(0)) {
    double fps = 1e9 / _profiler.frameTimeMean();
    ImGui::Text("FPS:    %5.0f", fps);
    // std::string stats = _profiler.statistics();
    // ImGui::TextUnformatted(stats.c_str());
    // ImGui::Separator();
  }
  ImGui::TextUnformatted("Min. Frame Time:");
  ImGui::SameLine();
  ImGui::PushItemWidth(60.0f);
  if (ImGui::DragInt("##Min. Frame", &_min_loop_ms, 1, 4, 100, "%d ms"))
    setMinimalLoopPeriod(_min_loop_ms);
  ImGui::PopItemWidth();

  int Nverts = 0;
  for (const auto ym : _yarnMappers) Nverts += ym->getNumVertices();

  ImGui::Text("# vertices: %s",
              ::Debug::format_locale(Nverts, "en_US.UTF-8").c_str());
  {
    static const std::vector<std::string> labels{
        "mesh: update", "mesh: strains", "yarns: deform", "yarns: map"};
    std::vector<double> times(labels.size(), 0);

    for (const auto ym : _yarnMappers) {
      const auto &timer = ym->m_timer;
      for (size_t j = 0; j < labels.size(); j++) {
        times[j] += 0.001 * timer.getAverage(labels[j]);
      }
    }

    ImGui::PushStyleVar(ImGuiStyleVar_ItemSpacing, ImVec2(10, 4));
    ImGui::Columns(2, NULL, true);
    ImGui::SetColumnWidth(1, 100);
    for (const auto &label : labels) {
      ImGui::TextUnformatted(label.c_str());
    }
    ImGui::NextColumn();
    for (double t : times) {
      ImGui::Text("%8.2f ms", t);
    }
    ImGui::PopStyleVar();
    ImGui::Columns(1);
  }
  if (ImGui::TreeNode("All Timers")) {
    ImGui::PushStyleVar(ImGuiStyleVar_ItemSpacing, ImVec2(10, 4));

    for (size_t i = 0; i < _yarnMappers.size(); ++i) {
      if (ImGui::TreeNode(("yarnmapper" + std::to_string(i)).c_str())) {
        ImGui::Columns(2, NULL, true);
        ImGui::SetColumnWidth(1, 100);
        auto averages          = _yarnMappers[i]->m_timer.getAverageList();
        constexpr double scale = 0.001;
        for (const auto &avg : averages) ImGui::Text("%s", avg.first.c_str());
        ImGui::NextColumn();
        for (const auto &avg : averages)
          ImGui::Text("%8.2f ms", scale * avg.second);
        ImGui::PopStyleVar();
        ImGui::Columns(1);
      }
      ImGui::TreePop();
    }
    ImGui::TreePop();
  }

  ImGui::Separator();  // Playback

  ImGui::Text("Frame: %d", _frame);
  ImGui::Checkbox("[P]ause", &_paused);
  ImGui::SameLine();
  if (ImGui::Button("[S]tep")) {
    _single_step = true;
    _paused      = true;
  }
  ImGui::SameLine();
  if (ImGui::Button("[R]eset")) {
    reset_simulation();
  }
  // ImGui::SameLine();
  // ImGui::PushItemWidth(30.0f);
  // ImGui::DragInt("pause@", &_pauseAt, 1, -1, 1000);
  // ImGui::PopItemWidth();
  ImGui::Checkbox(
      "Repeat Frame [Space]",
      &_yarnMapperSettings[0]
           .repeat_frame);  // NOTE using 1st yarnmapper for global setting

  // ImGui::PopItemWidth();
  ImGui::PopStyleVar();
  ImGui::End();
}

void MainApplication::drawGUISettings() {
  ImGui::SetNextWindowPos(ImVec2(10, 320), ImGuiCond_FirstUseEver);
  ImGui::SetNextWindowSize(ImVec2(270, 550), ImGuiCond_FirstUseEver);
  ImGui::Begin("Animation Settings");
  constexpr float spacing = 10;
  ImGui::PushStyleVar(ImGuiStyleVar_ItemSpacing, ImVec2(spacing, spacing));
  ImGui::PushItemWidth(100.0f);

  //
  ImGui::SliderInt("Num YarnMappers", &_target_num_yarnMappers, 1, 3);
  if (_target_num_yarnMappers >= 1) {
    _yarnMapperSettings.resize(_target_num_yarnMappers, _yarnMapperSettings[0]);
  }

  for (size_t i = 0; i < _yarnMapperSettings.size(); ++i) {
    ImGuiTreeNodeFlags flags = (i == 0) ? ImGuiTreeNodeFlags_DefaultOpen : 0;
    if (ImGui::TreeNodeEx(("yarnmapper" + std::to_string(i)).c_str(), flags)) {
      auto &settings = _yarnMapperSettings[i];

      // ImGui::Checkbox("Flat Normals", &settings.flat_normals);
      // ImGui::Checkbox("Flat Strains", &settings.flat_strains);
      // ImGui::Checkbox("Def.SameTri", &settings.default_same_tri);
      // if (settings.flat_normals) {
      //   ImGui::PushStyleVar(ImGuiStyleVar_Alpha, ImGui::GetStyle().Alpha *
      //   0.5f);
      // }
      // ImGui::Checkbox("Shepard Weights", &settings.shepard_weights);
      // if (settings.flat_normals)
      //   ImGui::PopStyleVar();
      ImGui::DragFloat("Min. length", &settings.min_yarn_length_per_r, 0.1f,
                       0.0f, 100.0f, "%.1f R");
      ImGui::SliderFloat("Deform Ref.", &settings.deform_reference, 0.0f, 1.0f);
      ImGui::SliderFloat("Lin. Bending", &settings.linearized_bending, 0.0f,
                         1.0f);
      ImGui::Checkbox("Shell Map", &settings.shell_map);
      ImGui::DragFloat("Phong", &settings.phong_deformation, 0.01f, 0.0f, 1.0f);
      ImGui::DragFloat("SVDClamp", &settings.svdclamp, 0.01f, 0.0f, 1.0f);
      ImGui::Checkbox("GPU", &settings.gpu_compute);
      // ImGui::Checkbox("DBG", &settings.debug_toggle);

      ImGui::TextBrowser("##txt", *_folderDialog.get(), settings.modelfolder);

      static int elem                = settings.provider_type;
      static constexpr auto count    = YarnMapper::Settings::Provider::COUNT;
      const char *elems_names[count] = {"ObjSeq", "BinSeq", "PBD"};
      const char *elem_name =
          (elem >= 0 && elem < count) ? elems_names[elem] : "Unknown";
      if (ImGui::SliderInt("Input Method", &elem, 0, count - 1, elem_name))
        settings.provider_type =
            static_cast<YarnMapper::Settings::Provider>(elem);

      ImGui::Indent();
      if (settings.provider_type == YarnMapper::Settings::Provider::ObjSeq) {
        ImGui::TextBrowser("##txt", *_folderDialog.get(),
                           settings.objseq_settings.folder);
        ImGui::Checkbox("Const UV",
                        &settings.objseq_settings.constant_material_space);
        ImGui::DragFloat(u8"배율", &settings.objseq_settings.scale, 0.01f, 0.01f,
                         10.0f);
      } else if (settings.provider_type ==
                 YarnMapper::Settings::Provider::BinSeq) {
        ImGui::TextBrowser("##txt", *_fileDialog.get(),
                           settings.binseq_settings.filepath);
        ImGui::DragFloat(u8"배율", &settings.binseq_settings.scale, 0.01f, 0.01f,
                         10.0f);
      } else {
        ImGui::SliderInt("MethodS", &settings.pbd_settings.simulationMethod, 0,
                         4);
        ImGui::SliderInt("MethodB", &settings.pbd_settings.bendingMethod, 0, 2);
        ImGui::DragFloat3("Stiffness", settings.pbd_settings.stiffness, 0.001f,
                          0.0f, 10.0f);
        ImGui::DragFloat("Bending", &settings.pbd_settings.bending_stiffness,
                         0.001f, 0.0f, 10.0f);
        ImGui::DragInt("Iterations", &settings.pbd_settings.iterations, 1, 1,
                       100);
        ImGui::SliderInt("Substeps", &settings.pbd_settings.substeps, 1, 20);
        ImGui::DragFloat("dt", &settings.pbd_settings.timestep, 0.001f, 0.0001f,
                         1.0f);
        ImGui::DragFloat("Density", &settings.pbd_settings.density, 0.01f, 0.0f,
                         10.0f);
        ImGui::DragFloat3("Gravity", settings.pbd_settings.gravity, 0.01f,
                          -10.0f, 10.0f);
      }
      ImGui::Unindent();
      ImGui::TreePop();
    }
  }  // end for (yarnmappers)

  ImGui::PopItemWidth();
  ImGui::PopStyleVar();
  ImGui::End();
}

void MainApplication::drawGUIRender() {
  ImGui::SetNextWindowPos(ImVec2(ImGui::GetIO().DisplaySize.x - 380 - 10, 10),
                          ImGuiCond_FirstUseEver);
  ImGui::SetNextWindowSize(ImVec2(380, 850), ImGuiCond_FirstUseEver);
  ImGui::Begin(u8"화면 설정 (Render Options)");
  constexpr float spacing = 10;
  ImGui::PushStyleVar(ImGuiStyleVar_ItemSpacing, ImVec2(spacing, spacing));
  ImGui::PushItemWidth(100.0f);

  ImGui::TextUnformatted(u8"표시 설정 (물리 계산에는 영향 없음)");

  if (ImGui::Button(u8"셰이더 다시 읽기 (Reload)")) {
    Utility::Resource::overrideGroup("ssao-data",
                                     "src/render/shaders/resources.conf");
    _ssaoShader         = SsaoShader{SSAO_SAMPLES};
    _ssaoApplyShader    = SsaoApplyShader{_ssaoApplyFlag};
    _yarnGeometryShader = YarnShader{};
    _meshShader         = MeshShader{};
    _ground             = GroundShader{};
    _obsMeshShader      = ObsMeshShader{};

    Utility::Resource::overrideGroup("compute-shaders",
                                     "src/yarns/shaders/resources.conf");
    for (auto ym : _yarnMappers) ym->reloadShaders();
  }

  if (ImGui::CollapsingHeader(u8"카메라 (Camera)")) {
    ImGui::Indent();
    float params[2] = {_proj_near, _proj_far};
    if (ImGui::DragFloat2(u8"근거리/원거리", params, 0.01f, 0.001f, 20.0f)) {
      _proj_near  = params[0];
      _proj_far   = params[1];
      _projection = Matrix4::perspectiveProjection(
          _proj_fov, Vector2{framebufferSize()}.aspectRatio(), _proj_near,
          _proj_far);
    }

    if (ImGui::Button(u8"카메라 초기화"))
      _arcball->reset();
    ImGui::SameLine();
    static bool lagging = true;
    if (ImGui::Checkbox(u8"부드러운 카메라 이동", &lagging)) {
      _arcball->setLagging(float(lagging) * 0.75f);
    }

    ImGui::TextUnformatted(u8"시점 전환: [1] [2] [3] (+ 조합키)");

    ImGui::Unindent();
  }

  if (ImGui::CollapsingHeader(u8"주변 음영 (SSAO)" /*, ImGuiTreeNodeFlags_DefaultOpen*/)) {
    ImGui::Indent();
    {
      float val = _ao_radius * 100.0f;
      if (ImGui::SliderFloat(u8"반경 (cm)", &val, 0.001f, 5.0f))
        _ao_radius = val * 0.01f;
    }
    {
      float val = _ao_bias * 100.0f;
      if (ImGui::SliderFloat(u8"음영 보정 (cm)", &val, 0.001f, 0.5f))
        _ao_bias = val * 0.01f;
    }
    ImGui::PushStyleVar(ImGuiStyleVar_Alpha, ImGui::GetStyle().Alpha * 0.5f);
    ImGui::SliderInt(u8"흐림 반경", &_ao_blur_radius, 0, 5);
    //  (ImGui::DragFloat("blur feature (cm)", &_ao_blur_feature, 0.01f,
    //  0.0f,100.0f,"%.2e"));
    {
      float val = _ao_blur_feature * 0.01f;
      if (ImGui::SliderFloat(u8"경계 보존 (1/cm)", &val, 0.0f, 50.0f))
        _ao_blur_feature = val * 100.0f;
    }
    ImGui::PopStyleVar();
    ImGui::SliderFloat(u8"강도", &_ao_pow, 0.0f, 10.0f);

    static bool drawOcclusion = false;
    if (ImGui::Checkbox(u8"음영 계수 보기", &drawOcclusion)) {
      if (drawOcclusion)
        _ssaoApplyFlag = SsaoApplyShader::Flag::DrawAmbientOcclusion;
      else
        _ssaoApplyFlag = {};
      _ssaoApplyShader = SsaoApplyShader{_ssaoApplyFlag};
    }

    ImGui::Unindent();
  }
  if (ImGui::CollapsingHeader(u8"실 (Yarns)", ImGuiTreeNodeFlags_DefaultOpen)) {
    ImGui::Indent();
    ImGui::Checkbox(u8"실 표시 [Y]", &_render_yarns);

    ImGui::DragFloat(u8"실 반경 배율", &_render_radius_mult, 0.01f, 0.0f,
                     2.0f);

    ImGui::TextBrowser(u8"재질 (MatCap)##Y", *_fileDialog.get(), _matcap_file, [&]() {
      loadTexture(_matcap_file, _matcap, GL::SamplerWrapping::ClampToEdge);
      _yarnGeometryShader.bindMatCap(_matcap);
    });
    static bool _rep = true;
    ImGui::TextBrowser(u8"텍스처##Y", *_fileDialog.get(), _clothtexture_file,
                       [&]() {
                         loadTexture(_clothtexture_file, _clothTexture,
                                     _rep ? GL::SamplerWrapping::Repeat
                                          : GL::SamplerWrapping::ClampToEdge);
                         _yarnGeometryShader.bindClothTexture(_clothTexture);
                       });
    ImGui::SameLine();
    ImGui::Checkbox(u8"반복", &_rep);
    ImGui::DragFloat(u8"UV 배율", &_clothUV_scale, 0.1f, 0.0f, 100.0f);
    ImGui::DragFloat2(u8"UV 이동", _clothUV_offset.data(), 0.1f, -10.0f, 10.0f);

    if (ImGui::TreeNode(u8"실 가닥/섬유 질감")) {
      ImGui::DragFloat(u8"꼬임 (*r)", &_render_nmtwist, 0.1f, 0.0f, 10.0f);
      static int nply = int(_render_nmnum);
      if (ImGui::SliderInt(u8"가닥 수", &nply, 1, 10)) {
        _render_nmnum = nply;
      }
      ImGui::DragFloat(u8"높이 (*R)", &_render_nmheight, 0.01f, 0.0f, 2.0f);
      ImGui::DragFloat(u8"길이", &_render_nmlen, 0.1f, 0.0f, 20.0f);
      ImGui::TreePop();
    }

    ImGui::Unindent();
  }

  if (ImGui::CollapsingHeader(u8"장애물 (Obstacle)", ImGuiTreeNodeFlags_DefaultOpen)) {
    ImGui::Indent();
    ImGui::Checkbox(u8"장애물 표시 [O]", &_render_obstacles);

    ImGui::TextBrowser(u8"재질 (MatCap)##O", *_fileDialog.get(), _matcapObs_file, [&]() {
      loadTexture(_matcapObs_file, _matcapObs,
                  GL::SamplerWrapping::ClampToEdge);
      _obsMeshShader.bindMatCap(_matcapObs);
    });

    ImGui::Unindent();
  }
  if (ImGui::CollapsingHeader(u8"천 메시 (Cloth Mesh)", ImGuiTreeNodeFlags_DefaultOpen)) {
    ImGui::Indent();
    ImGui::Checkbox(u8"천 메시 표시 [M]", &_render_mesh);

    ImGui::TextBrowser(u8"재질 (MatCap)##M", *_fileDialog.get(), _matcapMesh_file,
                       [&]() {
                         loadTexture(_matcapMesh_file, _matcapMesh,
                                     GL::SamplerWrapping::ClampToEdge);
                         _meshShader.bindMatCap(_matcapMesh);
                       });

    ImGui::Unindent();
  }

  if (ImGui::CollapsingHeader(u8"기타 (Other)", ImGuiTreeNodeFlags_DefaultOpen)) {
    ImGui::Indent();

    {
      ImGui::Checkbox(u8"바닥 표시 [G]", &_render_ground);
      ImGui::DragFloat(u8"높이", &_ground.dY, 0.01f, -10.0f, 10.0f);
      ImGui::DragFloat(u8"배율", &_ground.scale, 0.01f, 0.001f, 1000.0f);
    }

    ImGui::Checkbox(u8"장면 방향 전환 [F]", &_rotate_scene);

    {
      static float col[3] = {_bgColor.r(), _bgColor.g(), _bgColor.b()};
      if (ImGui::ColorEdit3(u8"배경색", col)) {
        _bgColor = Color4(col[0], col[1], col[2], 1.0f);
        // GL::Renderer::setClearColor(_bgColor);
      }
    }
    ImGui::Unindent();
  }

  ImGui::PopItemWidth();
  ImGui::PopStyleVar();
  ImGui::End();
}

void MainApplication::drawGUISimple() {
  ImGui::PushStyleVar(ImGuiStyleVar_ItemSpacing, ImVec2(10, 10));
  ImGui::PushStyleColor(ImGuiCol_ResizeGrip, ImVec4(1, 1, 1, 0));
  ImGui::PushStyleColor(ImGuiCol_Text, ImVec4(0, 0, 0, 1));
  ImGui::PushStyleColor(ImGuiCol_FrameBg, ImVec4(0.9, 0.9, 0.9, 1));
  ImGui::PushStyleColor(ImGuiCol_FrameBgHovered, ImVec4(0.9, 0.9, 0.9, 1));
  ImGui::PushStyleColor(ImGuiCol_FrameBgActive, ImVec4(0.9, 0.9, 0.9, 1));
  ImGui::PushStyleColor(ImGuiCol_WindowBg, ImVec4(1, 1, 1, 0.6));
  ImGui::PushStyleColor(ImGuiCol_Border, ImVec4(1, 1, 1, 0));

  static const ImGuiWindowFlags window_flags =
      ImGuiWindowFlags_NoTitleBar | ImGuiWindowFlags_AlwaysAutoResize;
  static bool open_ptr = true;

  ImGui::Begin("##simple", &open_ptr, window_flags);
  ImGui::SetWindowFontScale(1.5);

  int Nverts = 0;
  for (const auto ym : _yarnMappers) Nverts += ym->getNumVertices();
  ImGui::Text("# vertices: %s",
              ::Debug::format_locale(Nverts, "en_US.UTF-8").c_str());

  double total_ms_meshupdate = 0;
  double total_ms_ours       = 0;

  static const std::vector<std::string> labels{"mesh: strains", "yarns: deform",
                                               "yarns: map"};
  for (const auto ym : _yarnMappers) {
    const auto &timer = ym->m_timer;
    for (size_t j = 0; j < labels.size(); j++) {
      total_ms_ours += 0.001 * timer.getAverage(labels[j]);
    }
    total_ms_meshupdate += 0.001 * timer.getAverage("mesh: update");
  }

  ImGui::Text("Yarn Animation: %5.2f ms / frame", total_ms_ours);

  bool include_pbd = false;
  for (size_t i = 0; i < _yarnMappers.size(); ++i)
    if (_yarnMapperSettings[i].provider_type ==
        YarnMapper::Settings::Provider::PBD) {
      include_pbd = true;
      break;
    }
  if (include_pbd) {
    ImGui::Text("PBD:            %5.2f ms", total_ms_meshupdate);
  }
  ImGui::TextUnformatted("Advanced GUI: [H]");

  ImGui::SetWindowPos(
      ImVec2(ImGui::GetIO().DisplaySize.x - ImGui::GetWindowWidth() - 10, 10),
      ImGuiCond_Always);
      // ImGuiCond_FirstUseEver);

  ImGui::End();

  ImGui::PopStyleColor();
  ImGui::PopStyleColor();
  ImGui::PopStyleColor();
  ImGui::PopStyleColor();
  ImGui::PopStyleColor();
  ImGui::PopStyleColor();
  ImGui::PopStyleColor();  // grab triangle
  ImGui::PopStyleVar();
}

void MainApplication::drawGUISliders() {
  ImGui::PushStyleVar(ImGuiStyleVar_ItemSpacing, ImVec2(10, 10));
  ImGui::PushStyleColor(ImGuiCol_ResizeGrip, ImVec4(1, 1, 1, 0));
  ImGui::PushStyleColor(ImGuiCol_Text, ImVec4(0, 0, 0, 1));
  ImGui::PushStyleColor(ImGuiCol_FrameBg, ImVec4(0.9, 0.9, 0.9, 1));
  ImGui::PushStyleColor(ImGuiCol_FrameBgHovered, ImVec4(0.9, 0.9, 0.9, 1));
  ImGui::PushStyleColor(ImGuiCol_FrameBgActive, ImVec4(0.9, 0.9, 0.9, 1));
  ImGui::PushStyleColor(ImGuiCol_WindowBg, ImVec4(1, 1, 1, 0.6));
  ImGui::PushStyleColor(ImGuiCol_Border, ImVec4(1, 1, 1, 0));

  static const ImGuiWindowFlags window_flags =
      ImGuiWindowFlags_NoTitleBar | ImGuiWindowFlags_AlwaysAutoResize;
  static bool open_ptr = true;

  static const bool slider_deform = true;
  static const bool slider_phong  = false;
  static const bool slider_clamp  = false;

  ImGui::Begin("##interact_force", &open_ptr, window_flags);
  ImGui::SetWindowFontScale(1.5);
  ImGui::PushItemWidth(500.0f);
  // NOTE: hijacking 1st settings for some global things
  float& magn = _guiForce;
  bool include_pbd  = false;
  for (size_t i = 0; i < _yarnMappers.size(); ++i)
    if (_yarnMapperSettings[i].provider_type ==
        YarnMapper::Settings::Provider::PBD) {
      include_pbd = true;
      break;
    }
  if (include_pbd) {
    ImGui::TextUnformatted("     ");
    ImGui::SameLine();
    ImGui::SliderFloat("##force", &magn, 0.0f, 3.0f, "force: x%.2f");
  }
  for (size_t i = 0; i < _yarnMappers.size(); ++i) {
    if (_yarnMapperSettings[i].provider_type ==
        YarnMapper::Settings::Provider::PBD) {
      if (!_debugMode && magn > 0.0001f && !_paused && !_yarnMapperSettings[i].repeat_frame)
        _yarnMappers[i]->applyForce(magn * 3, magn * 0.5f, magn * 0);
    }
  }
  if (slider_deform) {
    ImGui::TextUnformatted("naive");
    ImGui::SameLine();
    // static bool _use_ours = true;
    if (ImGui::SliderFloat("ours##sep",
                           &_yarnMapperSettings[0].deform_reference, 0.0f, 1.0f,
                           "")) {
      // _use_ours = _yarnMapperSettings.deform_reference > 0.001f;
    }
  }
  if (slider_phong) {
    ImGui::TextUnformatted("     ");
    ImGui::SameLine();
    ImGui::SliderFloat("##phong", &_yarnMapperSettings[0].phong_deformation,
                       0.0f, 1.0f, "alpha = %.2f");
  }
  if (slider_clamp) {
    ImGui::TextUnformatted("     ");
    ImGui::SameLine();
    ImGui::SliderFloat("##clamp", &_yarnMapperSettings[0].svdclamp, 0.0f, 1.0f,
                       "lambda_min = %.2f");
  }
  ImGui::PopItemWidth();

  ImGui::SetWindowPos(
      ImVec2((ImGui::GetIO().DisplaySize.x - ImGui::GetWindowWidth()) * 0.5f,
             ImGui::GetIO().DisplaySize.y - ImGui::GetWindowHeight() - 50),
      // ImGuiCond_FirstUseEver);  // ImGuiCond_None
      ImGuiCond_Always);
  ImGui::End();

  // ImGui::Begin("##nsamples", &open_ptr, window_flags);
  // ImGui::SetWindowFontScale(1.5);
  // static int nsamples = 5;
  // bool changed = false;
  // changed |= ImGui::RadioButton("    5 x 5 x 5", &nsamples, 5);
  // changed |= ImGui::RadioButton("    9 x 9 x 9", &nsamples, 9);
  // changed |= ImGui::RadioButton(" 15 x 15 x 15", &nsamples, 15);
  // changed |= ImGui::RadioButton(" 31 x 31 x 31", &nsamples, 31);
  // if (changed)
  //   _yarnMapperSettings.modelfolder =
  //   "data/yarnmodels/num_samples/model_stock_" + std::to_string(nsamples);
  // ImGui::End();

  // ImGui::Begin("##bend", &open_ptr, window_flags);
  // ImGui::SetWindowFontScale(1.5);
  // int toggle = int(_yarnMapper->m_dbg.toggle);
  // bool changed = false;
  // changed |= ImGui::RadioButton("linearized bending", &toggle, 0);
  // changed |= ImGui::RadioButton("        4D bending", &toggle, 1);
  // if (changed)
  //   _yarnMapper->m_dbg.toggle = (toggle > 0);
  // ImGui::End();

  // ImGui::Begin("##slide", &open_ptr, window_flags);
  // ImGui::SetWindowFontScale(1.5);
  // bool toggle = _yarnMapper->m_dbg.toggle;
  // ImGui::Checkbox("Sliding Constraint", &toggle);
  // ImGui::End();

  ImGui::PopStyleColor();
  ImGui::PopStyleColor();
  ImGui::PopStyleColor();
  ImGui::PopStyleColor();
  ImGui::PopStyleColor();
  ImGui::PopStyleColor();
  ImGui::PopStyleColor();  // grab triangle
  ImGui::PopStyleVar();
}

void MainApplication::keyPressEvent(KeyEvent &event) {
  if (_imgui.handleKeyPressEvent(event))
    return;

  bool success;
  std::string fname;
  std::ostringstream framess;

  // key press events, that are only allowed while not editing a text field
  if (!isTextInputActive()) {
    float force_mult = 1.0f;
    if ((event.modifiers() & KeyEvent::Modifier::Shift))
      force_mult *= 10;

    static float cam_scale   = 1.0f;
    constexpr float cam_base = 2.0f;
    float cam_d              = 1.0f;
    if ((event.modifiers() & KeyEvent::Modifier::Ctrl))
      cam_d *= 2.0f;
    if ((event.modifiers() & KeyEvent::Modifier::Alt))
      cam_d *= 0.5f;
    if ((event.modifiers() & KeyEvent::Modifier::Shift))
      cam_d *= cam_d;
    cam_d *= cam_scale;  // zoom for tiny patterns
    cam_d *= cam_base;   // base distance

    switch (event.key()) {
      case KeyEvent::Key::Esc:
        this->exit();
        break;
      case KeyEvent::Key::H:
        _simple_gui = !_simple_gui;
        break;
      // case KeyEvent::Key::D:
      //   _yarnMapper->m_dbg.toggle = !_yarnMapper->m_dbg.toggle;
      //   break;
      case KeyEvent::Key::E:
        std::filesystem::create_directory("export");
        framess << std::setw(6) << std::setfill('0') << _frame;
        // TODO filename by date?
        if ((event.modifiers() & KeyEvent::Modifier::Shift)) {
          ::Debug::log("Exporting Cloth FBX...");
          for (size_t i = 0; i < _yarnMappers.size(); ++i)
            success = _yarnMappers[i]->export2fbx_cloth(
                "export/cloth" + std::to_string(i) + "_" + framess.str() +
                ".fbx");
        } else if ((event.modifiers() & KeyEvent::Modifier::Alt)) {
          ::Debug::log("Exporting Yarns NPY...");
          for (size_t i = 0; i < _yarnMappers.size(); ++i)
            success =
                _yarnMappers[i]->export2npy("export/yarns" + std::to_string(i) +
                                                "_" + framess.str() + "_X.npy",
                                            "export/yarns" + std::to_string(i) +
                                                "_" + framess.str() + "_I.npy",
                                            /*xyz_only=*/true);
        } else {
          ::Debug::log("Exporting Yarns FBX...");
          for (size_t i = 0; i < _yarnMappers.size(); ++i)
            success =
                _yarnMappers[i]->export2fbx("export/yarns" + std::to_string(i) +
                                            "_" + framess.str() + ".fbx");
        }
        ::Debug::log("Result:", success);
        break;
      case KeyEvent::Key::P:
        _paused = !_paused;
        break;
      case KeyEvent::Key::Space:
        _paused = !_paused;
        _runUntil = -1;
        break;
      case KeyEvent::Key::R:
        reset_simulation();
        break;
      case KeyEvent::Key::S:
        _single_step = true;
        _paused      = true;
        break;
      case KeyEvent::Key::M:
        _render_mesh = !_render_mesh;
        break;
      case KeyEvent::Key::O:
        _render_obstacles = !_render_obstacles;
        break;
      case KeyEvent::Key::Y:
        _render_yarns = !_render_yarns;
        break;
      case KeyEvent::Key::F:
        _rotate_scene = !_rotate_scene;
        break;
      // case KeyEvent::Key::T:
      //   _yarnMapperSettings.debug_toggle = !_yarnMapperSettings.debug_toggle;
      //   break;
      case KeyEvent::Key::G:
        if ((event.modifiers() & KeyEvent::Modifier::Alt))
          _yarnMapperSettings[0].gpu_compute =
              !_yarnMapperSettings[0].gpu_compute;
        else
          _render_ground = !_render_ground;
        break;
      case KeyEvent::Key::NumOne:
      case KeyEvent::Key::One:
        _arcball->setViewParameters(cam_d * Vector3(+0.4f, 0.3f, 0.5f),
                                    Vector3(0), Vector3(0, 1, 0));
        break;
      case KeyEvent::Key::NumZero:
      case KeyEvent::Key::Zero:
      case KeyEvent::Key::NumTwo:
      case KeyEvent::Key::Two:
        _arcball->setViewParameters(cam_d * Vector3(0, 1, 0), Vector3(0),
                                    Vector3(0, 0, -1));
        break;
      case KeyEvent::Key::NumThree:
      case KeyEvent::Key::Three:
        _arcball->setViewParameters(cam_d * Vector3(0, 0, 1), Vector3(0),
                                    Vector3(0, 1, 0));
        break;
      case KeyEvent::Key::NumFour:
      case KeyEvent::Key::Four:
        _arcball->setViewParameters(cam_d * Vector3(+0.2f, 0.5f, 0.5f),
                                    Vector3(0), Vector3(0, 1, 0));
        break;
      default:
        break;
    }
  }
}

void MainApplication::keyReleaseEvent(KeyEvent &event) {
  if (_imgui.handleKeyReleaseEvent(event))
    return;
}

void MainApplication::textInputEvent(TextInputEvent &event) {
  if (_imgui.handleTextInputEvent(event))
    return;
}

void MainApplication::mousePressEvent(MouseEvent &event) {
  if (_imgui.handleMousePressEvent(event))
    return;
  /* Enable mouse capture so the mouse can drag outside of the window */
  /** @todo replace once https://github.com/mosra/magnum/pull/419 is in */
  SDL_CaptureMouse(SDL_TRUE);
  _arcball->initTransformation(event.position());
  event.setAccepted();
  redraw();
}

void MainApplication::mouseReleaseEvent(MouseEvent &event) {
  if (_imgui.handleMouseReleaseEvent(event))
    return;
  /* Disable mouse capture again */
  /** @todo replace once https://github.com/mosra/magnum/pull/419 is in */
  SDL_CaptureMouse(SDL_FALSE);
}

void MainApplication::mouseMoveEvent(MouseMoveEvent &event) {
  if (_imgui.handleMouseMoveEvent(event))
    return;
  if (!event.buttons())
    return;

  if (event.modifiers() & MouseMoveEvent::Modifier::Shift)
    _arcball->translate(event.position());
  else
    _arcball->rotate(event.position());

  event.setAccepted();
  redraw();
}

void MainApplication::mouseScrollEvent(MouseScrollEvent &event) {
  if (_imgui.handleMouseScrollEvent(event)) {
    /* Prevent scrolling the page */
    event.setAccepted();
    return;
  }

  Float delta = event.offset().y();

  if (event.modifiers() & MouseMoveEvent::Modifier::Shift)
    delta *= 0.5f;
  if (Math::abs(delta) < 1.0e-2f)
    return;

  _arcball->zoom(delta * 0.1f);

  event.setAccepted();
  redraw();
}

MAGNUM_APPLICATION_MAIN(Magnum::MainApplication)

void MainApplication::saveDebugSnapshot() {
  try {
    std::ostringstream name;
    name << captureDirectory() << "/snapshot_" << std::setw(6) << std::setfill('0') << _saveSequence++;
    while (std::filesystem::exists(name.str())) {
      name.str(""); name.clear();
      name << captureDirectory() << "/snapshot_" << std::setw(6) << std::setfill('0') << _saveSequence++;
    }
    const auto dir = name.str();
    std::filesystem::create_directories(dir);
    for (size_t i=0; i<_yarnMappers.size(); ++i) {
      const auto sub = dir + "/mapper_" + std::to_string(i);
      std::filesystem::create_directories(sub);
      _yarnMappers[i]->saveDebugData(sub);
    }
    std::ofstream meta(dir + "/metadata.json");
    meta << std::setprecision(9) << "{\"frame\":" << _frame
         << ",\"debug_mode\":" << (_debugMode ? "true" : "false")
         << ",\"force_multiplier\":" << (_debugMode ? _debugForce : _guiForce)
         << ",\"dt\":" << _yarnMapperSettings[0].pbd_settings.timestep
         << ",\"friction\":" << _yarnMapperSettings[0].pbd_settings.friction
         << ",\"initialization_steps\":1,\"scene\":" << _selectedScene << "}";
    if (!meta) throw std::runtime_error("metadata write failed");

    writeDebugConfig();
    const bool first = !std::filesystem::exists(_sessionDir + "/timeline.csv");
    std::ofstream timeline(_sessionDir + "/timeline.csv",std::ios::app);
    if(first) timeline << "frame,snapshot,cloth_inside,cloth_valid,cloth_min_sdf,yarn_inside,yarn_valid,yarn_min_sdf,nonfinite_positions\n";
    const auto& summary=_yarnMappers[0]->debugSummary;
    timeline << std::setprecision(12) << _frame << ',' << std::filesystem::path(dir).filename().string()
      << ',' << summary.clothInside << ',' << summary.clothValid << ',' << summary.clothMin
      << ',' << summary.yarnInside << ',' << summary.yarnValid << ',' << summary.yarnMin
      << ',' << summary.nonfinite << '\n';
    if(!timeline) throw std::runtime_error("Cannot write timeline.csv");
    _saveStatus = u8"저장 완료: " + dir;
    std::cout << _saveStatus << std::endl;
  } catch (const std::exception& e) {
    _saveStatus = std::string(u8"저장 실패: ") + e.what();
    std::cerr << _saveStatus << std::endl;
    if (_batchMode) throw;
    _paused = true;
    _autoCapture = false;
  }
}


std::string MainApplication::captureDirectory() const { return _sessionDir; }

void MainApplication::beginDebugSession() {
  ++_sessionIndex;
  if (_batchMode) _sessionDir = _outputDir;
  else {
    std::ostringstream name;
    name << _outputDir << "/run_" << std::setw(4) << std::setfill('0') << _sessionIndex;
    _sessionDir = name.str();
  }
  std::filesystem::create_directories(_sessionDir);
  _saveSequence = 0;
  _captureInitial = true;
  _saveStatus = u8"준비 완료. 0프레임은 초기화 직후 상태입니다.";
  writeDebugConfig();
  std::cout << "SESSION " << _sessionDir << " paused=" << _paused << std::endl;
}

void MainApplication::writeDebugConfig() {
  std::ofstream config(_sessionDir + "/run_config.json");
  config << std::setprecision(9)
    << "{\"schema_version\":1,\"scene\":3,\"force\":" << _debugForce
    << ",\"dt\":" << _debugDt << ",\"friction\":" << _debugFriction
    << ",\"sequence_start\":" << _sequenceStart
    << ",\"physics_sequence\":" << _physicsSequence
    << ",\"iterations\":" << _debugIterations
    << ",\"frames\":" << (_batchMode ? _debugFrames : std::max(1,_frame))
    << ",\"save_every\":" << _saveEvery << ",\"capture_frames\":[";
  for(size_t i=0;i<_captureFrames.size();++i) {
    if(i) config << ',';
    config << _captureFrames[i];
  }
  config << "]}";
  if(!config) throw std::runtime_error("Cannot write run_config.json");
}

void MainApplication::drawDebugWorkbench() {
  ImGui::SetNextWindowPos(ImVec2(16,48), ImGuiCond_FirstUseEver);
  ImGui::SetNextWindowSize(ImVec2(530,760), ImGuiCond_FirstUseEver);
  ImGui::Begin(u8"디버깅 작업실 (Debug Workbench)");
  ImGui::PushItemWidth(190.0f);
  ImGui::Text(u8"%s   프레임 %d", _paused ? u8"정지됨" : u8"실행 중", _frame);
  if(_fpsRecorder.meanFps()>0)ImGui::Text(u8"FPS: %.1f (최근 최대 60구간)",_fpsRecorder.meanFps());
  else ImGui::TextUnformatted(u8"FPS: -- (실행 중인 연속 프레임에서 측정)");
  ImGui::TextWrapped(u8"FPS 자동 기록: %s",_fpsRecorder.active()?_fpsRecorder.path().c_str():u8"다음 실행부터 새 파일에 기록");
  if(!_fpsError.empty())ImGui::TextWrapped(u8"FPS 저장 오류: %s",_fpsError.c_str());
  if(ImGui::Button(_paused ? u8"계속 (Resume) [P]" : u8"정지 (Pause) [P]")) {
    _paused = !_paused; _runUntil = -1;
  }
  ImGui::SameLine();
  if(ImGui::Button(u8"한 프레임 (Step) [S]")) {
    _paused = true; _single_step = true; _runUntil = -1;
  }
  ImGui::InputInt(u8"진행할 프레임 수", &_runCount);
  _runCount = std::max(1,std::min(_runCount,1000000));
  if(ImGui::Button(u8"N프레임 실행 후 정지")) {
    _runUntil = _frame + _runCount; _paused = false;
  }
  if(_runUntil >= 0) ImGui::Text(u8"%d프레임에서 정지 예정",_runUntil);
  if(ImGui::Button(u8"같은 설정으로 초기화 [R]")) reset_simulation();
  ImGui::Separator();
  ImGui::TextWrapped(u8"설정 변경 후 적용하면 새 실험을 시작합니다.");
  static const char* const sequences[] = {
    u8"00   원본",
    u8"01   마지막 위치 투영",
    u8"02   마지막 투영 + 안쪽 법선속도 제거",
    u8"03   마지막 투영에 1 mm 여유",
    u8"04   외력 직후 깊이/Δt 기준 복귀 속도",
    u8"05   외력 직후 스프링·감쇠 추가",
    u8"06   스프링·감쇠 + 마지막 투영",
    u8"07   예측 위치 직후 투영",
    u8"08   예측 직후 + 마지막 투영",
    u8"09   천 보정 종료 후 속도 재계산 직전 투영",
    u8"10   천 보정 5회마다 투영",
    u8"11   천 보정 25회 매회 투영",
    u8"12   천 보정 13회째와 25회째 투영",
    u8"13   스텝 끝에 복귀 속도 추가",
    u8"14   수동 단계 조립 대조군",
    u8"15   마지막 투영 + 잔여 관통 재탐색",
    u8"16   베이스 메시 삼각형 연속 접촉",
    u8"16-1   삼각형 접촉: 천 보정 5회마다",
    u8"16-2   삼각형 접촉: GPU 면 검사 (실험용)",
    u8"16-1-1   삼각형 접촉: 3회마다",
    u8"16-1-2   삼각형 접촉: 2회마다",
    u8"16-1-3   삼각형 접촉: 3회마다 + 마지막 반복 뒤",
    u8"16-1-4   삼각형 접촉: 2회마다 + 마지막 반복 뒤",
    u8"16-1-5   삼각형 접촉: 마지막 반복 뒤 1회",
    u8"16-1-6   삼각형 접촉: 5회마다 + 평면 방향 이동 유지",
    u8"16-1-7   삼각형 접촉: 5회마다 + 병렬 구조",
    u8"16-1-8   삼각형 접촉: 3회마다 + 마지막 반복 뒤 + 병렬 구조",
    u8"16-3   삼각형 접촉: 16번 + 평면 방향 이동 유지",
    u8"16-1-9   삼각형 접촉: 5회마다 + 이동 제한 해제 (실험용)",
    u8"17   삼각형 접촉: 5회마다 + CPU 병렬 처리 + 평면 방향 이동 유지",
    u8"17-1   17 + 정점별 밀어내기 최대 10 mm"
  };
  static_assert(sizeof(sequences)/sizeof(sequences[0]) == kLastPhysicsSequence + 1, "one label per physics sequence");
  ImGui::Text(u8"현재 물리 시퀀스  %s", sequences[_physicsSequence]);
  ImGui::SetNextItemWidth(365);
  ImGui::Combo(u8"물리 시퀀스", &_draftSequenceIndex, sequences, IM_ARRAYSIZE(sequences));
  ImGui::InputInt(u8"시퀀스 시작 프레임", &_draftSequenceStart);
  _draftSequenceStart = std::max(1, _draftSequenceStart);
  ImGui::InputFloat(u8"힘 배율 (Force)",&_draftForce,0.1f,1.0f,"%.7g");
  ImGui::InputFloat(u8"시간 간격 (dt, 초)",&_draftDt,0.0001f,0.001f,"%.7g");
  ImGui::InputFloat(u8"마찰 (Friction)",&_draftFriction,0.01f,0.1f,"%.7g");
  ImGui::InputInt(u8"반복 횟수 (Iterations)",&_draftIterations,1,10);
  ImGui::TextWrapped(u8"숫자를 직접 입력하거나 - / + 버튼으로 조절합니다. Ctrl을 누르면 큰 간격으로 조절합니다.");
  if(ImGui::Button(u8"설정 적용 + 초기화 (새 실험)")) {
    if(!std::isfinite(_draftForce) || !std::isfinite(_draftDt) ||
       !std::isfinite(_draftFriction) || _draftDt <= 0 || _draftFriction < 0 ||
       _draftIterations < 1 || _draftIterations > 1000) {
      _configStatus=u8"입력 오류: 시간 간격 > 0, 마찰 >= 0, 반복 횟수 1~1000";
    } else {
      _debugForce=_draftForce; _debugDt=_draftDt;
      _debugFriction=_draftFriction; _debugIterations=_draftIterations;
      _sequenceStart = _draftSequenceStart;
      _physicsSequence = _draftSequenceIndex;
      reset_simulation(); _configStatus=u8"적용 완료. 새 실험의 0프레임에서 정지했습니다.";
    }
  }
  ImGui::TextWrapped("%s",_configStatus.c_str());
  ImGui::Text(u8"적용값: 힘 %.4f / dt %.6f / 마찰 %.4f",_debugForce,_debugDt,_debugFriction);
  ImGui::Separator();
  ImGui::Checkbox(u8"자동 저장 (Auto capture)",&_autoCapture);
  ImGui::InputInt(u8"저장 간격 (프레임)",&_saveEvery);
  _saveEvery=std::max(1,_saveEvery);
  if(ImGui::Button(u8"현재 상태 저장 (Save)")) saveDebugSnapshot();
  ImGui::TextWrapped("%s",_saveStatus.c_str());
  ImGui::TextWrapped(u8"저장 폴더: %s",_sessionDir.c_str());
  ImGui::Separator();
  if (ImGui::Button(_showCollision ? u8"충돌 기준 숨기기 (Collision)" : u8"충돌 기준 표시 (Collision)")) {
    _showCollision = !_showCollision;
  }
  if (_showCollision) {
    ImGui::TextColored(ImVec4(0.0f,0.65f,0.95f,1.0f),u8"파랑: 장애물 SDF = 0 (표면)");
    ImGui::TextColored(ImVec4(1.0f,0.35f,0.0f,1.0f),u8"주황: 충돌 경계 SDF = %.2f mm",_collisionTolerance*1000);
    ImGui::TextWrapped(u8"경계 안쪽에서 접촉을 검사합니다. 단면선으로 근사하며, 가려진 선도 투시 표시합니다.");
    if (!_collisionReady) ImGui::TextUnformatted(u8"충돌 경계 준비 중...");
    ImGui::Checkbox(u8"실 중심선 충돌 상태 표시",&_showYarnCollision);
    if (_showYarnCollision) {
      ImGui::TextColored(ImVec4(1.0f,0.05f,0.1f,1.0f),u8"빨강: 실 중심선이 발 내부에 있음");
      ImGui::TextColored(ImVec4(1.0f,0.85f,0.0f,1.0f),u8"노랑: 실 중심선이 접촉 여유 영역에 있음");
      ImGui::TextColored(ImVec4(0.05f,0.8f,0.25f,1.0f),u8"초록: 경계 바깥 / 회색: 판정 범위 밖");
      ImGui::Text(u8"현재 %d프레임: 내부 %zu / 여유 영역 %zu / 판정 불가 %zu",
          _yarnCollisionFrame,_yarnCollisionInside,_yarnCollisionContact,_yarnCollisionUnknown);
      ImGui::TextWrapped(u8"실 반지름과 실끼리의 충돌은 포함하지 않습니다. 표시 중에는 거리 계산으로 속도가 느려질 수 있습니다.");
    }

  }

  ImGui::TextWrapped(u8"재실행: python replay.py <설정 파일> <새 저장 폴더>");
  if(!_yarnMappers.empty()) {
    const auto& s=_yarnMappers[0]->debugSummary;
    if(s.available) {
      ImGui::Separator();
      ImGui::TextUnformatted(u8"마지막 저장 상태 (장애물 SDF 기준)");
      ImGui::Text(u8"천: 침투 %zu개 / 유효 %zu개",s.clothInside,s.clothValid);
      ImGui::Text(u8"실: 침투 %zu개 / 유효 %zu개",s.yarnInside,s.yarnValid);
      ImGui::Text(u8"최대 침투 깊이: 천 %.3f mm / 실 %.3f mm",
          std::max(0.0,-s.clothMin)*1000,std::max(0.0,-s.yarnMin)*1000);
      ImGui::Text(u8"비정상 좌표 (NaN/Inf): %zu개",s.nonfinite);
      ImGui::TextWrapped(u8"실은 중심선 기준입니다. SDF 격자 밖의 점은 통계에서 제외합니다.");
    }
  }
  ImGui::PopItemWidth();
  ImGui::End();
  _renderDirty = true;
}

void MainApplication::prepareCollisionOverlay() {
  if (_yarnMappers.empty()) return;
  auto pbd=std::dynamic_pointer_cast<PBDSimulation>(_yarnMappers[0]->getMeshSimulation());
  if (!pbd) return;
  _collisionTolerance=pbd->collisionTolerance();
  const auto surface=pbd->collisionContours(0.0);
  const auto boundary=pbd->collisionContours(_collisionTolerance);
  _collisionShader=Shaders::Flat3D{};
  _collisionSurfaceBuffer=GL::Buffer{}; _collisionBoundaryBuffer=GL::Buffer{};
  _collisionSurface=GL::Mesh{}; _collisionBoundary=GL::Mesh{};
  _collisionSurfaceBuffer.setData({surface.data(),surface.size()},GL::BufferUsage::StaticDraw);
  _collisionBoundaryBuffer.setData({boundary.data(),boundary.size()},GL::BufferUsage::StaticDraw);
  _collisionSurface.setPrimitive(GL::MeshPrimitive::Lines).setCount(surface.size())
      .addVertexBuffer(_collisionSurfaceBuffer,0,Shaders::Flat3D::Position{});
  _collisionBoundary.setPrimitive(GL::MeshPrimitive::Lines).setCount(boundary.size())
      .addVertexBuffer(_collisionBoundaryBuffer,0,Shaders::Flat3D::Position{});
  cnpy::npy_save(_sessionDir+"/collision_surface.npy",reinterpret_cast<const float*>(surface.data()),{surface.size(),size_t(3)},"w");
  cnpy::npy_save(_sessionDir+"/collision_boundary.npy",reinterpret_cast<const float*>(boundary.data()),{boundary.size(),size_t(3)},"w");
  double surfaceError=0,boundaryError=0;
  for(const auto& v:surface) surfaceError=std::max(surfaceError,std::abs(pbd->obstacleDistance(v.x,v.y,v.z)));
  for(const auto& v:boundary) boundaryError=std::max(boundaryError,std::abs(pbd->obstacleDistance(v.x,v.y,v.z)-_collisionTolerance));
  std::ofstream info(_sessionDir+"/collision_overlay.json");
  info << std::setprecision(12) << "{\"tolerance\":" << _collisionTolerance
       << ",\"surface_vertices\":" << surface.size() << ",\"boundary_vertices\":" << boundary.size()
       << ",\"surface_max_endpoint_error\":" << surfaceError << ",\"boundary_max_endpoint_error\":" << boundaryError
       << ",\"xray\":true,\"contour_spacing\":0.01,\"sample_spacing\":0.005}";
  if(!info) throw std::runtime_error("Cannot save collision overlay metadata");
  if (_hiddenDebug) {
    // Exercise the same line shader offscreen without displaying or focusing a window.
    while (glGetError()!=GL_NO_ERROR) {} // isolate this draw from pre-existing initialization errors
    _fbo_gbuffer.bind();
    GL::Renderer::disable(GL::Renderer::Feature::DepthTest);
    Matrix4 view=_arcball->viewMatrix();
    if (_rotate_scene) view=view*Matrix4::rotation(Rad(-1.57079632679f),Vector3::xAxis());
    _collisionShader.setTransformationProjectionMatrix(_projection*view)
        .setColor(Color4(0.0f,0.65f,0.95f,1.0f)).draw(_collisionSurface);
    _collisionShader.setColor(Color4(1.0f,0.35f,0.0f,1.0f)).draw(_collisionBoundary);
    GL::Renderer::finish();
    const auto error=glGetError();
    GL::Renderer::enable(GL::Renderer::Feature::DepthTest);
    GL::defaultFramebuffer.bind();
    if(error!=GL_NO_ERROR) { std::cerr << "Collision overlay GL error: " << error << std::endl; throw std::runtime_error("Collision overlay offscreen draw failed: " + std::to_string(error)); }
    std::cout << "Collision overlay offscreen draw verified" << std::endl;
  }
  _collisionReady=true;
  std::cout << "Collision overlay ready: " << surface.size() << "/" << boundary.size() << " vertices" << std::endl;
}


void MainApplication::updateYarnCollisionOverlay() {
  if(_yarnMappers.empty()) return;
  auto ym=_yarnMappers[0];
  auto pbd=std::dynamic_pointer_cast<PBDSimulation>(ym->getMeshSimulation());
  if(!pbd) return;
  GL::Renderer::finish();
  std::vector<VertexWSData> vertices;
  if(ym->m_settings.gpu_compute) {
    auto raw=ym->getVertexBuffer().getGPUData();
    auto gpu=Corrade::Containers::arrayCast<VertexWSData>(raw);
    vertices.assign(gpu.begin(),gpu.end());
  } else vertices=ym->getVertexBuffer().cpu();
  const auto& strip=ym->getIndexBuffer().cpu();
  std::vector<uint32_t> indices;
  std::vector<bool> active(vertices.size(),false);
  // Match GL_LINE_STRIP_ADJACENCY: each 4-index window draws its middle pair.
  size_t start=0;
  while(start<strip.size()) {
    while(start<strip.size()&&strip[start]>=vertices.size()) ++start;
    size_t end=start;
    while(end<strip.size()&&strip[end]<vertices.size()) ++end;
    for(size_t i=start;i+3<end;++i) {
      const auto a=strip[i+1],b=strip[i+2];
      if(a==b) continue;
      const auto& x=vertices[a]; const auto& y=vertices[b];
      if(!std::isfinite(x.x)||!std::isfinite(x.y)||!std::isfinite(x.z)||
         !std::isfinite(y.x)||!std::isfinite(y.y)||!std::isfinite(y.z)) continue;
      indices.push_back(a); indices.push_back(b); active[a]=active[b]=true;
    }
    start=end+1;
  }
  struct ColoredVertex {float x,y,z,r,g,b;};
  std::vector<ColoredVertex> display(vertices.size());
  std::vector<uint8_t> classification(vertices.size(),255); // 255: unused, 3: outside SDF domain
  _yarnCollisionInside=0; _yarnCollisionContact=0; _yarnCollisionUnknown=0;
  for(size_t i=0;i<vertices.size();++i) {
    const auto& v=vertices[i];
    display[i]={0,0,0,0.45f,0.45f,0.45f};
    if(!active[i]) continue;
    display[i].x=v.x;display[i].y=v.y;display[i].z=v.z;
    const double d=pbd->obstacleDistance(v.x,v.y,v.z);
    if(!std::isfinite(d)||std::abs(d)>=1e100) {
      classification[i]=3;++_yarnCollisionUnknown;
    } else if(d<0) {
      classification[i]=2; ++_yarnCollisionInside;
      display[i].r=1.0f;display[i].g=0.05f;display[i].b=0.1f;
    } else if(d<pbd->collisionTolerance()) {
      classification[i]=1; ++_yarnCollisionContact;
      display[i].r=1.0f;display[i].g=0.85f;display[i].b=0;
    } else {
      classification[i]=0;
      display[i].r=0.05f;display[i].g=0.8f;display[i].b=0.25f;
    }
  }
  if(_yarnCollisionFrame<0) {
    _yarnCollisionShader=Shaders::Flat3D{Shaders::Flat3D::Flag::VertexColor};
    _yarnCollisionVertices=GL::Buffer{}; _yarnCollisionIndices=GL::Buffer{};
    _yarnCollisionMesh=GL::Mesh{};
    _yarnCollisionMesh.setPrimitive(GL::MeshPrimitive::Lines)
        .addVertexBuffer(_yarnCollisionVertices,0,Shaders::Flat3D::Position{},Shaders::Flat3D::Color3{})
        .setIndexBuffer(_yarnCollisionIndices,0,GL::MeshIndexType::UnsignedInt);
  }
  _yarnCollisionVertices.setData({display.data(),display.size()},GL::BufferUsage::DynamicDraw);
  _yarnCollisionIndices.setData({indices.data(),indices.size()},GL::BufferUsage::DynamicDraw);
  _yarnCollisionMesh.setCount(indices.size());
  _yarnCollisionFrame=_frame;
  if(_hiddenDebug&&(_frame==0||_frame==_debugFrames)) {
    // Save the exact overlay classification and exercise its renderer offscreen.
    const auto prefix=_sessionDir+"/yarn_overlay_"+std::to_string(_frame);
    cnpy::npy_save(prefix+"_class.npy",classification.data(),{classification.size()},"w");
    cnpy::npy_save(prefix+"_indices.npy",indices.data(),{indices.size()},"w");
    while(glGetError()!=GL_NO_ERROR) {}
    _fbo_gbuffer.bind(); GL::Renderer::disable(GL::Renderer::Feature::DepthTest);
    Matrix4 view=_arcball->viewMatrix();
    if(_rotate_scene) view=view*Matrix4::rotation(Rad(-1.57079632679f),Vector3::xAxis());
    _yarnCollisionShader.setTransformationProjectionMatrix(_projection*view)
        .setColor(Color4(1.0f)).draw(_yarnCollisionMesh);
    GL::Renderer::finish(); const auto error=glGetError();
    GL::Renderer::enable(GL::Renderer::Feature::DepthTest); GL::defaultFramebuffer.bind();
    if(error!=GL_NO_ERROR) throw std::runtime_error("Yarn collision overlay offscreen draw failed");
    std::cout << "Yarn collision overlay verified at frame " << _frame << ": inside=" << _yarnCollisionInside
              << " contact=" << _yarnCollisionContact << std::endl;
  }
}
