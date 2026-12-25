# CMake runs this hook after project() in each OCCT toolkit directory.
if(EMSCRIPTEN AND PROJECT_NAME MATCHES "^TK")
  remove_definitions(-DOCC_CONVERT_SIGNALS)
  foreach(lang C CXX)
    string(REPLACE "-fexceptions" "" CMAKE_${lang}_FLAGS "${CMAKE_${lang}_FLAGS}")
    string(REPLACE "-fPIC" "" CMAKE_${lang}_FLAGS "${CMAKE_${lang}_FLAGS}")
  endforeach()
endif()
