#!/bin/sh
set -eu
# Native OCCT 7.x splits STEP into several toolkits. OCCT 8 uses TKDESTEP.
prefix=${OCCT_PREFIX:-/usr}
libs="-lTKDESTEP"
if [ -f "$prefix/lib/x86_64-linux-gnu/libTKSTEP.so" ] || [ -f "$prefix/lib/libTKSTEP.so" ]; then
  libs="-lTKSTEP -lTKSTEPBase"
fi
c++ -std=c++17 -I"$prefix/include/opencascade" -L"$prefix/lib" -Wl,-rpath,"$prefix/lib" \
  tests/readback.cpp $libs -lTKXSBase -lTKTopAlgo -lTKGeomAlgo -lTKBRep -lTKGeomBase -lTKG3d -lTKG2d -lTKMath -lTKernel \
  -o "$1/readback"
"$1/readback" "$1/assembly.step"
