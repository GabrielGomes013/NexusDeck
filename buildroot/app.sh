#!/bin/sh
set -eu
cc="$HOST_DIR/bin/arm-linux-gcc"
if [ ! -x "$cc" ]; then cc=/work/cross/bin/arm-linux-gcc; fi
"$cc" -Os -s -static -marm -ffreestanding -fomit-frame-pointer -fno-stack-protector -nostdlib -Wl,-e,_start touch.c -lc -lgcc -o "$1/touch"

"$cc" -Os -s -static -marm -ffreestanding -fomit-frame-pointer -fno-stack-protector -nostdlib -Wl,-e,_start meter.c -lc -lgcc -o "$1/meter"

"$cc" -Os -s -static -marm -ffreestanding -fomit-frame-pointer -fno-stack-protector -nostdlib -Wl,-e,_start controls.c -lc -lgcc -o "$1/controls"
