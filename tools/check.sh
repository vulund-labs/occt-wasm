#!/bin/sh
# Only mount the verification sources and the specified candidate directory.
set -eu
folder=$1
shift
image=$(python3 -c 'import json;print(json.load(open("dependencies.lock.json"))["emscripten"]["image"])')
docker build --build-arg TOOLCHAIN="$image" -t occt-sdk-tests -f tests/Dockerfile .
export RELEASE_COMMIT=${RELEASE_COMMIT:-$(git rev-parse HEAD)}
export RELEASE_RUN=${GITHUB_RUN_ID:-0}
docker run --rm --init -e RELEASE_COMMIT -e RELEASE_RUN \
  -v "$PWD/CHANGELOG.md:/work/CHANGELOG.md:ro" -v "$PWD/RUNTIME.md:/work/RUNTIME.md:ro" --network none --shm-size=1g \
  -v "$PWD/$folder:/work/out" -v "$PWD/examples:/work/examples:ro" \
  -v "$PWD/tests:/work/tests:ro" -v "$PWD/tools:/work/tools:ro" \
  -v "$PWD/cmake:/work/cmake:ro" -v "$PWD/dependencies.lock.json:/work/dependencies.lock.json:ro" \
  occt-sdk-tests sh tests/suite.sh "$@"
