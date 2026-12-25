// Independent native reader. Does not link the sample or the WebAssembly SDK.
#include <BRepBndLib.hxx>
#include <BRepCheck_Analyzer.hxx>
#include <BRepGProp.hxx>
#include <Bnd_Box.hxx>
#include <GProp_GProps.hxx>
#include <STEPControl_Reader.hxx>
#include <TopExp_Explorer.hxx>
#include <TopoDS_Shape.hxx>
#include <algorithm>
#include <cmath>
#include <iostream>
#include <vector>

int main(int argc, char** argv) {
  STEPControl_Reader reader;
  if (argc != 2 || reader.ReadFile(argv[1]) != IFSelect_RetDone || reader.TransferRoots() != 1)
    return 1;
  auto assembly = reader.OneShape();
  std::vector<TopoDS_Shape> parts;
  for (TopExp_Explorer it(assembly, TopAbs_SOLID); it.More(); it.Next()) parts.push_back(it.Current());
  if (parts.size() != 2 || !parts[0].IsPartner(parts[1])) return 2;
  std::vector<double> offsets;
  for (auto& solid : parts) {
    if (!BRepCheck_Analyzer(solid).IsValid()) return 3;
    GProp_GProps props;
    BRepGProp::VolumeProperties(solid, props);
    if (std::abs(props.Mass() - 24) > 1e-5) return 4;
    Bnd_Box box;
    BRepBndLib::AddOptimal(solid, box, false, false);
    double x,y,z,u,v,w;
    box.Get(x,y,z,u,v,w);
    if (std::abs(u-x-2)>1e-6 || std::abs(y)>1e-6 || std::abs(v-3)>1e-6 ||
        std::abs(z)>1e-6 || std::abs(w-4)>1e-6) return 5;
    offsets.push_back(x);
  }
  std::sort(offsets.begin(), offsets.end());
  std::cout << "Native readback, shared solids at " << offsets[0] << " and " << offsets[1]
            << " mm, each 2 x 3 x 4 mm and 24 mm^3\n";
  return std::abs(offsets[0]) > 1e-6 || std::abs(offsets[1]-12) > 1e-6;
}
