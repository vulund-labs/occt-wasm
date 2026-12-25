#include "model.hpp"
#include <BRepPrimAPI_MakeBox.hxx>
#include <STEPCAFControl_Reader.hxx>
#include <STEPCAFControl_Writer.hxx>
#include <TDocStd_Document.hxx>
#include <XCAFApp_Application.hxx>
#include <XCAFDoc_DocumentTool.hxx>
#include <XCAFDoc_ShapeTool.hxx>
#include <algorithm>
#include <sstream>
#include <stdexcept>

namespace cad {
namespace {
struct Document {
  occ::handle<TDocStd_Document> doc;
  Document() { XCAFApp_Application::GetApplication()->NewDocument("BinXCAF", doc); }
  ~Document() { XCAFApp_Application::GetApplication()->Close(doc); }
  auto shapes() const { return XCAFDoc_DocumentTool::ShapeTool(doc->Main()); }
};
}

std::string exportFixture() {
  Document file;
  auto tool = file.shapes();
  auto part = tool->AddShape(BRepPrimAPI_MakeBox(2, 3, 4).Shape(), false);
  auto assembly = tool->NewShape();
  for (double x : {0., 12.}) {
    gp_Trsf tr;
    tr.SetTranslation(gp_Vec(x, 0, 0));
    tool->AddComponent(assembly, part, TopLoc_Location(tr));
  }
  tool->UpdateAssemblies();
  STEPCAFControl_Writer writer;
  std::ostringstream data;
  if (!writer.Transfer(file.doc) || writer.WriteStream(data) != IFSelect_RetDone)
    throw std::runtime_error("STEP write failed");
  return data.str();
}

Model importStep(const std::string& bytes) {
  Document file;
  std::istringstream data(bytes);
  STEPCAFControl_Reader reader;
  if (reader.ReadStream("model.step", data) != IFSelect_RetDone || !reader.Transfer(file.doc))
    throw std::runtime_error("STEP read failed");
  auto tool = file.shapes();
  NCollection_Sequence<TDF_Label> roots;
  tool->GetFreeShapes(roots);
  if (roots.IsEmpty()) throw std::runtime_error("Empty STEP");
  Model model{tool->GetOneShape()};
  std::vector<TDF_Label> definitions;
  for (const auto& root : roots) {
    NCollection_Sequence<TDF_Label> parts;
    tool->GetComponents(root, parts);
    for (const auto& part : parts) {
      TDF_Label definition;
      if (!tool->GetReferredShape(part, definition)) throw std::runtime_error("Broken reference");
      if (std::find(definitions.begin(), definitions.end(), definition) == definitions.end())
        definitions.push_back(definition);
      auto placement = tool->GetLocation(root) * tool->GetLocation(part);
      model.offsets.push_back(placement.Transformation().TranslationPart().X());
    }
  }
  model.definitions = definitions.size();
  return model;
}
}
