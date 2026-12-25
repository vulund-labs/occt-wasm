#include "check.hxx"
#include <BRepBuilderAPI_MakeFace.hxx>
#include <BRepCheck_Analyzer.hxx>
#include <BRepFeat_MakePrism.hxx>
#include <BRepFilletAPI_MakeChamfer.hxx>
#include <BRepFilletAPI_MakeFillet.hxx>
#include <BRepGProp.hxx>
#include <BRepMesh_DiscretRoot.hxx>
#include <BRepOffsetAPI_MakeOffsetShape.hxx>
#include <BRepPrimAPI_MakeBox.hxx>
#include <BRep_Tool.hxx>
#include <GProp_GProps.hxx>
#include <RWMesh_CoordinateSystemConverter.hxx>
#include <TopExp_Explorer.hxx>
#include <TopoDS.hxx>
#include <XBRepMesh_Factory.hxx>
#include <gp_Pln.hxx>
#include <iostream>

namespace {
void solid(const TopoDS_Shape& shape, double volume) {
  TopExp_Explorer ex(shape, TopAbs_SOLID);
  require(ex.More() && BRepCheck_Analyzer(shape).IsValid(), "invalid solid");
  ex.Next();
  require(!ex.More(), "disconnected solids");
  GProp_GProps props;
  BRepGProp::VolumeProperties(shape, props);
  near(props.Mass(), volume, 1e-5);
}

double height(const TopoDS_Shape& shape) {
  double top = -1e9;
  for (TopExp_Explorer ex(shape, TopAbs_VERTEX); ex.More(); ex.Next())
    top = std::max(top, BRep_Tool::Pnt(TopoDS::Vertex(ex.Current())).Z());
  return top;
}
}

TopoDS_Shape model() {
  BRepPrimAPI_MakeBox block(30, 20, 10);
  const auto base = block.Shape();
  TopoDS_Edge vertical;
  for (TopExp_Explorer it(base, TopAbs_EDGE); it.More(); it.Next()) {
    GProp_GProps line;
    BRepGProp::LinearProperties(it.Current(), line);
    if (std::abs(line.Mass() - 10) < 1e-6) {
      vertical = TopoDS::Edge(it.Current());
      break;
    }
  }
  require(!vertical.IsNull(), "missing edge");
  BRepFilletAPI_MakeFillet fillet(base);
  constexpr double radius = 2.0;
  fillet.Add(radius, vertical);
  solid(fillet.Shape(), 6000 - 10 * radius * radius * (1 - std::acos(-1.) / 4));
  BRepFilletAPI_MakeChamfer chamfer(base);
  chamfer.Add(2, vertical);
  solid(chamfer.Shape(), 5980);
  std::cout << "TKFillet: fillet and chamfer passed\n";

  const auto face = BRepBuilderAPI_MakeFace(gp_Pln(gp::XOY()), 0, 6, 0, 4).Face();
  BRepOffsetAPI_MakeOffsetShape offset;
  offset.PerformBySimple(face, 2);
  GProp_GProps area;
  BRepGProp::SurfaceProperties(offset.Shape(), area);
  near(area.Mass(), 24, 1e-5);
  for (TopExp_Explorer it(offset.Shape(), TopAbs_VERTEX); it.More(); it.Next())
    near(BRep_Tool::Pnt(TopoDS::Vertex(it.Current())).Z(), 2);
  std::cout << "TKOffset: 24 mm2 at z=2\n";

  const gp_Pln top(gp_Pnt(0, 0, 10), gp::DZ());
  auto profile = BRepBuilderAPI_MakeFace(top, 3, 7, 2, 5).Face();
  BRepFeat_MakePrism boss(base, profile, block.TopFace(), gp::DZ(), 1, false);
  boss.Perform(2);
  solid(boss.Shape(), 6024);
  near(height(boss.Shape()), 12);
  std::cout << "TKFeat: prismatic boss passed\n";

  RWMesh_CoordinateSystemConverter units;
  units.SetInputLengthUnit(.001);
  units.SetOutputLengthUnit(1);
  gp_XYZ p(2000, 3000, 4000);
  units.TransformPosition(p);
  near(p.X(), 2); near(p.Y(), 3); near(p.Z(), 4);
  NCollection_Vec3<float> n(0, .6f, .8f);
  units.TransformNormal(n);
  near(n.Modulus(), 1);
  std::cout << "TKRWMesh: coordinates and normal passed\n";

  auto box = BRepPrimAPI_MakeBox(2, 3, 4).Shape();
  auto factory = BRepMesh_DiscretAlgoFactory::FindFactory("XBRepMesh");
  require(!factory.IsNull() && factory->IsKind(STANDARD_TYPE(XBRepMesh_Factory)), "XBRepMesh missing");
  auto algo = factory->CreateAlgorithm(box, .1, .5);
  algo->Perform();
  require(algo->IsDone(), "XBRepMesh failed");
  checkMesh(box);
  std::cout << "TKXMesh: named mesher passed\n";
  return box;
}
