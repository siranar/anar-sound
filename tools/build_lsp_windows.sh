#!/bin/sh
# Cross-compiles LSP Plugins (LGPL-3.0) for Windows x64 as several small VST3 bundles.
#
# One bundle with all 198 plugins makes every load cost about 60 MB and 1.3 s,
# because the host opens each plugin in the bundle to read its details.
# Bundles of related plugins keep that near 6 MB and 0.1 s.
#
# Needs (Ubuntu): mingw-w64, g++, make, git, php-cli, libsndfile1-dev.
# usage: tools/build_lsp_windows.sh [outdir] [tag]
set -eu

OUT="${1:-$PWD/build/lsp-win}"
TAG="${2:-}"
T=x86_64-w64-mingw32
SRC="$OUT/src"
mkdir -p "$OUT/bundles"

GROUPS="
dynamics:COMPRESSOR DEESSER LIMITER GATE EXPANDER DYNA_PROCESSOR CLIPPER AUTOGAIN BEAT_BREATHER GOTT_COMPRESSOR
multiband:MB_COMPRESSOR MB_LIMITER MB_CLIPPER MB_GATE MB_EXPANDER MB_DYNA_PROCESSOR CROSSOVER
eq:PARA_EQUALIZER GRAPH_EQUALIZER FILTER SURGE_FILTER LOUD_COMP MATCHER
space:IMPULSE_REVERB IMPULSE_RESPONSES ROOM_BUILDER ART_DELAY SLAP_DELAY COMP_DELAY CHORUS FLANGER PHASER
analysis:SPECTRUM_ANALYZER PHASE_DETECTOR REFERENCER OSCILLOSCOPE PROFILER LATENCY_METER
"

if [ ! -d "$SRC/.git" ]; then
    git clone -q --depth 1 ${TAG:+--branch "$TAG"} https://github.com/lsp-plugins/lsp-plugins.git "$SRC"
fi

# MinGW ships GL/gl.h, LSP includes gl/gl.h (Windows is case-insensitive).
INC="$(dirname "$(command -v $T-gcc)")/../$T/include"
[ -e "$INC/gl" ] || sudo ln -s GL "$INC/gl"

export CC=$T-gcc-posix CXX=$T-g++-posix AR=$T-ar LD=$T-ld AS=$T-as \
       RANLIB=$T-ranlib OBJCOPY=$T-objcopy STRIP=$T-strip

cd "$SRC"
cp plugins.mk plugins.mk.orig

echo "$GROUPS" | while IFS=: read -r name mods; do
    [ -n "$name" ] || continue
    [ -e "$OUT/bundles/lsp-$name.vst3" ] && continue  # already built: delete it to rebuild
    echo "== lsp-$name: $mods"
    {
        sed -n '1,/^PLUGIN_DEPENDENCIES/p' plugins.mk.orig | sed '$d'
        printf 'PLUGIN_DEPENDENCIES     = \\\n'
        for m in $mods; do printf '  LSP_PLUGINS_%s \\\n' "$m"; done
        printf '\n'
        sed -n '/^PLUGIN_DEPENDENCIES/,$p' plugins.mk.orig | sed '1,/^$/d'
    } > plugins.mk

    rm -rf .build .config.mk "$OUT/install"
    PROCESSOR_ARCHITECTURE=x86_64 make config PLATFORM=Windows ARCHITECTURE=x86_64 \
        ADD_FEATURES=crosscompile FEATURES='vst3 ui' PREFIX="$OUT/install" > /dev/null

    # The build runs some of its own tools on the build machine. Make that part a
    # plain Linux build, and link the plugin statically so it needs no MinGW DLLs.
    sed -i -E \
      -e 's/^(HOST_C(XX)?FLAGS=.*) -DWINVER=0x600 -D_WIN32_WINNT=0x600/\1 -DUSE_LIBSNDFILE/' \
      -e 's|^HOST_LDFLAGS=.*|HOST_LDFLAGS=-m elf_x86_64 -r|' \
      -e 's|^HOST_EXE_FLAGS=.*|HOST_EXE_FLAGS=-march=x86-64 -m64 -Wl,--gc-sections|' \
      -e 's/^(HOST_LIB(D2D1|DWRITE|GDI32|MPR|MSACM|OLE|OPENGL32|SHLWAPI|UUID|WINCODEC|WINMM)_LDFLAGS)=.*/\1=/' \
      -e 's|^HOST_LSP_RUNTIME_LIB_LDFLAGS=.*|HOST_LSP_RUNTIME_LIB_LDFLAGS=-lsndfile -lpthread -ldl|' \
      -e 's|^(SO_FLAGS=.* -shared  -fPIC)|\1 -static|' \
      .config.mk

    make fetch > /dev/null  # each group needs its own plugin modules
    make -j"$(nproc)" > "$OUT/build-$name.log" 2>&1
    make install > /dev/null

    # pedalboard's Windows build opens a .vst3 only as a single file, not as a bundle
    # folder, so the plugin binary itself becomes lsp-<group>.vst3.
    dst="$OUT/bundles/lsp-$name.vst3"
    rm -rf "$dst"
    cp "$OUT/install/lib/vst3/lsp-plugins.vst3/Contents/x86_64-win/lsp-plugins.vst3" "$dst"
    $STRIP --strip-unneeded "$dst"
    mkdir -p "$OUT/bundles/licenses"
    cp COPYING COPYING.LESSER "$OUT/bundles/licenses/"
    git rev-parse HEAD > "$OUT/bundles/licenses/SOURCE_REVISION"
    if $T-objdump -p "$dst" | grep -qi "libwinpthread\|libstdc\|libgcc"; then
        echo "error: lsp-$name still depends on MinGW runtime DLLs" >&2
        exit 1
    fi
done

cp plugins.mk.orig plugins.mk
ls -1 "$OUT/bundles"
