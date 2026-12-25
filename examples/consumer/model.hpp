#pragma once

#include <TopoDS_Shape.hxx>
#include <array>
#include <cstdint>
#include <string>
#include <vector>

namespace cad {
struct Measurement {
  double distance;
  std::array<double, 3> first, second;
};
struct Mesh {
  std::vector<float> positions;
  std::vector<uint32_t> indices, faceOffsets;
};
struct Model {
  TopoDS_Shape shape;
  std::vector<double> offsets;
  unsigned definitions = 0;
};

Model cut();
double volume(const Model&);
Measurement measure(const Model&);
Mesh tessellate(const Model&, double deflection);
std::string exportFixture();
Model importStep(const std::string&);
}
