# FFmpeg 6.1.2 (LGPL 2.1), built with ffmpeg.sh, goes into the DLL; FF = its install folder
FF=${FF:-/tmp/ffsrc/out}
i686-w64-mingw32-gcc -O2 -msse2 -std=gnu99 -Wall -Wno-misleading-indentation -Wno-unused-function -Wno-incompatible-pointer-types -Wno-cast-function-type -Wno-missing-braces -I$FF/include -shared -static -s -Wl,--gc-sections,--dynamicbase,--nxcompat -o RTK12_EN.dll rtk12_en.c -L$FF/lib -lavformat -lavcodec -lavutil -lm -lbcrypt -lgdi32 -luser32 -ladvapi32 -lwinmm -lole32 -luuid -ldxguid
