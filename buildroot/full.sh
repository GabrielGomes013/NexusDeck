#!/bin/sh
# Executar em Linux nativo com dependências de compilação do Buildroot.
set -eu
root=$(CDPATH='' cd "$(dirname "$0")/.." && pwd)
cache="$root/emulator/cache"
test -s "$cache/panel.raw"
test -s "$cache/buildroot.tar.gz"
work=$(mktemp -d /tmp/nexusdeck.XXXXXX)
echo "Diretório de compilação $work"
cd "$work"
echo "32a4530085a1a7a472c5ccb0514aa8911049e06740ec7151b0df6dc1cc35aefb  $cache/buildroot.tar.gz" | sha256sum -c -
tar -xf "$cache/buildroot.tar.gz" --strip-components=1
mkdir overlay
cp "$cache/panel.raw" overlay/
cp "$root/embedded-linux/touch-init" overlay/nexus-init
chmod 755 overlay/nexus-init
cp "$root/embedded-linux/touch.c" .
cp "$root/buildroot/nexus_defconfig" configs/
echo 'BR2_ROOTFS_OVERLAY="overlay"' >> configs/nexus_defconfig
make nexus_defconfig
make -j2 toolchain
output/host/bin/arm-buildroot-linux-musleabihf-gcc -Os -s -static -marm -ffreestanding -fomit-frame-pointer -fno-stack-protector -nostdlib -Wl,-e,_start touch.c -lgcc -o overlay/touch
python3 "$root/buildroot/modules.py" overlay
make -j2
cp output/images/rootfs.cpio.gz "$cache/buildroot.gz"
echo "Imagem pronta em $cache/buildroot.gz"
