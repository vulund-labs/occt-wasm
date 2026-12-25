#include "check.hxx"
#include <BRepBndLib.hxx>
#include <BRepBuilderAPI_MakeFace.hxx>
#include <BRepGProp.hxx>
#include <BRep_Tool.hxx>
#include <Bnd_Box.hxx>
#include <GProp_GProps.hxx>
#include <IGESControl_Reader.hxx>
#include <IGESControl_Writer.hxx>
#include <RWGltf_CafReader.hxx>
#include <RWGltf_CafWriter.hxx>
#include <RWObj_CafReader.hxx>
#include <RWObj_CafWriter.hxx>
#include <RWStl.hxx>
#include <StlAPI_Writer.hxx>
#include <TDocStd_Document.hxx>
#include <TopExp_Explorer.hxx>
#include <TopoDS.hxx>
#include <XCAFApp_Application.hxx>
#include <XCAFDoc_DocumentTool.hxx>
#include <XCAFDoc_ShapeTool.hxx>
#include <gp_Pln.hxx>
#include <iostream>
#ifdef __EMSCRIPTEN__
#include <emscripten/bind.h>
#endif

namespace {
struct Document {
  occ::handle<TDocStd_Document> doc;
  Document() { XCAFApp_Application::GetApplication()->NewDocument("BinXCAF", doc); }
  ~Document() { XCAFApp_Application::GetApplication()->Close(doc); }
  auto shapes() { return XCAFDoc_DocumentTool::ShapeTool(doc->Main()); }
};

void bounds(const Bnd_Box& b, gp_Pnt max) {
  require(!b.IsVoid() && b.CornerMin().Distance(gp::Origin()) < 1e-4
          && b.CornerMax().Distance(max) < 1e-4, "wrong bounds");
}

void triangleMesh(const occ::handle<Poly_Triangulation>& mesh, const TopLoc_Location& loc,
                  Bnd_Box& box, double& area, int& count) {
  require(!mesh.IsNull(), "missing triangles");
  auto point = [&](int i) {
    auto p = mesh->Node(i).Transformed(loc.Transformation());
    require(std::isfinite(p.X()+p.Y()+p.Z()), "non-finite point");
    box.Add(p);
    return p;
  };
  for (int i = 1; i <= mesh->NbTriangles(); ++i) {
    int a, b, c;
    mesh->Triangle(i).Get(a, b, c);
    auto p = point(a);
    double value = gp_Vec(p, point(b)).Crossed(gp_Vec(p, point(c))).Magnitude() / 2;
    require(value > 1e-9, "degenerate triangle");
    area += value;
    ++count;
  }
}

void checkBox(const Bnd_Box& box, double area, int count) {
  bounds(box, gp_Pnt(2, 3, 4));
  near(area, 52, 1e-4);
  require(count == 12, "expected twelve triangles");
}

bool read(const std::string& path, const std::string& ext) {
  if (ext == "igs") {
    IGESControl_Reader reader;
    if (reader.ReadFile(path.c_str()) != IFSelect_RetDone || !reader.TransferRoots()) return false;
    auto face = reader.OneShape();
    GProp_GProps area;
    BRepGProp::SurfaceProperties(face, area);
    near(area.Mass(), 24, 1e-5);
    Bnd_Box box;
    BRepBndLib::AddOptimal(face, box, false, false);
    bounds(box, gp_Pnt(6, 4, 0));
  } else if (ext == "stl") {
    auto mesh = RWStl::ReadFile(path.c_str());
    if (mesh.IsNull() || !mesh->NbTriangles()) return false;
    Bnd_Box box;
    double area = 0;
    int count = 0;
    triangleMesh(mesh, {}, box, area, count);
    checkBox(box, area, count);
  } else {
    Document doc;
    occ::handle<RWMesh_CafReader> reader;
    if (ext == "obj") reader = new RWObj_CafReader();
    else reader = new RWGltf_CafReader();
    reader->SetDocument(doc.doc);
    reader->SetFillIncompleteDocument(false);
    reader->SetFileLengthUnit(ext == "obj" ? .001 : 1);
    reader->SetSystemLengthUnit(.001);
    reader->SetFileCoordinateSystem(ext == "obj" ? RWMesh_CoordinateSystem_Zup : RWMesh_CoordinateSystem_Yup);
    reader->SetSystemCoordinateSystem(RWMesh_CoordinateSystem_Zup);
    if (!reader->Perform(path.c_str(), {})) {
      NCollection_Sequence<TDF_Label> roots;
      doc.shapes()->GetFreeShapes(roots);
      require(roots.IsEmpty(), "partial read leaked data");
      return false;
    }
    checkMesh(doc.shapes()->GetOneShape());
  }
  return true;
}

void writeMesh(const TopoDS_Shape& box, const std::string& ext, const char* path) {
  Document doc;
  doc.shapes()->AddShape(box, false);
  RWMesh_CoordinateSystemConverter conv;
  conv.SetInputLengthUnit(.001);
  conv.SetInputCoordinateSystem(RWMesh_CoordinateSystem_Zup);
  conv.SetOutputLengthUnit(ext == "obj" ? .001 : 1);
  conv.SetOutputCoordinateSystem(ext == "obj" ? RWMesh_CoordinateSystem_Zup : RWMesh_CoordinateSystem_Yup);
  if (ext == "obj") {
    RWObj_CafWriter writer(path);
    writer.SetCoordinateSystemConverter(conv);
    require(writer.Perform(doc.doc, {}, {}), "OBJ write");
  } else {
    RWGltf_CafWriter writer(path, ext == "glb");
    writer.SetCoordinateSystemConverter(conv);
    require(writer.Perform(doc.doc, {}, {}), "glTF write");
  }
}
}

