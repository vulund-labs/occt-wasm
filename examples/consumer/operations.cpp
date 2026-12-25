#include "model.hpp"
#include <BRepAlgoAPI_Cut.hxx>
#include <BRepCheck_Analyzer.hxx>
#include <BRepExtrema_DistShapeShape.hxx>
#include <BRepGProp.hxx>
#include <BRepMesh_IncrementalMesh.hxx>
#include <BRepPrimAPI_MakeBox.hxx>
#include <BRepPrimAPI_MakeCylinder.hxx>
#include <BRepTools.hxx>
#include <BRep_Tool.hxx>
#include <GProp_GProps.hxx>
#include <Poly_Triangulation.hxx>
#include <TopExp_Explorer.hxx>
#include <TopoDS.hxx>
#include <cmath>
#include <stdexcept>

namespace cad {
Model cut() {
  constexpr double radius = 2.0;
  auto block = BRepPrimAPI_MakeBox(30, 20, 10).Shape();
  auto bore = BRepPrimAPI_MakeCylinder(gp_Ax2({15, 10, -1}, gp::DZ()), radius, 12).Shape();
  BRepAlgoAPI_Cut op(block, bore);
  if (!op.IsDone() || !BRepCheck_Analyzer(op.Shape()).IsValid())
    throw std::runtime_error("Invalid cut");
  TopExp_Explorer solids(op.Shape(), TopAbs_SOLID);
  if (!solids.More()) throw std::runtime_error("Missing solid");
  auto solid = solids.Current();
  solids.Next();
  if (solids.More()) throw std::runtime_error("Expected one solid");
  return {solid};
}

double volume(const Model& model) {
  GProp_GProps props;
  BRepGProp::VolumeProperties(model.shape, props, true, false, false);
  return props.Mass();
}

// The example selects the two bounded end faces of the drilled block.
Measurement measure(const Model& model) {
  TopoDS_Face left, right;
  for (TopExp_Explorer it(model.shape, TopAbs_FACE); it.More(); it.Next()) {
    auto face = TopoDS::Face(it.Current());
    GProp_GProps props;
    BRepGProp::SurfaceProperties(face, props);
    double x = props.CentreOfMass().X();
    if (std::abs(x) < 1e-7) left = face;
    if (std::abs(x - 30) < 1e-7) right = face;
  }
  if (left.IsNull() || right.IsNull()) throw std::runtime_error("Missing end faces");
  BRepExtrema_DistShapeShape query(left, right);
  if (!query.IsDone() || !query.NbSolution()) throw std::runtime_error("No witnesses");
  auto a = query.PointOnShape1(1), b = query.PointOnShape2(1);
  return {query.Value(), {a.X(), a.Y(), a.Z()}, {b.X(), b.Y(), b.Z()}};
}

Mesh tessellate(const Model& model, double deflection) {
  if (!std::isfinite(deflection) || deflection < 0.001 || deflection > 10)
    throw std::invalid_argument("Deflection outside sample range");
  BRepTools::Clean(model.shape);
  BRepMesh_IncrementalMesh mesh(model.shape, deflection, false, 1.0, false);
  if (!mesh.IsDone()) throw std::runtime_error("Meshing failed");
  Mesh result;
  for (TopExp_Explorer it(model.shape, TopAbs_FACE); it.More(); it.Next()) {
    auto face = TopoDS::Face(it.Current());
    TopLoc_Location loc;
    auto tri = BRep_Tool::Triangulation(face, loc);
    if (tri.IsNull() || !tri->NbTriangles()) throw std::runtime_error("Empty face");
    result.faceOffsets.push_back(result.indices.size());
    uint32_t start = result.positions.size() / 3;
    for (int i = 1; i <= tri->NbNodes(); ++i) {
      auto p = tri->Node(i).Transformed(loc.Transformation());
      result.positions.insert(result.positions.end(), {float(p.X()), float(p.Y()), float(p.Z())});
    }
    for (int i = 1; i <= tri->NbTriangles(); ++i) {
      int a, b, c;
      tri->Triangle(i).Get(a, b, c);
      if (face.Orientation() == TopAbs_REVERSED) std::swap(b, c);
      result.indices.insert(result.indices.end(), {start+a-1, start+b-1, start+c-1});
    }
  }
  result.faceOffsets.push_back(result.indices.size());
  return result;
}
}
