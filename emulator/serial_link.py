"""Canal privado entre a janela local e a UART emulada."""
import threading, time, uuid, gzip, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
CACHE=ROOT/'emulator/cache'
sys.path.insert(0,str(ROOT/'desktop-agent'))
from windows import Bridge

def overlay(base):
    out=bytearray()
    def put(name,mode,data):
        fields=[len(out)+1,mode,0,0,1,0,len(data),0,0,0,0,len(name)+1,0]
        out.extend(('070701'+''.join('%08x'%v for v in fields)+name+'\0').encode())
        out.extend(bytes(-len(out)%4))
        out.extend(data)
        out.extend(bytes(-len(out)%4))
    boot=(ROOT/'embedded-linux/touch-init').read_text()
    put('link-init',0o100755,boot.encode())
    for name in ['meter','windows.raw']:
        put(name,0o100755 if name=='meter' else 0o100644,(CACHE/name).read_bytes())
    put('TRAILER!!!',0,b'')
    (CACHE/'link.gz').write_bytes((CACHE/base).read_bytes()+gzip.compress(out,mtime=0))

class Channel:
    def __init__(self,log,bridge=None):
        self.log=log
        self.name='nexusdeck-'+uuid.uuid4().hex
        self.bridge=bridge if bridge is not None else Bridge()
        self.failure=None
    def start(self,vm):
        def run():
            try:
                for _ in range(300):
                    if vm.poll() is not None:return
                    try:
                        pipe=open('\\\\.\\pipe\\'+self.name,'r+b',buffering=0)
                        break
                    except OSError:time.sleep(.05)
                else:raise TimeoutError('Canal serial indisponível')
                with pipe,self.log.open('ab',buffering=0) as dst:
                    while raw:=pipe.readline(1024):
                        line=raw.decode('ascii','replace').rstrip('\r\n')
                        # Não gravar uma linha por segundo quando o painel está ocioso.
                        if line!='N2Q':dst.write(raw)
                        for reply in self.bridge.process(line):
                            pipe.write(reply)
            except Exception as exc:
                self.failure=exc
                if vm.poll() is None:print('Serial:',exc,flush=True)
        threading.Thread(target=run,daemon=True).start()
