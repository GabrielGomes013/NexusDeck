from pathlib import Path
import tarfile,hashlib,gzip,sys,subprocess,json,io,os
root=Path(__file__).resolve().parents[1]
cache=root/'emulator/cache'
src=cache/'sources'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def require(p,d):
    if not p.exists() or sha(p)!=d:raise ValueError(p)
source_files=json.loads((root/'buildroot/inputs.json').read_text())
for name,d in source_files.items():require(cache/name,d)
disk=cache/'build-volume.qcow2'
fresh=not disk.exists()
buf=bytearray()
def put(name,mode,data=b'',major=0,minor=0):
    fields=[len(buf)+1,mode,0,0,1,0,len(data),0,0,major,minor,len(name)+1,0]
    buf.extend(('070701'+''.join('%08x'%n for n in fields)+name+'\0').encode())
    buf.extend(bytes(-len(buf)%4))
    buf.extend(data)
    buf.extend(bytes(-len(buf)%4))
with tarfile.open(cache/'alpine.gz') as t:
    for m in t:
        p=m.name.removeprefix('./')
        if not p:continue
        if m.isdir():put(p,0o40755)
        if m.isreg():put(p,0o100000|m.mode,t.extractfile(m).read())
        if m.issym():put(p,0o120777,m.linkname.encode())
put('dev/console',0o20600,b'',5,1)
put('apks',0o40755)
for f in source_files:
    if f.startswith('apks/'):put(f,0o100644,(cache/f).read_bytes())
with tarfile.open(src/'linux-virt-6.12.123-r0.apk',ignore_zeros=True) as t:
    for m in t:
        if m.name=='boot/vmlinuz-virt': (cache/'host-linux').write_bytes(t.extractfile(m).read())
        name=m.name.split('/')[-1]
        if name in ['crc32c_generic.ko.gz','crc16.ko.gz','mbcache.ko.gz','jbd2.ko.gz','ext4.ko.gz','virtio_blk.ko.gz']:
            put(name[:-3],0o100644,gzip.decompress(t.extractfile(m).read()))
if fresh:put('fresh',0o100644)
put('init',0o100755,(root/'buildroot/build-vm.sh').read_bytes().replace(b'\r',b''))
put('TRAILER!!!',0)
(cache/'full.cpio').write_bytes(buf)
del buf
import lzma,shutil
if '--reuse-input' not in sys.argv:
    with tarfile.open(cache/'input.tar','w') as t:
        for name in source_files:
            if name.startswith('sources/') and name.endswith(('.deb','.tar.xz','.bz2','.h')) and 'armv7-' not in name:
                t.add(cache/name,Path(name).name)
        t.add(cache/'buildroot.tar.gz','buildroot.tar.gz')
        if fresh or '--cross' in sys.argv:
            with lzma.open(next(src.glob('armv7-*.xz'))) as z,(cache/'cross.tar').open('wb') as out:shutil.copyfileobj(z,out)
            t.add(cache/'cross.tar','cross.tar')
        t.add(cache/'panel.raw','panel.raw')
        t.add(cache/'windows.raw','windows.raw')
        t.add(cache/'controls.raw','controls.raw')
        for name in ['buildroot/complete_defconfig','buildroot/nexus.kernel','buildroot/nexus.busybox','buildroot/app.sh','embedded-linux/touch.c','embedded-linux/touch-init','embedded-linux/meter.c','embedded-linux/controls.c']:
            data=(root/name).read_bytes().replace(b'\r',b'')
            m=tarfile.TarInfo(Path(name).name)
            m.size=len(data)
            t.addfile(m,io.BytesIO(data))
if fresh:
    subprocess.run([cache/'qemu/qemu-img.exe','create','-f','qcow2',disk,'12G'],check=True)
if not (cache/'result.raw').exists():
    with (cache/'result.raw').open('xb') as f:f.truncate(64*1024**2)
cmd=[cache/'qemu/qemu-system-x86_64.exe','-L','qemu/share','-machine','pc','-cpu','max','-m','2400','-smp','2','-kernel','host-linux','-initrd','full.cpio','-append','console=ttyS0 quiet panic=1 rdinit=/init','-no-reboot','-display','none','-nic','none','-monitor','none','-chardev','stdio,id=console,signal=off,logfile=full.log','-serial','chardev:console']
for drive in ['build-volume.qcow2','input.tar,readonly=on','result.raw']:cmd+=['-drive','if=virtio,format='+('qcow2' if drive.endswith('.qcow2') else 'raw')+',file='+drive]
pause=cache/'pause.request'
with subprocess.Popen(cmd,cwd=cache,stdin=subprocess.PIPE,stdout=subprocess.DEVNULL) as vm:
    while vm.poll() is None:
        if pause.exists():
            vm.stdin.write(b'PAUSE\n')
            vm.stdin.flush()
            pause.unlink()
        try: vm.wait(timeout=3)
        except subprocess.TimeoutExpired: pass
if vm.returncode:sys.exit(vm.returncode)
log=(cache/'full.log').read_text(errors='replace')
print(log[-1800:])
if 'NEXUS_PAUSED' in log and 'Power down' in log:sys.exit(0)
if 'NEXUS_BUILD_OK' not in log:sys.exit(1)
with tarfile.open(cache/'result.raw') as t:
    for key,name in [('zImage','nexus-zImage'),('rootfs.cpio.gz','buildroot.gz'),('kernel.config','kernel.config'),('buildroot.config','buildroot.config')]:
        (cache/name).write_bytes(t.extractfile(key).read())
(root/'tests/complete.log').write_text(log)
