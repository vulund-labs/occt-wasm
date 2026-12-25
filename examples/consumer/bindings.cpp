#include "model.hpp"
#include <emscripten/bind.h>
#include <emscripten/heap.h>
#include <cstdlib>
#include <limits>
#include <map>

namespace {
using namespace emscripten;
using Id = uint32_t;

// One registry per module worker. Never recycle a public ID, even after close.
std::map<Id, cad::Model> models;
Id nextId = 1;

template<class Factory> Id create(Factory factory) {
  if (!nextId) return 0;
  try {
    models.emplace(nextId, factory());
    return nextId++;
  } catch (...) {
    return 0;
  }
}

template<class T, class Operation> T inspect(Id id, Operation operation) {
  try {
    return T(operation(models.at(id)));
  } catch (...) {
    return T(val::null());
  }
}

template<class T> val copy(const std::vector<T>& values) {
  // Own the bytes on the JS side before a subsequent call grows the WASM heap.
  return val(typed_memory_view(values.size(), values.data())).call<val>("slice");
}

EMSCRIPTEN_DECLARE_VAL_TYPE(Stats);
Stats stats(Id id) {
  return inspect<Stats>(id, [](const cad::Model& model) {
    val result = val::object();
    result.set("volume", cad::volume(model));
    result.set("offsets", copy(model.offsets));
    result.set("definitions", model.definitions);
    return result;
  });
}

EMSCRIPTEN_DECLARE_VAL_TYPE(Distance);
Distance measure(Id id) {
  return inspect<Distance>(id, [](const cad::Model& model) {
    auto m = cad::measure(model);
    val result = val::object();
    result.set("distance", m.distance);
    result.set("first", val::array(m.first.begin(), m.first.end()));
    result.set("second", val::array(m.second.begin(), m.second.end()));
    return result;
  });
}

EMSCRIPTEN_DECLARE_VAL_TYPE(Triangles);
Triangles mesh(Id id, double deflection) {
  return inspect<Triangles>(id, [deflection](const cad::Model& model) {
    auto mesh = cad::tessellate(model, deflection);
    val result = val::object();
    result.set("positions", copy(mesh.positions));
    result.set("indices", copy(mesh.indices));
    result.set("faceOffsets", copy(mesh.faceOffsets));
    return result;
  });
}

std::string fixture() {
  try { return cad::exportFixture(); }
  catch (...) { return {}; }
}

void init() {
  setenv("CSF_STEPDefaults", "/occt/XSTEPResource", 1);
  setenv("CSF_XSMessage", "/occt/XSMessage", 1);
  setenv("CSF_SHMessage", "/occt/SHMessage", 1);
}
}

EMSCRIPTEN_BINDINGS(cad_example) {
  using namespace emscripten;
  register_type<Stats>("{volume: number, offsets: Float64Array, definitions: number} | null");
  register_type<Distance>("{distance: number, first: number[], second: number[]} | null");
  register_type<Triangles>("{positions: Float32Array, indices: Uint32Array, faceOffsets: Uint32Array} | null");
  function("initResources", &init);
  function("cut", +[]() { return create(cad::cut); });
  function("stats", &stats);
  function("measure", &measure);
  function("mesh", &mesh);
  function("exportFixture", &fixture);
  function("openStep", +[](const std::string& data) {
    return create([&] { return cad::importStep(data); });
  });
  function("release", +[](Id id) { return models.erase(id) != 0; });
  function("close", +[]() { models.clear(); });
  function("live", +[]() { return unsigned(models.size()); });
  function("heapBytes", +[]() { return unsigned(emscripten_get_heap_size()); });
}
