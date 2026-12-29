"""Linux ARMv7 mínimo em QEMU virt. Executar com Python 3.11+ no Windows."""
from pathlib import Path
from hashlib import sha256
from io import BytesIO
import subprocess, tarfile, gzip, re, time, lzma, struct, zlib
ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT/'emulator/cache'

def busybox():
    deb = (CACHE/'busy.deb').read_bytes()
    if sha256(deb).hexdigest()!='8b35210e08d559ecc0ddb660dd96f6f9694f69eb27f1dc608f5eeda56d94509e':
        raise ValueError('BusyBox inesperado')
    i=8
    while i+60<=len(deb):
        size=int(deb[i+48:i+58])
        if deb[i:].startswith(b'data.tar'):
            with tarfile.open(fileobj=BytesIO(deb[i+60:i+60+size])) as t:
                member=next(m for m in t if m.name.endswith('/bin/busybox') and m.isfile())
                return t.extractfile(member).read()
        i+=60+size+size%2
    raise ValueError('Pacote deb inválido')

def ramdisk(touch=False):
    buf=bytearray()
    def entry(name,mode,data=b'',major=0,minor=0):
        fields=[len(buf)+1,mode,0,0,1,0,len(data),0,0,major,minor,len(name)+1,0]
        buf.extend(('070701'+''.join('%08x'%n for n in fields)+name+'\0').encode())
        buf.extend(bytes(-len(buf)%4))
        buf.extend(data)
        buf.extend(bytes(-len(buf)%4))
    for d in ('bin','dev','proc'):
        entry(d,0o40755)
    entry('dev/console',0o20600,b'',5,1)
    entry('bin/busybox',0o100755,busybox())
    entry('bin/sh',0o120777,b'busybox')
    init='touch-init' if touch else 'init'
    entry('init',0o100755,(ROOT/'embedded-linux'/init).read_bytes().replace(b'\r',b''))
    for i,mod in enumerate(done.values()):
        entry(f'mod{i:02}.ko',0o100644,mod)
    if touch:
        from skeleton import install
        install(CACHE,entry)
        entry('touch',0o100755,(CACHE/'touch').read_bytes())
        entry('panel.raw',0o100644,(CACHE/'panel.raw').read_bytes())
    else:
        entry('screen.raw',0o100644,(CACHE/'screen.raw').read_bytes())
    entry('sys',0o40755)
    entry('TRAILER!!!',0)
    (CACHE/('touch.gz' if touch else 'init.gz')).write_bytes(gzip.compress(buf,mtime=0))

linux=(CACHE/'linux.deb').read_bytes()
if sha256(linux).hexdigest()!='5eaa6e3941a84c91e9327fa28c63ce39b18834481d1247295e2715ad60fe70ea':
    raise ValueError('Pacote Linux inesperado')
offset=linux.index(b'data.tar.xz')+60
t=tarfile.open(fileobj=BytesIO(lzma.decompress(linux[offset:],format=lzma.FORMAT_XZ)))
(CACHE/'vmlinuz').write_bytes(t.extractfile('./boot/vmlinuz-6.12.117+deb13-armmp').read())
mods={m.name.split('/')[-1].split('.')[0].replace('-','_'):m for m in t if m.name.endswith('.ko.xz')}
done={}
def add(key):
    if key in done: return
    b=lzma.decompress(t.extractfile(mods[key]).read())
    deps=re.search(rb'\0depends=([^\0]*)',b)[1].decode()
    for d in deps.split(','):
        if d: add(d.replace('-','_'))
    done[key]=b
add('virtio_mmio')
add('virtio_gpu')
print(list(done))

if __name__=='__main__':
    if sha256((CACHE/'vmlinuz').read_bytes()).hexdigest()!='1a5b58e752f586291644154ac97cfab4b9aa8236721b68c7fc675d15f746a66d':
        raise ValueError('Kernel inesperado')
    ramdisk()
    args=[CACHE/'qemu/qemu-system-arm.exe','-M','virt,highmem=off','-global','virtio-mmio.force-legacy=false','-device','virtio-gpu-device,xres=1280,yres=800','-cpu','cortex-a7','-m','1024',
          '-nic','none','-display','none','-monitor','stdio','-serial','file:serial.log','-no-reboot',
          '-kernel','vmlinuz','-initrd','init.gz','-append','console=ttyAMA0 quiet vt.global_cursor_default=0 consoleblank=0 panic=1 rdinit=/init']
    log=CACHE/'serial.log'
    log.write_bytes(b'')
    (CACHE/'frame.ppm').write_bytes(b'')
    with subprocess.Popen(args,cwd=CACHE,stdin=subprocess.PIPE,stdout=subprocess.DEVNULL) as vm:
        try:
            deadline=time.monotonic()+60
            while vm.poll() is None and time.monotonic()<deadline:
                if 'NEXUS_READY' in log.read_text(errors='replace'):
                    time.sleep(.45)
                    vm.stdin.write(b'screendump frame.ppm\n')
                    vm.stdin.flush()
                    break
                time.sleep(.15)
            vm.wait(timeout=12)
        finally:
            if vm.poll() is None: vm.kill()
    result=log.read_text(errors='replace')
    print(result)
    if vm.returncode or not all(s in result for s in ['NEXUS_READY','armv7l','NEXUS_FB 1280,800 32 5120','Power down']):
        raise RuntimeError('Boot ARM incompleto')
    ppm=(CACHE/'frame.ppm')
    if ppm.stat().st_mtime < log.stat().st_mtime-12:
        raise RuntimeError('Captura antiga')
    magic,wh,depth,rgb=ppm.read_bytes().split(b'\n',3)
    raw=(CACHE/'screen.raw').read_bytes()
    if (magic,wh,depth)!=(b'P6',b'1280 800',b'255') or any(rgb[i::3]!=raw[2-i::4] for i in range(3)):
        raise RuntimeError('Imagem diferente do padrão')
    def chunk(tag,payload):
        return struct.pack('>I',len(payload))+tag+payload+struct.pack('>I',zlib.crc32(tag+payload))
    scan=b''.join(b'\0'+rgb[i:i+3840] for i in range(0,len(rgb),3840))
    png=b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',1280,800,8,2,0,0,0))
    (ROOT/'tests/video.png').write_bytes(png+chunk(b'IDAT',zlib.compress(scan))+chunk(b'IEND',b''))
    (ROOT/'tests/boot.txt').write_text(result+'RGB OK '+sha256(rgb).hexdigest()+'\n',encoding='utf8')
    print('RGB OK')
