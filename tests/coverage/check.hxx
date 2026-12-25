#pragma once
#include <TopoDS_Shape.hxx>
#include <cmath>
#include <stdexcept>

inline void require(bool ok, const char* detail) {
  if (!ok) throw std::runtime_error(detail);
}
inline void near(double value, double expected, double eps = 1e-6) {
  require(std::abs(value - expected) <= eps, "analytic mismatch");
}

void checkMesh(const TopoDS_Shape&);
TopoDS_Shape model();
void exchange(const TopoDS_Shape&);
