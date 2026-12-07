set -e
cd "$1"; shift
make -C dpf/dgl USE_FILE_BROWSER=false "$@" -j4
for p in hall-reverb room-reverb plate-reverb early-reflections; do make -C plugins/dragonfly-$p vst3 "$@" -j4; done
