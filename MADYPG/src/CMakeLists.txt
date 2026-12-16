cmake_minimum_required(VERSION 3.15)

project(MADYPG LANGUAGES CXX VERSION 1.0)

SET(CMAKE_CXX_STANDARD 17) # NOTE: c++17 e.g. for filesystem iteration
set(CMAKE_CXX_STANDARD_REQUIRED ON)
find_package(Threads REQUIRED)
link_libraries(Threads::Threads)
if(MSVC)
  add_compile_options(/utf-8 /bigobj)
  add_compile_definitions(NOMINMAX _USE_MATH_DEFINES)
else()
  add_compile_options(-Wall)
endif()

# Explicit opt-in CPU forensic target; does not require a graphics context.
option(MADYPG_COLLISION_PROBE "Build CPU collision evidence runner" OFF)
if(MADYPG_COLLISION_PROBE)
  add_executable(collision_probe collision_probe.cpp mesh/PBDConstraints.cpp)
  target_link_libraries(collision_probe PRIVATE pbd cnpy Eigen3::Eigen)
endif()
set(FILESYSTEM_LIBRARY "")
if(CMAKE_CXX_COMPILER_ID STREQUAL "GNU" AND CMAKE_CXX_COMPILER_VERSION VERSION_LESS 9)
  set(FILESYSTEM_LIBRARY stdc++fs)
endif()
# set(CMAKE_CXX_FLAGS "-std=c++17 -lstdc++fs") 

# Add module path in case this is project root
set(CMAKE_MODULE_PATH "${PROJECT_SOURCE_DIR}/../modules/" ${CMAKE_MODULE_PATH})


# common libraries ------------------------------------------------------------
find_package(Eigen3 CONFIG REQUIRED)

add_library(tinyxml2 dependencies/tinyxml2/tinyxml2.cpp)
target_include_directories(tinyxml2 SYSTEM INTERFACE dependencies/)
target_compile_options(tinyxml2 PRIVATE $<$<NOT:$<CXX_COMPILER_ID:MSVC>>:-Wno-all>)

add_library(bitsery INTERFACE)
target_include_directories(bitsery SYSTEM INTERFACE dependencies/)
target_compile_options(bitsery INTERFACE $<$<NOT:$<CXX_COMPILER_ID:MSVC>>:-Wno-all>)

add_library(cnpy dependencies/cnpy/cnpy.cpp)
target_include_directories(cnpy SYSTEM INTERFACE dependencies/)
target_compile_options(cnpy PRIVATE $<$<NOT:$<CXX_COMPILER_ID:MSVC>>:-Wno-all>)

add_library(fbx dependencies/fbx/fbxdocument.cpp
                dependencies/fbx/fbxnode.cpp
                dependencies/fbx/fbxproperty.cpp
                dependencies/fbx/fbxutil.cpp)
target_include_directories(fbx SYSTEM INTERFACE dependencies/)
find_package(ZLIB REQUIRED)
target_link_libraries(fbx PRIVATE ZLIB::ZLIB)
target_compile_options(fbx PRIVATE $<$<NOT:$<CXX_COMPILER_ID:MSVC>>:-Wno-all>)

#discregrid sublibrary of pbd for collision detection
set(BUILD_CMD_EXECUTABLE OFF CACHE BOOL "Build Discregrid command line tools")
add_subdirectory(dependencies/Discregrid)
target_compile_options(Discregrid PRIVATE $<$<NOT:$<CXX_COMPILER_ID:MSVC>>:-Wno-all>)

