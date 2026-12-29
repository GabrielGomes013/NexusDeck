#!/bin/sh
set -e
export PATH=/usr/bin:/bin:/usr/sbin:/sbin HOME=/root
mount -t proc proc /proc
mount -t sysfs sysfs /sys
mount -t devtmpfs dev /dev
ln -snf /proc/self/fd /dev/fd
trap 'echo BUILD_STOP; sync; cd /; umount /work || :; poweroff -f' EXIT
apk add --no-network --force-non-repository /apks/*.apk >/tmp/installed 2>&1 || { tail /tmp/installed; exit 1; }
for i in crc32c_generic crc16 mbcache jbd2 ext4 virtio_blk; do insmod /$i.ko; done
sleep 1
mkdir /work /input
if [ -f /fresh ]; then mkfs.ext4 -q -F -L nexusvm /dev/vda; fi
ls -l /dev/vd*
cat /proc/filesystems | grep ext4
mount -t ext4 /dev/vda /work || { dmesg | tail -18; exit 1; }
echo DISK_READY
tar -xf /dev/vdb -C /input
cd /input
for deb in *.deb; do ar p "$deb" data.tar.xz | tar -xJf - -C /; done
mkdir -p /lib64
ln -snf /usr/lib/x86_64-linux-gnu/ld-linux-x86-64.so.2 /lib64/ld-linux-x86-64.so.2
mkdir -p /lib/x86_64-linux-gnu
cp -a /usr/lib/x86_64-linux-gnu/*.so* /lib/x86_64-linux-gnu/
if [ ! -f /work/cross.ok ]; then
    mkdir -p /work/cross
    tar -xf cross.tar -C /work/cross --strip-components=1
    touch /work/cross.ok
fi
echo 'int main(void){return 0;}' | /work/cross/bin/arm-linux-gcc -x c - -o /tmp/check
file /tmp/check
if [ ! -f /work/br.ok ]; then
    mkdir -p /work/br
    tar -xf buildroot.tar.gz --strip-components=1 -C /work/br
    touch /work/br.ok
fi
cd /work/br
mkdir -p dl/busybox dl/linux overlay output/host/bin output/host/sbin
mkdir -p dl/musl-compat-headers dl/patchelf
cp /input/patchelf-0.13.tar.bz2 dl/patchelf/
cp /input/queue.h dl/musl-compat-headers/
cp -u /input/linux-*.tar.xz dl/linux/
cp -u /input/busybox-* dl/busybox/
cp /input/complete_defconfig configs/
for src in /input/controls.c /input/nexus.* /input/meter.c /input/touch.c /input/app.sh; do
    cmp -s "$src" "./${src##*/}" || cp "$src" ./
done
cp /input/panel.raw /input/windows.raw /input/controls.raw overlay/
cp /input/touch-init overlay/nexus-init
chmod +x overlay/nexus-init app.sh
# Use the Alpine host utilities without rebuilding them under TCG.
ln -sf /usr/bin/fakeroot output/host/bin/fakeroot
ln -sf "$(command -v depmod)" output/host/sbin/depmod
sed -i '/^\s*host-kmod \\/d' linux/linux.mk
sed -i 's/host-fakeroot host-makedevs/host-makedevs/' fs/common.mk
sed -i 's/cpio $(ROOTFS_CPIO_OPTS) --quiet/cpio $(ROOTFS_CPIO_OPTS)/' fs/cpio/cpio.mk
# Buildroot applies its own patch for --make-rpath-relative.
if [ -L output/host/bin/patchelf ]; then unlink output/host/bin/patchelf; fi
sed -i '/^PACKAGES := $(filter-out host-kmod host-patchelf,/d' Makefile
if ! grep -q 'filter-out host-kmod,' Makefile; then
    sed -i '/^host-finalize: $(PACKAGES)/i PACKAGES := $(filter-out host-kmod,$(PACKAGES))' Makefile
fi
export FORCE_UNSAFE_CONFIGURE=1
if ! cmp -s configs/complete_defconfig ../applied; then
    make -j2 complete_defconfig
    cp configs/complete_defconfig ../applied
fi
grep -E '^BR2_(LINUX_KERNEL_VERSION|TOOLCHAIN_EXTERNAL_PATH|TOOLCHAIN_EXTERNAL_BOOTLIN_ARMV7_EABIHF_MUSL_STABLE|LINUX_KERNEL_CUSTOM_CONFIG_FILE|PACKAGE_BUSYBOX_CONFIG)=' .config
if [ -x output/host/bin/arm-linux-gcc ]; then
    mkdir -p /tmp/check-app
    HOST_DIR=/work/br/output/host ./app.sh /tmp/check-app
    file /tmp/check-app/touch /tmp/check-app/meter /tmp/check-app/controls
fi
echo BUILD_RUNNING
if ! grep -q 'NEXUS_PACKAGES' Makefile; then
    echo '$(info NEXUS_PACKAGES $(PACKAGES))' >> Makefile
fi
test ! -f ../progress || cp ../progress ../previous-progress
echo RESUME
tail -3 ../previous-progress 2>/dev/null | cut -c1-150 || :
setsid make -j2 all >../progress 2>&1 & job=$!
while kill -0 "$job" 2>/dev/null; do
    echo "STATUS $(cut -d. -f1 /proc/uptime)s $(wc -l < ../progress) lines"
    tail -250 ../progress | grep -E '^(>>>| +([A-Z]{2,}|HOSTCC) +|.*error:)' | tail -1 | cut -c1-150 || :
    tail -1 ../progress | cut -c1-125
    if read -t 15 command </dev/ttyS0; then
        if [ "$command" = PAUSE ]; then
            python3 -c 'import os,signal,sys; os.killpg(int(sys.argv[1]),signal.SIGTERM)' "$job" || kill "$job" || :
            wait "$job" || :
            sync
            echo NEXUS_PAUSED
            exit 0
        fi
    fi
done
wait "$job" || { grep NEXUS_PACKAGES ../progress | tail -1; tail -45 ../progress; exit 1; }
test -s output/images/zImage
test -s output/images/rootfs.cpio.gz
cp output/build/linux-6.12.120/.config output/images/kernel.config
cp .config output/images/buildroot.config
tar -C output/images -cf /dev/vdc zImage rootfs.cpio.gz kernel.config buildroot.config
echo NEXUS_BUILD_OK
