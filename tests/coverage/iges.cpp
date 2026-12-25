// Native control generator and independent readback (OCCT 7 and 8).
#include <BRepBndLib.hxx>
#include <BRepBuilderAPI_MakeFace.hxx>
#include <BRepGProp.hxx>
#include <Bnd_Box.hxx>
#include <GProp_GProps.hxx>
#include <IGESControl_Reader.hxx>
#include <IGESControl_Writer.hxx>
#include <gp_Pln.hxx>
#include <TopoDS_Face.hxx>
#include <cmath>
#include <iostream>
#include <string>

int main(int argc, char** argv) {
  if (argc != 3) return 1;
  if (std::string(argv[1]) == "write") {
    IGESControl_Writer writer("MM", 0);
    auto face = BRepBuilderAPI_MakeFace(gp_Pln(gp::XOY()), 0, 6, 0, 4).Face();
    return !(writer.AddShape(face) && writer.Write(argv[2]));
  }
  IGESControl_Reader reader;
  if (reader.ReadFile(argv[2]) != IFSelect_RetDone || !reader.TransferRoots()) return 2;
  auto face = reader.OneShape();
  Bnd_Box box;
  BRepBndLib::AddOptimal(face, box, false, false);
  GProp_GProps area;
  BRepGProp::SurfaceProperties(face, area);
  if (!(std::abs(area.Mass() - 24) < 1e-5 && box.CornerMin().Distance(gp::Origin()) < 1e-4
        && box.CornerMax().Distance(gp_Pnt(6, 4, 0)) < 1e-4)) return 3;
  std::cout << "Native IGES area and bounds passed\n";
}
