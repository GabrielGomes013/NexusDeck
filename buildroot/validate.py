import tarfile,subprocess,json,sys
from pathlib import Path
root=Path(__file__).resolve().parents[1]
cache=root/'emulator/cache'
subprocess.run([sys.executable,root/'scripts/prepare.py','builder'],check=True)
buf=bytearray()
def put(name,mode,data=b'',major=0,minor=0):
    fields=[len(buf)+1,mode,0,0,1,0,len(data),0,0,major,minor,len(name)+1,0]
    buf.extend(('070701'+''.join('%08x'%n for n in fields)+name+'\0').encode())
    buf.extend(bytes(-len(buf)%4))
    buf.extend(data)
    buf.extend(bytes(-len(buf)%4))
with tarfile.open(cache/'alpine.gz') as t:
    for m in t:
        path=m.name.removeprefix('./')
        if not path:continue
        if m.isdir():put(path,0o40755)
        if m.isreg():put(path,0o100000|m.mode,t.extractfile(m).read())
        if m.issym():put(path,0o120777,m.linkname.encode())
put('dev/console',0o20600,b'',5,1)
put('apks',0o40755)
for name in json.loads((root/'buildroot/alpine-packages.json').read_text()):
    put('apks/'+name,0o100644,(cache/'apks'/name).read_bytes())
put('br.tar.gz',0o100644,(cache/'buildroot.tar.gz').read_bytes())
put('nexus_defconfig',0o100644,(root/'buildroot/nexus_defconfig').read_bytes().replace(b'\r',b''))
put('init',0o100755,(root/'buildroot/guest.sh').read_bytes().replace(b'\r',b''))
put('TRAILER!!!',0)
(cache/'builder.cpio').write_bytes(buf)
del buf
cmd=[cache/'qemu/qemu-system-x86_64.exe','-L','qemu/share','-machine','pc','-cpu','max','-m','2048','-smp','2','-kernel','vmlinuz-virt','-initrd','builder.cpio','-append','console=ttyS0 quiet panic=1 rdinit=/init','-no-reboot','-display','none','-nic','none','-monitor','none','-serial','file:builder.log']
subprocess.run(cmd,cwd=cache,check=True,timeout=1200)


report=(cache/'builder.log').read_text(errors='replace')
for key in ('BR2_arm=y','BR2_cortex_a7=y','BR2_ARM_EABIHF=y','BR_BASE_OK'):
    if key not in report:raise RuntimeError('Etapa ausente: '+key)
import base64
header,encoded=report.split('BEGIN_BASE\n')
payload,footer=encoded.split('END_BASE\n')
(cache/'base.tgz').write_bytes(base64.b64decode(''.join(payload.split()),validate=True))
summary=header[header.index('BEGIN_CONFIG'):]+footer
(root/'tests/builder.txt').write_text(summary,encoding='utf8')
print(summary[-500:])
