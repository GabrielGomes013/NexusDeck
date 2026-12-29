"""Baixa somente arquivos fixados em inputs.json e prepara QEMU x86_64."""
import sys,json,concurrent.futures,subprocess
from pathlib import Path
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'scripts'))
from prepare import fetch,cache
alpine='https://dl-cdn.alpinelinux.org/alpine/v3.22/'
deb='https://deb.debian.org/debian/pool/main/'
urls={
    'sources/patchelf-0.13.tar.bz2':'https://sources.buildroot.net/patchelf/patchelf-0.13.tar.bz2',
    'alpine.gz':alpine+'releases/x86_64/alpine-minirootfs-3.22.8-x86_64.tar.gz',
    'buildroot.tar.gz':'https://codeload.github.com/buildroot/buildroot/tar.gz/fdd5941e9753447802dc5fdcd67da3fc31f86659',
    'sources/queue.h':'https://raw.githubusercontent.com/NetBSD/src/03be82a6b173b3c62116b7a186067fed3004dd44/sys/sys/queue.h',
    'sources/libc6.deb':deb+'g/glibc/libc6_2.41-12+deb13u5_amd64.deb',
    'sources/libgcc-s1.deb':deb+'g/gcc-14/libgcc-s1_14.2.0-19_amd64.deb',
    'sources/libstdc++6.deb':deb+'g/gcc-14/libstdc++6_14.2.0-19_amd64.deb',
    'sources/libgmp10.deb':deb+'g/gmp/libgmp10_6.3.0+dfsg-3_amd64.deb',
    'sources/libmpc3.deb':deb+'m/mpclib3/libmpc3_1.3.1-1+b3_amd64.deb',
    'sources/libmpfr6.deb':deb+'m/mpfr4/libmpfr6_4.2.2-1_amd64.deb',
    'sources/linux-6.12.120.tar.xz':'https://cdn.kernel.org/pub/linux/kernel/v6.x/linux-6.12.120.tar.xz',
    'sources/busybox-1.38.0.tar.bz2':'https://busybox.net/downloads/busybox-1.38.0.tar.bz2',
    'sources/armv7-eabihf--musl--stable-2026.08-1.tar.xz':'https://toolchains.bootlin.com/downloads/releases/toolchains/armv7-eabihf/tarballs/armv7-eabihf--musl--stable-2026.08-1.tar.xz'
}
def get(pair):
    name,digest=pair
    url=alpine+'main/x86_64/'+Path(name).name if name.endswith('.apk') else urls[name]
    fetch(name,url,digest)
if __name__=='__main__':
    items=json.loads((root/'buildroot/inputs.json').read_text())
    with concurrent.futures.ThreadPoolExecutor(4) as pool:list(pool.map(get,items.items()))
    fetch('qemu.exe','https://qemu.weilnetz.de/w64/qemu-w64-setup-20261218.exe','43314f79211c787b33cbee2647fd7dadeb95d805643c34613279663177a1e64a')
    if not (cache/'qemu/qemu-img.exe').exists():
        subprocess.run([cache/'extract/7z.exe','x','qemu.exe','-oqemu','-y','qemu-img.exe','qemu-system-x86_64.exe',r'share\*.bin'],cwd=cache,check=True)
    print('Manifesto conferido:',len(items))
