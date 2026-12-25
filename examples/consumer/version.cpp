#include <emscripten/bind.h>

namespace {
using namespace emscripten;
EMSCRIPTEN_DECLARE_VAL_TYPE(Build);
Build version() {
  auto result = val::object();
  result.set("occt", std::string(OCCT_RELEASE));
  result.set("vulund", std::string(VULUND_RELEASE));
  result.set("emscripten", std::string(EM_RELEASE));
  result.set("architecture", std::string("wasm32"));
#ifdef __wasm_simd128__
  result.set("simd", true);
#else
  result.set("simd", false);
#endif
  result.set("optimization", std::string(LINK_PROFILE));
  return Build(result);
}
}

EMSCRIPTEN_BINDINGS(sdk_info) {
  using namespace emscripten;
  register_type<Build>("{occt: string, vulund: string, emscripten: string, architecture: string, simd: boolean, optimization: string}");
  function("version", &version);
}
