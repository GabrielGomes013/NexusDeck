"""Reutiliza os módulos exatos do kernel do laboratório no overlay do Buildroot."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'emulator'))
from run import add,done
add('evdev')
add('virtio_input')
for i,mod in enumerate(done.values()):
    (Path(sys.argv[1])/f'mod{i:02}.ko').write_bytes(mod)
