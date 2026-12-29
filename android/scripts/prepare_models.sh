#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
ASSETS=app/src/main/assets/models
mkdir -p "$ASSETS/whisper" "$ASSETS/tts" app/libs
download() {
  local url="$1" out="$2"
  if [[ -s "$out" ]]; then return; fi
  curl --fail --location --retry 3 --connect-timeout 20 --max-time 600 "$url" -o "${out}.part"
  mv "${out}.part" "$out"
}
download https://huggingface.co/csukuangfj/sherpa-onnx-libs/resolve/main/android/aar/1.12.21/sherpa-onnx-static-link-onnxruntime-1.12.21.aar app/libs/sherpa-onnx.aar
echo '6d1bf9a2ede218d9f33115f494058b83ae5c2af8a8275e64353c3de8c83a2603  app/libs/sherpa-onnx.aar' | sha256sum -c
unzip -tq app/libs/sherpa-onnx.aar
ASR=https://huggingface.co/csukuangfj/sherpa-onnx-whisper-tiny/resolve/main
for f in tiny-encoder.int8.onnx tiny-decoder.int8.onnx tiny-tokens.txt; do
  download "$ASR/$f" "$ASSETS/whisper/$f"
done
if [[ ! -s "$ASSETS/tts/es_MX-ald-medium.onnx" || ! -s "$ASSETS/tts/tokens.txt" || ! -d "$ASSETS/tts/espeak-ng-data" ]]; then
  tmp="$(mktemp -d)"; trap 'rm -rf "$tmp"' EXIT
  download https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models/vits-piper-es_MX-ald-medium.tar.bz2 "$tmp/tts.tar.bz2"
  echo "c60cf7bc853eb01a875fba0756523fecf9d9f46c763b19785d223fc981fb4fb6  $tmp/tts.tar.bz2" | sha256sum -c
  tar -xjf "$tmp/tts.tar.bz2" -C "$tmp"
  cp -a "$tmp/vits-piper-es_MX-ald-medium/." "$ASSETS/tts/"
fi
for f in whisper/tiny-encoder.int8.onnx whisper/tiny-decoder.int8.onnx whisper/tiny-tokens.txt tts/es_MX-ald-medium.onnx tts/tokens.txt tts/espeak-ng-data/phontab; do
  test -s "$ASSETS/$f"
done
echo "Modelos locales preparados"
du -sh "$ASSETS" app/libs
