cmake_minimum_required(VERSION 3.25)
project(DrilledBlock LANGUAGES CXX)
find_package(OcctWasm CONFIG REQUIRED)

set(PROFILE "${OcctWasm_PROFILE}" CACHE STRING "Consumer optimization")
if(NOT PROFILE MATCHES "^(O2|O3|Os)$")
  message(FATAL_ERROR "Unknown profile")
endif()
add_executable(cad bindings.cpp operations.cpp exchange.cpp)
set_target_properties(cad PROPERTIES SUFFIX ".mjs" OUTPUT_NAME occt)
target_link_libraries(cad PRIVATE OcctWasm::SDK)
target_compile_options(cad PRIVATE -${PROFILE} -DNDEBUG)
option(FAST_LINK "Skip the expensive final wasm-opt pass during development" OFF)
set(link_profile "${PROFILE}")
if(FAST_LINK)
  set(link_profile O1)
endif()
target_link_options(cad PRIVATE -${link_profile} -lembind --no-entry
  -sMODULARIZE=1 -sEXPORT_ES6=1 -sENVIRONMENT=worker,node
  -sALLOW_MEMORY_GROWTH=1 -sSTACK_SIZE=8388608
  --emit-tsd occt.d.ts --embed-file "${OcctWasm_RESOURCES}@/occt")

target_sources(cad PRIVATE version.cpp)
target_compile_definitions(cad PRIVATE
  OCCT_RELEASE="${OcctWasm_OCCT_VERSION}"
  VULUND_RELEASE="${OcctWasm_SDK_VERSION}"
  EM_RELEASE="${OcctWasm_EMSCRIPTEN_VERSION}"
  LINK_PROFILE="${link_profile}")
target_link_options(cad PRIVATE -Wl,--why-extract=members.tsv)
