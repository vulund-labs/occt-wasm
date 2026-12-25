cmake_minimum_required(VERSION 3.25)
project(ToolkitChecks LANGUAGES CXX)
find_package(OcctWasm CONFIG REQUIRED)
add_executable(coverage model.cpp exchange.cpp)
set_target_properties(coverage PROPERTIES SUFFIX ".mjs" OUTPUT_NAME occt)
target_link_libraries(coverage PRIVATE OcctWasm::SDK)
target_compile_options(coverage PRIVATE -${OcctWasm_PROFILE} -DNDEBUG)
target_link_options(coverage PRIVATE -${OcctWasm_PROFILE} -lembind --no-entry
  -sMODULARIZE=1 -sEXPORT_ES6=1 -sENVIRONMENT=worker,node -sEXPORTED_RUNTIME_METHODS=FS
  -sALLOW_MEMORY_GROWTH=1 -sSTACK_SIZE=8388608 -Wl,--why-extract=members.tsv
  "SHELL:--embed-file '${OcctWasm_RESOURCES}@/occt'"
  "SHELL:--embed-file '${CMAKE_CURRENT_SOURCE_DIR}/inputs@/inputs'")