file(GLOB_RECURSE glob_PBD_SRCS
  dependencies/PositionBasedDynamics/PositionBasedDynamics/*.cpp
  dependencies/PositionBasedDynamics/Simulation/*.cpp
  dependencies/PositionBasedDynamics/Utils/*.cpp
)
add_library(pbd ${glob_PBD_SRCS})
target_include_directories(pbd
SYSTEM PUBLIC dependencies/PositionBasedDynamics/ # for "Common/Common.h" etc.
SYSTEM PUBLIC dependencies/GenericParameters/GenericParameters/
SYSTEM PUBLIC dependencies/Discregrid/discregrid/include/
) 

target_link_libraries(pbd PRIVATE Eigen3::Eigen)
target_link_libraries(pbd PUBLIC Discregrid)
find_package(OpenMP REQUIRED)
if(OpenMP_CXX_FOUND)
  target_link_libraries(pbd PUBLIC OpenMP::OpenMP_CXX)
endif()
target_compile_options(pbd PRIVATE $<$<NOT:$<CXX_COMPILER_ID:MSVC>>:-Wno-all>)

# target: obj2binary ----------------------------------------------------------
# object sequence to binary format converter

file(GLOB_RECURSE glob_BIN_SRCS
  io/*.cpp
  utils/*.cpp
  obj2bin.cpp
)

add_executable(obj2binary ${glob_BIN_SRCS})
target_link_libraries(obj2binary PRIVATE
  Eigen3::Eigen
  tinyxml2
  bitsery
  fbx # not actually needed, only because globbing io/*.cpp ...
  ${FILESYSTEM_LIBRARY}
)

# optional cpu parallelism
set (NO_PARALLEL FALSE CACHE BOOL "no parallel")
if (${NO_PARALLEL})
  target_compile_definitions(obj2binary PUBLIC NO_PARALLEL)
  target_compile_definitions(obj2binary PUBLIC EIGEN_DONT_PARALLELIZE)
else()
  find_package(TBB CONFIG REQUIRED)
  target_link_libraries(obj2binary PUBLIC TBB::tbb)
endif()

# target: mesh2yarns ----------------------------------------------------------
# the main program animating yarns based on a mesh

find_package(Corrade REQUIRED Main)
find_package(Magnum REQUIRED
  GL
  MeshTools
  Shaders
  SceneGraph
  Trade
  Sdl2Application
  DebugTools
  Primitives
  # AnySceneImporter
  AnyImageImporter
)
find_package(MagnumIntegration REQUIRED ImGui)
if(NOT WIN32)
  find_package(MagnumPlugins REQUIRED PngImporter JpegImporter)
endif()

set_directory_properties(PROPERTIES CORRADE_USE_PEDANTIC_FLAGS ON)

corrade_add_resource(Render_Rcs render/shaders/resources.conf)
corrade_add_resource(Compute_Rcs yarns/shaders/resources.conf)

file(GLOB_RECURSE glob_APP_SRCS
  arcball/*.cpp
  io/*.cpp
  mesh/*.cpp
  render/*.cpp
  utils/*.cpp
  yarns/*.cpp
  MainApplication.cpp
)

add_executable(mesh2yarns ${glob_APP_SRCS} ${Render_Rcs} ${Compute_Rcs})

target_link_libraries(mesh2yarns PRIVATE
  Corrade::Main
  Magnum::Application
  Magnum::GL
  Magnum::Magnum
  Magnum::MeshTools
  Magnum::Trade
  Magnum::Shaders
  Magnum::DebugTools
  Magnum::Primitives
  # Magnum::AnySceneImporter
  MagnumIntegration::ImGui
)
if(NOT WIN32)
  target_link_libraries(mesh2yarns PRIVATE Magnum::AnyImageImporter
    MagnumPlugins::PngImporter MagnumPlugins::JpegImporter)
endif()

# optional cpu parallelism
# compile with NO_PARALLEL fo threadutils to ignore threading
set (NO_PARALLEL FALSE CACHE BOOL "no parallel")
if (${NO_PARALLEL})
  message("Compiling without multithreading support")
  target_compile_definitions(mesh2yarns PRIVATE NO_PARALLEL)
  target_compile_definitions(mesh2yarns PRIVATE EIGEN_DONT_PARALLELIZE)
else()
  message("Compiling with multithreading support")
  find_package(TBB CONFIG REQUIRED)
  target_link_libraries(mesh2yarns PRIVATE TBB::tbb)
endif()

target_link_libraries(mesh2yarns PRIVATE
  Eigen3::Eigen
  tinyxml2
  bitsery
  cnpy
  fbx
  pbd
  ${FILESYSTEM_LIBRARY}
)

# Opt-in diagnostic runner: creates only a hidden OpenGL context.
option(MADYPG_DIAGNOSTICS "Build yarn coordinate diagnostics" OFF)
if(MADYPG_DIAGNOSTICS)
  set(diagnostic_sources ${glob_APP_SRCS})
  list(FILTER diagnostic_sources EXCLUDE REGEX "MainApplication.cpp$")
  add_executable(yarn_diagnostics diagnostics.cpp ${diagnostic_sources} ${Compute_Rcs})
  get_target_property(diagnostic_libraries mesh2yarns LINK_LIBRARIES)
  target_link_libraries(yarn_diagnostics PRIVATE ${diagnostic_libraries})
endif()

if(WIN32)
  target_link_libraries(mesh2yarns PRIVATE opengl32 gdi32 user32)
endif()
