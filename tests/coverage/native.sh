#!/bin/sh
set -eu
prefix=${OCCT_PREFIX:-/usr}
lib=TKDEIGES
if [ -f "$prefix/lib/x86_64-linux-gnu/libTKIGES.so" ] || [ -f "$prefix/lib/libTKIGES.so" ]; then
  lib=TKIGES
fi
c++ -std=c++17 -I"$prefix/include/opencascade" -L"$prefix/lib" -Wl,-rpath,"$prefix/lib" \
  tests/coverage/iges.cpp -l"$lib" -lTKXSBase -lTKTopAlgo -lTKGeomAlgo -lTKBRep -lTKGeomBase \
  -lTKG3d -lTKG2d -lTKMath -lTKernel -o "$1/iges"
"$1/iges" write "$1/control.igs"
"$1/iges" read "$1/control.igs"
