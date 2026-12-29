"""Métricas do Windows. Sem interpretação de comandos recebidos pela serial."""
import ctypes as c
import os, shutil, re, time
from pathlib import Path

class Memory(c.Structure):
    _fields_=[('length',c.c_uint32),('load',c.c_uint32),('total',c.c_uint64),('available',c.c_uint64),
              ('other',c.c_uint64*5)]

def metric(index):
    if index==0:
        m=Memory()
        m.length=c.sizeof(m)
        if not c.windll.kernel32.GlobalMemoryStatusEx(c.byref(m)): raise c.WinError()
        return m.load
    if index==1:
        d=shutil.disk_usage(Path(os.environ['SystemRoot']).anchor)
        return round(100*d.free/d.total)
    if index==2:return os.cpu_count() or 1
    if index==3:
        uptime=c.windll.kernel32.GetTickCount64
        uptime.restype=c.c_uint64
        return min(9999,uptime()//3600000)
    raise ValueError(index)

class Bridge:
    def __init__(self):
        self.state='0000'
        self.sent=[]
    def process(self,line):
        m=re.fullmatch(r'FRAME ([01]{4}) N=([0-9]{2})',line)
        if not m:return []
        state=m[1]
        changed=[i for i in range(4) if self.state[i]!=state[i]]
        self.state=state
        values=[f'{i} {metric(i):04}' for i in changed]
        self.sent.extend(values)
        return [('ND1 '+v+'\n').encode('ascii') for v in values]
