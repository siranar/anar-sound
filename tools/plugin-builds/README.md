# Windows plugin builds

All plugins are cross-compiled on Ubuntu with MinGW-w64 (posix threads) and shipped
as single-file `.vst3` (pedalboard on Windows does not open bundle folders).
Dependencies: `mingw-w64 cmake ninja-build git`, plus JUCE's Linux headers for the
Linux build used to generate catalogs.

## LSP Plugins (LGPL-3.0)
`tools/build_lsp_windows.sh <outdir>` builds five grouped bundles.

## Dragonfly Reverb (GPL-3.0)
```
git clone --recursive https://github.com/michaelwillis/dragonfly-reverb
sh tools/plugin-builds/dragonfly.sh dragonfly-reverb WINDOWS=true CROSS_COMPILING=true \
   HAVE_CAIRO=false HAVE_VULKAN=false HAVE_DBUS=false PKG_CONFIG=false \
   CC=x86_64-w64-mingw32-gcc-posix CXX=x86_64-w64-mingw32-g++-posix \
   AR=x86_64-w64-mingw32-ar WINDRES=x86_64-w64-mingw32-windres
```
Output: `bin/<Name>.vst3/Contents/x86_64-win/<Name>.vst3`.

## Airwindows Consolidated (MIT; the binary includes JUCE 7, GPL-3.0)
```
git clone https://github.com/baconpaul/airwin2rack && cd airwin2rack
git submodule update --init --depth 1 libs/airwindows
cmake -S . -B build-win -G Ninja -DCMAKE_BUILD_TYPE=Release -DBUILD_JUCE_PLUGIN=ON \
   -DAWCO_ONJUCE7=ON -DCMAKE_TOOLCHAIN_FILE=<repo>/tools/plugin-builds/mingw-w64.cmake
ninja -C build-win airwin-consolidated_VST3
```
The final `juce_vst3_helper` step fails when cross-compiling (it is a Windows
program that writes `moduleinfo.json`); the plugin binary is already linked by then.
JUCE 8 refuses MinGW, so `-DAWCO_ONJUCE7=ON` is required.

`studio/fx/airwindows.json` (algorithm names, categories, descriptions and
parameter defaults) comes from `airwindows_dump.cpp`, linked against a Linux build:
```
g++ -O1 -std=c++17 -Isrc tools/plugin-builds/airwindows_dump.cpp build-lin/libairwin-registry.a \
   build-lin/libawdoc_resources.a -o dump && ./dump > airwindows.json
```

## Surge XT Effects
Not buildable here: Surge uses JUCE 8, which refuses MinGW. Needs MSVC or clang-cl.
