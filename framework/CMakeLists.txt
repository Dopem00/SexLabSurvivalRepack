# SL Survival framework, 1.7.104 port: CMake build against an alandtse/CommonLibVR checkout (12.1 or newer: Address
# Library format 5 + the AddressLibraryV5 flag SKSE 2.3.x checks), static CRT, SE + AE. The xmake build is unchanged;
# SKSE-Menu-Framework-3-API goes in lib/ as for xmake. See framework/PORT_1.7.104.md.
cmake_minimum_required(VERSION 3.24.0)

project(SLSurvivalFramework VERSION 0.9.6 LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 23)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)
# PDB beside the DLL, as upstream ships one
add_compile_options($<$<CONFIG:Release>:/Zi>)
add_link_options($<$<CONFIG:Release>:/DEBUG:FULL> $<$<CONFIG:Release>:/OPT:REF> $<$<CONFIG:Release>:/OPT:ICF>)
set(CMAKE_MSVC_RUNTIME_LIBRARY "MultiThreaded$<$<CONFIG:Debug>:Debug>")

set(COMMONLIB_PATH "" CACHE PATH "Path to an alandtse/CommonLibVR checkout, 12.1 or newer")
if(NOT COMMONLIB_PATH)
	message(FATAL_ERROR "Pass -DCOMMONLIB_PATH=<CommonLibVR checkout> (see PORT_1.7.104.md)")
endif()

set(ENABLE_SKYRIM_SE ON  CACHE BOOL "" FORCE)
set(ENABLE_SKYRIM_AE ON  CACHE BOOL "" FORCE)
set(ENABLE_SKYRIM_VR OFF CACHE BOOL "" FORCE)
set(BUILD_TESTS      OFF CACHE BOOL "" FORCE)
add_subdirectory("${COMMONLIB_PATH}" CommonLibSSE EXCLUDE_FROM_ALL)
include("${COMMONLIB_PATH}/cmake/CommonLibSSE.cmake")

file(GLOB_RECURSE PLUGIN_SOURCES CONFIGURE_DEPENDS src/*.cpp)

add_commonlibsse_plugin(SLSurvivalFramework
	NAME SLSurvivalFramework
	AUTHOR "SLSurvivalFramework"
	VERSION 0.9.6
	USE_ADDRESS_LIBRARY
	SOURCES ${PLUGIN_SOURCES}
)

target_include_directories(SLSurvivalFramework PRIVATE src include lib/SKSE-Menu-Framework-3-API)
target_precompile_headers(SLSurvivalFramework PRIVATE src/PCH.h)
target_compile_definitions(SLSurvivalFramework PRIVATE
	_SILENCE_ALL_MS_EXT_DEPRECATION_WARNINGS WIN32_LEAN_AND_MEAN NOMINMAX NOGDI UNICODE _UNICODE)
target_compile_options(SLSurvivalFramework PRIVATE
	/permissive- /Zc:preprocessor /EHsc /utf-8 /external:W0
	/wd4068 /wd4201 /wd4251 /wd4275 /wd4267 /wd4244 /wd4996 /wd4100)
find_package(nlohmann_json CONFIG REQUIRED)
target_link_libraries(SLSurvivalFramework PRIVATE nlohmann_json::nlohmann_json)
# keep the build machine's folders out of the DLL: source paths relative to the repo, the PDB by file name only
cmake_path(NATIVE_PATH CMAKE_SOURCE_DIR NORMALIZE _src_dir)
cmake_path(NATIVE_PATH COMMONLIB_PATH NORMALIZE _lib_dir)
target_compile_options(SLSurvivalFramework PRIVATE /d1trimfile:${_src_dir} /d1trimfile:${_lib_dir})
target_compile_options(CommonLibSSE PRIVATE /d1trimfile:${_lib_dir})
target_link_options(SLSurvivalFramework PRIVATE /PDBALTPATH:%_PDB%)
