"""Dependências locais fixadas. Reaproveita os pacotes do laboratório de vídeo."""
from pathlib import Path
from hashlib import sha256
import json, sys, urllib.request, zipfile, subprocess, concurrent.futures
root=Path(__file__).resolve().parents[1]
cache=root/'emulator/cache'
cache.mkdir(exist_ok=True,parents=True)

def fetch(file,url,digest):
    path=cache/file
    path.parent.mkdir(exist_ok=True,parents=True)
    if not path.exists():
        tmp=path.with_suffix(path.suffix+'.part')
        with urllib.request.urlopen(url,timeout=120) as src,tmp.open('wb') as dst:
            while chunk:=src.read(1024*256):
                dst.write(chunk)
        if sha256(tmp.read_bytes()).hexdigest()!=digest:
            raise ValueError(file)
        tmp.replace(path)
    if sha256(path.read_bytes()).hexdigest()!=digest:
        raise ValueError(file)
    return path

if __name__=='__main__' and 'builder' in sys.argv:
    alpine='https://dl-cdn.alpinelinux.org/alpine/v3.22/'
    rel=alpine+'releases/x86_64/'
    fetch('alpine.gz',rel+'alpine-minirootfs-3.22.8-x86_64.tar.gz','2d7f46af9b7e86ad64ebeba3fe9b75b62dd5b259e708afb2ab21268f627696e5')
    fetch('vmlinuz-virt',rel+'netboot/vmlinuz-virt','8ce908a8cb28d55adcacacf8a16609fa400e07a8826f0084ae5b13b8cb91b9ab')
    fetch('buildroot.tar.gz','https://codeload.github.com/buildroot/buildroot/tar.gz/fdd5941e9753447802dc5fdcd67da3fc31f86659','32a4530085a1a7a472c5ccb0514aa8911049e06740ec7151b0df6dc1cc35aefb')
    packages=json.loads((root/'buildroot/alpine-packages.json').read_text())
    def apk(item):
        name,digest=item
        fetch('apks/'+name,alpine+'main/x86_64/'+name,digest)
    with concurrent.futures.ThreadPoolExecutor(5) as pool:
        list(pool.map(apk,packages.items()))
    if sha256((cache/'qemu.exe').read_bytes()).hexdigest()!='43314f79211c787b33cbee2647fd7dadeb95d805643c34613279663177a1e64a':
        raise ValueError('QEMU')
    subprocess.run([cache/'extract/7z.exe','x','qemu.exe','-oqemu','-y','qemu-system-x86_64.exe',r'share\*.bin'],cwd=cache,check=True)
elif __name__=='__main__':
    fetch('buildroot.tar.gz','https://codeload.github.com/buildroot/buildroot/tar.gz/fdd5941e9753447802dc5fdcd67da3fc31f86659','32a4530085a1a7a472c5ccb0514aa8911049e06740ec7151b0df6dc1cc35aefb')
    wheel=fetch('zig.whl','https://files.pythonhosted.org/packages/b9/6b/8ab0853a312108b4089747486366b824b5da89773cb56f661f9994de17db/ziglang-0.15.2-py3-none-win_amd64.whl','ca80dc9c70dbdfdd9ee51d000de3501a95d33d9782ab9ab9b56f700484ebcd83')
    if not (cache/'compiler/ziglang/zig.exe').exists():
        with zipfile.ZipFile(wheel) as z:z.extractall(cache/'compiler')
