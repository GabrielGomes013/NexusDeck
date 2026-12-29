"""Integra a estrutura de diretórios do Buildroot ao initramfs híbrido."""
import tarfile
from hashlib import sha256

def install(cache,entry):
    source=cache/'buildroot.tar.gz'
    if sha256(source.read_bytes()).hexdigest()!='32a4530085a1a7a472c5ccb0514aa8911049e06740ec7151b0df6dc1cc35aefb':
        raise ValueError('Buildroot 2026.11 inesperado')
    exported=cache/'base.tgz'
    built=exported.exists()
    if built: source=exported
    paths={}
    with tarfile.open(source) as archive:
        for item in archive:
            rel=item.name.partition('/')[2]
            if built:
                if not item.name.startswith('./') or '..' in rel.split('/'):continue
                if rel=='THIS_IS_NOT_YOUR_ROOT_FILESYSTEM':continue
            for prefix in (('',) if built else ('system/skeleton/','package/skeleton-init-sysv/skeleton/')):
                if not rel.startswith(prefix):continue
                name=rel[len(prefix):]
                if name.endswith('.empty') or name in ('dev','proc','sys','bin'):continue
                if item.isdir():paths[name]=(0o40000|item.mode,b'')
                if item.issym():paths[name]=(0o120777,item.linkname.encode())
                if item.isfile():
                    data=archive.extractfile(item).read()
                    if name=='etc/profile':data=data.replace(b'@PATH@',b'/bin:/sbin:/usr/bin:/usr/sbin')
                    paths[name]=(0o100000|item.mode,data)
    for name,(mode,data) in sorted(paths.items()):entry(name,mode,data)
    entry('etc/hostname',0o100644,b'nexusdeck\n')
    print('Buildroot 2026.11 |', 'make skeleton-init-sysv' if built else 'fontes SysV',len(paths))
