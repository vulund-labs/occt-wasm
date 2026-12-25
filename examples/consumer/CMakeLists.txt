cmake_minimum_required(VERSION 3.25)
project(DrilledBlock LANGUAGES CXX)
find_package(OcctWasm CONFIG REQUIRED)

set(PROFILE O2 CACHE STRING "Consumer optimization")
if(NOT PROFILE MATCHES "^(O2|O3|Os)$")
  message(FATAL_ERROR "Unknown profile")
endif()
add_executable(cad bindings.cpp operations.cpp exchange.cpp)
set_target_properties(cad PROPERTIES SUFFIX ".mjs")
target_link_libraries(cad PRIVATE OcctWasm::SDK)
target_compile_options(cad PRIVATE -${PROFILE} -DNDEBUG)
target_link_options(cad PRIVATE -${PROFILE} -lembind --no-entry
  -sMODULARIZE=1 -sEXPORT_ES6=1 -sENVIRONMENT=worker,node
  -sALLOW_MEMORY_GROWTH=1 -sSTACK_SIZE=8388608
  --emit-tsd cad.d.ts --embed-file "${OcctWasm_RESOURCES}@/occt")