void checkMesh(const TopoDS_Shape& shape) {
  Bnd_Box box;
  double area = 0;
  int count = 0;
  for (TopExp_Explorer it(shape, TopAbs_FACE); it.More(); it.Next()) {
    TopLoc_Location loc;
    auto mesh = BRep_Tool::Triangulation(TopoDS::Face(it.Current()), loc);
    triangleMesh(mesh, loc, box, area, count);
  }
  checkBox(box, area, count);
}

void exchange(const TopoDS_Shape& box) {
  for (const std::string ext : {"igs", "stl", "obj", "gltf", "glb"}) {
    const auto path = "result." + ext;
    std::cout << "Checking " << ext << std::endl;
    for (auto prefix : {"bad.", "control.", "result."}) {
      bool valid = std::string(prefix) != "bad.";
      if (prefix + ext == path) {
        if (ext == "igs") {
          IGESControl_Writer writer("MM", 0);
          auto face = BRepBuilderAPI_MakeFace(gp_Pln(gp::XOY()), 0, 6, 0, 4).Face();
          require(writer.AddShape(face) && writer.Write(path.c_str()), "IGES write");
        } else if (ext == "stl") {
          StlAPI_Writer writer;
          writer.ASCIIMode() = false;
          require(writer.Write(box, path.c_str()), "STL write");
        } else writeMesh(box, ext, path.c_str());
      }
      bool ok = false;
      try { ok = read(prefix + ext, ext); }
      catch (const Standard_Failure&) { if (valid) throw; }
      require(ok == valid, "unexpected read status");
      require(!XCAFApp_Application::GetApplication()->NbDocuments(), "document leak");
    }
  }
}

std::string runCoverage() {
  try {
#ifdef __EMSCRIPTEN__
    setenv("CSF_IGESDefaults", "/occt/XSTEPResource", 1);
    setenv("CSF_XSMessage", "/occt/XSMessage", 1);
    setenv("CSF_SHMessage", "/occt/SHMessage", 1);
#endif
    exchange(model());
    return {};
  } catch (const std::exception& e) { return e.what(); }
  catch (...) { return "unknown exception"; }
}
#ifdef __EMSCRIPTEN__
EMSCRIPTEN_BINDINGS(coverage) { emscripten::function("runCoverage", &runCoverage); }
#else
int main() {
  auto error = runCoverage();
  std::cerr << error << std::endl;
  return !error.empty();
}
#endif
