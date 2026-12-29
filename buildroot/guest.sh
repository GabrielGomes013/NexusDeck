#!/bin/sh
export PATH=/usr/bin:/bin:/usr/sbin:/sbin HOME=/root
mount -t proc proc /proc
mount -t sysfs sysfs /sys
mount -t devtmpfs dev /dev
ln -snf /proc/self/fd /dev/fd
set -e
trap 'poweroff -f' EXIT
echo BR_START
apk add --no-network --force-non-repository /apks/*.apk >/tmp/install 2>&1 || { tail /tmp/install; exit 1; }
mkdir /br
tar -xf /br.tar.gz --strip-components=1 -C /br
cd /br
cp /nexus_defconfig configs/
echo BR_CONFIG
make -j2 nexus_defconfig
echo BEGIN_CONFIG
grep -E '^BR2_(arm=|cortex_a7=|ARM_EABIHF=|TOOLCHAIN_BUILDROOT_MUSL=|TARGET_GENERIC_HOSTNAME=|TARGET_ROOTFS_CPIO)' .config
echo END_CONFIG
make -j2 skeleton-init-sysv
test -s output/target/etc/fstab
test -s output/target/etc/profile
tar -C output/target -czf /tmp/base.tgz .
echo BEGIN_BASE
busybox base64 /tmp/base.tgz
echo END_BASE
echo BR_BASE_OK
