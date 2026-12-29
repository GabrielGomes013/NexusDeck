"""Teste integrado de multitoque através de QMP, evdev e framebuffer."""
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
CACHE=ROOT/'emulator/cache'
import subprocess, json, time, struct, zlib, sys
controls='--controls' in sys.argv
if controls and ('--buildroot' not in sys.argv or {'--demo','--repeat','--windows'} & set(sys.argv)):
    sys.exit('Use --buildroot --controls [--manual]')
live=controls and '--manual' in sys.argv and '--check-window' not in sys.argv
linked=controls or '--windows' in sys.argv
reverse='--reverse' in sys.argv
log=CACHE/('controls.log' if live else 'controls-test.log' if controls else 'touch.log')

def wait_ack(seq):
    deadline=time.monotonic()+(15 if seq else 90)
    while time.monotonic()<deadline:
        if channel.failure: raise channel.failure
        lines=log.read_text(errors='replace').splitlines()
        for line in reversed(lines):
            if line.startswith(f'N2A {seq:04d} '): return line
        if vm.poll() is not None:break
        time.sleep(.06)
    raise RuntimeError((seq,lines[-12:]))

def ready():
    if controls:wait_ack(0)
    else:wait_for('FRAME 0000 N=00')

def tile_at(x,y):
    if 122<=y<184:
        if 64<=x<432:return 'M'
        if 448<=x<1200:return 'O'
    x-=64
    y-=196
    if 0<=x<1152 and 0<=y<528 and x%384<368 and y%176<160:
        return (y//176)*3+x//384

def simulate(action):
    if action=='M':simulate.mic=1-simulate.mic
    if action=='O':simulate.output=1-simulate.output
    level,mute=simulate.audio
    if action==0:level-=5
    if action==2:level+=5
    if action==1:mute=not mute
    simulate.audio=level,mute
    return (1 if action==3 else 2 if action==5 else 0),level,mute
simulate.audio=50,False
simulate.mic=0
simulate.output=0

def simulated_devices():
    return simulate.mic,('1/2 FONES','2/2 HDMI')[simulate.output]

def wait_for(expected):
    deadline=time.monotonic()+90
    while time.monotonic()<deadline:
        lines=log.read_text(errors='replace').splitlines()
        if linked:
            if channel.failure: raise channel.failure
            frames=[v for v in lines if v.startswith('FRAME ')]
            if frames and frames[-1]==expected:return
        elif lines and lines[-1]==expected: return
        if vm.poll() is not None: break
        time.sleep(.08)
    raise RuntimeError((expected,lines[-12:]))

def qmp(cmd,**args):
    vm.stdin.write(json.dumps({'execute':cmd,'arguments':args})+'\n')
    vm.stdin.flush()
    while True:
        reply=json.loads(vm.stdout.readline())
        if 'error' in reply: raise RuntimeError(reply)
        if 'return' in reply: return reply['return']

def contact(slot,action,x=0,y=0):
    if reverse: x,y=1279-x,799-y
    def event(kind,axis,value):
        return {'type':'mtt','data':{'type':kind,'slot':slot,'tracking-id':-1 if action=='end' else slot+1,'axis':axis,'value':value}}
    events=[event(action,'x',0)]
    if action!='end':
        events.extend([event('data','x',(x*32768+1279)//1280),event('data','y',(y*32768+799)//800)])
    return events

def step(state,count,*events):
    qmp('input-send-event',events=sum(events,[]))
    wait_for(f'FRAME {state} N={count:02}')
    print('OK',state,count,flush=True)

def capture(state):
    time.sleep(.35)
    qmp('screendump',filename='touch.ppm')
    magic,size,depth,pixels=(CACHE/'touch.ppm').read_bytes().split(b'\n',3)
    assert (magic,size,depth,len(pixels))==(b'P6',b'1280 800',b'255',3072000)
    for i,v in enumerate(state):
        pos=((434+240*(i//2))*1280+80+576*(i%2))*3
        assert pixels[pos:pos+3]==bytes.fromhex('52e4be' if v=='1' else '344359')
    if linked:
        # Confere no framebuffer os algarismos que o Windows enviou.
        glyphs=[0x7b6f,0x2492,0x73e7,0x73cf,0x5bc9,0x79cf,0x79ef,0x7249,0x7bef,0x7bcf]
        for message in channel.bridge.sent[-4:]:
            tile,value=message.split()
            idx=int(tile)
            label=str(int(value)).rjust(4)
            for col,digit in enumerate(label):
                pattern=0 if digit==' ' else glyphs[int(digit)]
                for bit in range(15):
                    x=64+576*(idx%2)+337+42*col+10*(bit%3)+5
                    y=224+240*(idx//2)+103+10*(bit//3)+5
                    pos=3*(y*1280+x)
                    color='63e5c4' if pattern&(1<<(14-bit)) else '192639'
                    if pixels[pos:pos+3]!=bytes.fromhex(color):raise RuntimeError('Valor visual incorreto')
    save_png(pixels,'windows.png' if linked else 'touch.png')

def save_png(pixels,name):
    def chunk(tag,b):
        return struct.pack('>I',len(b))+tag+b+struct.pack('>I',zlib.crc32(tag+b))
    rows=b''.join(b'\0'+pixels[i:i+3840] for i in range(0,len(pixels),3840))
    png=b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',1280,800,8,2,0,0,0))
    (results/name).write_bytes(png+chunk(b'IDAT',zlib.compress(rows))+chunk(b'IEND',b''))

def test():
    wait_for('FRAME 0000 N=00')
    if 'ROOTFS nexusdeck SYSV_FSTAB' not in log.read_text(): raise RuntimeError('Base ausente')
    if ('AXES 180' if reverse else 'AXES 0') not in log.read_text(): raise RuntimeError('Eixos')
    step('0000',1,contact(0,'begin',1279,799))
    step('0000',0,contact(0,'end'))
    step('1000',1,contact(0,'begin',64,224))
    step('1000',2,contact(1,'begin',120,300))
    step('1000',1,contact(1,'end'))
    step('1000',0,contact(0,'end'))
    step('1000',1,contact(0,'begin',630,450))
    step('1000',0,contact(0,'end'))
    step('1100',1,contact(0,'begin',910,311))
    step('1101',1,contact(0,'update',910,604))
    step('1101',0,contact(0,'end'))
    step('0111',2,contact(0,'begin',100,280),contact(1,'begin',123,510))
    step('0111',1,contact(1,'end'))
    step('0111',0,contact(0,'end'))
    capture('0111')
    print('RGB OK')
    (results/('reverse.txt' if reverse else 'touch.txt')).write_text(log.read_text()+'RGB OK\n',encoding='utf8')

def repeat_taps():
    wait_for('FRAME 0000 N=00')
    start=time.monotonic()
    for i in range(100):
        expected='1000' if i%2==0 else '0000'
        qmp('input-send-event',events=contact(0,'begin',280,330))
        wait_for(f'FRAME {expected} N=01')
        qmp('input-send-event',events=contact(0,'end'))
        wait_for(f'FRAME {expected} N=00')
    elapsed=time.monotonic()-start
    lines=log.read_text().splitlines()
    if sum(x.startswith('FRAME ') for x in lines)!=201:
        raise RuntimeError('Quadro adicional ou perdido')
    result=f'100 toques, 100 liberações, 200 transições em {elapsed:.2f} s com pausas do teste. Estado final 0000.'
    print(result)
    (results/'repeticao.txt').write_text(result+'\n'+'\n'.join(lines)+'\n',encoding='utf8')

def interactive():
    """O mouse do Windows simula um dedo. A tela vem do próprio QEMU."""
    import tkinter as tk
    ready()
    if linked and '--demo' in sys.argv:
        for i in range(4):
            step('1'*(i+1)+'0'*(3-i),1,contact(0,'begin',280+576*(i%2),320+240*(i//2)))
            step('1'*(i+1)+'0'*(3-i),0,contact(0,'end'))
        time.sleep(.35)
    win=tk.Tk()
    smoke='--check-window' in sys.argv
    if smoke: win.withdraw()
    win.title('NexusDeck | Controles do Windows' if controls else 'NexusDeck | QEMU ARMv7 | Clique ou arraste')
    picture_file=log.stem+'.ppm' if controls else 'manual.ppm'
    scale=2 if win.winfo_screenwidth()<1280 or win.winfo_screenheight()<880 else 1
    label=tk.Label(win,borderwidth=0,highlightthickness=0)
    label.pack()
    def refresh():
        qmp('screendump',filename=picture_file)
        picture=tk.PhotoImage(file=str(CACHE/picture_file),format='PPM')
        label.image=picture if scale==1 else picture.subsample(scale)
        label.configure(image=label.image)
    state={'pressed':False,'timer':None,'tile':None,'seen':0}
    def redraw():
        if state['timer']:win.after_cancel(state['timer'])
        state['timer']=win.after(200 if linked else 130,refresh)
    def monitor():
        if channel.failure or vm.poll() is not None:
            win.title('NexusDeck | Conexão interrompida. Reabra o painel.')
            return
        if state['seen']!=channel.bridge.displayed:
            state['seen']=channel.bridge.displayed
            redraw()
        win.after(120,monitor)
    def send(ev,action):
        if action!='begin' and not state['pressed']:return
        state['pressed']=action!='end'
        x=max(0,min(1279,ev.x*scale))
        y=max(0,min(799,ev.y*scale))
        if controls:
            tile=tile_at(x,y)
            if action=='begin':state['tile']=tile
            elif tile!=state['tile']:state['tile']=None
            if action=='end':
                # QEMU omite as coordenadas do evento de liberação.
                qmp('input-send-event',events=contact(0,'update',x,y))
                if state['tile'] is not None:channel.bridge.authorize(tile)
        qmp('input-send-event',events=contact(0,action,x,y))
        redraw()
    label.bind('<ButtonPress-1>',lambda e:send(e,'begin'))
    label.bind('<B1-Motion>',lambda e:send(e,'update'))
    label.bind('<ButtonRelease-1>',lambda e:send(e,'end'))
    win.bind('<Escape>',lambda e:win.destroy())
    if controls:
        monitor()
    else:
        win.after(300,refresh)
    if smoke:
        time.sleep(.35)
        refresh()
        assert label.image.width()==1280//scale
        from types import SimpleNamespace
        e=SimpleNamespace(x=180//scale,y=300//scale)
        send(e,'begin')
        if not controls:wait_for('FRAME 1000 N=01')
        send(e,'end')
        if controls:assert wait_ack(1)=='N2A 0001 0 0 045 0'
        else:wait_for('FRAME 1000 N=00')
        time.sleep(.35)
        refresh()
        if controls:
            assert label.image.get(100//scale,348//scale)==(99,229,196)
            # Processa os timers reais da janela sem chamar refresh manualmente.
            win.update()
            simulate.audio=100,True
            deadline=time.monotonic()+5
            while label.image.get(1060//scale,80//scale)!=(227,84,105):
                if time.monotonic()>deadline:raise TimeoutError('Mudo não apareceu na janela')
                win.update()
                time.sleep(.02)
            assert label.image.get(870//scale,66//scale)==(99,229,196)
            assert channel.bridge.received==2
            assert 'N2S 100 1' in log.read_text().splitlines()
            print('SYNC WINDOW OK')
            for seq,x,key in [(2,160,'M'),(3,800,'O')]:
                e=SimpleNamespace(x=x//scale,y=150//scale)
                send(e,'begin')
                send(e,'end')
                assert wait_ack(seq)==f'N2A {seq:04d} {key} 0 100 1'
            deadline=time.monotonic()+5
            while (label.image.get(236//scale,144//scale)!=(227,84,105) or
                   label.image.get(642//scale,144//scale)!=(99,229,196)):
                if time.monotonic()>deadline:raise TimeoutError('Dispositivos na janela')
                win.update()
                time.sleep(.02)
            assert simulated_devices()==(1,'2/2 HDMI')
            print('DEVICES WINDOW OK')
        elif label.image.get(100//scale,434//scale)!=(82,228,190):
            raise RuntimeError('Falha na leitura do painel')
        if linked and not controls and not any(l.startswith('ACK 0 ') for l in log.read_text().splitlines()):raise RuntimeError('Sem resposta do painel')
        win.destroy()
        print('MANUAL OK')
    else:
        win.mainloop()

full='--buildroot' in sys.argv
if full:
    for component in ('nexus-zImage','buildroot.gz'):
        if not (CACHE/component).is_file():raise FileNotFoundError('Execute python buildroot/compile.py')
else:
    from run import add,ramdisk
    add('evdev')
    add('virtio_input')
    ramdisk(True)
results=ROOT/('tests/buildroot' if full else 'tests')
results.mkdir(exist_ok=True)
log.write_bytes(b'')
cmd=[CACHE/'qemu/qemu-system-arm.exe','-M','virt,highmem=off','-global','virtio-mmio.force-legacy=false',
     '-device','virtio-gpu-device,xres=1280,yres=800','-device','virtio-multitouch-device',
     '-cpu','cortex-a7','-m','1024','-nic','none','-display','none','-serial','file:touch.log',
     '-qmp','stdio','-no-reboot','-kernel','nexus-zImage' if full else 'vmlinuz','-initrd','buildroot.gz' if full else 'touch.gz','-append',
     'console=ttyAMA0 quiet vt.global_cursor_default=0 consoleblank=0 panic=1 rdinit='+('/nexus-init' if full else '/init')+(' nexus.axes=180' if reverse else '')]
if linked:
    from serial_link import Channel,overlay
    if controls:
        from controls import Controls
        from audio_devices import device_status
        agent=Controls(devices=device_status) if live else Controls(simulate,devices=simulated_devices)
        channel=Channel(log,agent)
    else:
        channel=Channel(log)
    cmd[cmd.index('file:touch.log')]='pipe:'+channel.name
    if not full:
        image=cmd.index('-initrd')+1
        overlay(cmd[image])
        cmd[image]='link.gz'
        cmd[-1]=cmd[-1].replace('rdinit=/init','rdinit=/link-init')
    cmd[-1]+=' nexus.controls=1' if controls else ' nexus.windows=1'

def test_controls():
    assert not live
    assert wait_ack(0)=='N2A 0000 9 0 050 0'
    def touch(*args):
        qmp('input-send-event',events=contact(*args))
    # Arrastar, sair e voltar, tocar entre botões ou com dois dedos cancela.
    touch(0,'begin',150,640)
    touch(0,'update',600,640)
    touch(0,'update',150,640)
    touch(0,'end')
    touch(0,'begin',440,640)
    touch(0,'end')
    touch(0,'begin',150,640)
    touch(1,'begin',600,640)
    touch(1,'end')
    touch(0,'end')
    for tile in range(9):
        x,y=170+384*(tile%3),270+176*(tile//3)
        touch(0,'begin',x,y)
        touch(0,'update',x+10,y+10)
        time.sleep(.08)
        assert channel.bridge.received==tile+1
        channel.bridge.authorize(tile_at(x,y))
        touch(0,'end')
        ack=wait_ack(tile+1)
        status={3:1,5:2}.get(tile,0)
        assert ack==f'N2A {tile+1:04} {tile} {status} {45 if tile<2 else 50:03} {int(tile>=1)}',ack
        print(ack)
    time.sleep(.35)
    qmp('screendump',filename='controls-test.ppm')
    pixels=(CACHE/'controls-test.ppm').read_bytes().split(b'\n',3)[3]
    def check(x,y,color):
        pos=3*(y*1280+x)
        assert pixels[pos:pos+3]==bytes.fromhex(color),(x,y,pixels[pos:pos+3])
    for i in range(9):
        check(80+384*(i%3),348+176*(i//3),'e35469' if i in (3,5) else '63e5c4')
    check(1060,80,'e35469')
    check(901,65,'63e5c4')
    check(944,65,'63e5c4')
    check(859,65,'0d141e')
    assert channel.bridge.received==10
    save_png(pixels,'controls.png')

    # O Windows muda o áudio fora da tela. Nenhum botão deve ser acionado.
    previous=pixels
    for level,muted in [(7,False),(100,True),(999,False),(50,False)]:
        simulate.audio=level,muted
        marker=f'N2S {level:03} {int(muted)}'
        deadline=time.monotonic()+5
        while marker not in log.read_text().splitlines():
            if channel.failure:raise channel.failure
            if time.monotonic()>deadline:raise TimeoutError(marker)
            time.sleep(.06)
        time.sleep(.25)
        qmp('screendump',filename='controls-test.ppm')
        pixels=(CACHE/'controls-test.ppm').read_bytes().split(b'\n',3)[3]
        assert previous[1280*3*130:]==pixels[1280*3*130:]
        check(1060,80,'e35469' if muted else '344359')
        glyphs=[0x7b6f,0x2492,0x73e7,0x73cf,0x5bc9,0x79cf,0x79ef,0x7249,0x7bef,0x7bcf]
        for col,digit in enumerate(f'{level:3}' if level<=100 else '---'):
            for bit in range(15):
                color='0d141e'
                if digit=='-' and 6<=bit<=8:color='344359'
                if digit.isdigit() and glyphs[int(digit)] & (1<<(14-bit)):color='63e5c4'
                check(860+42*col+10*(bit%3),65+10*(bit//3),color)
        print(marker,'PIXELS OK')
    assert channel.bridge.received==10
    assert channel.bridge.displayed==15
    # Executa toques em rajadas sem aguardar cada resposta e sem ações reais.
    for batch in range(10):
        for index in range(10):
            tile=0 if index%2==0 else 2
            touch(0,'begin',170+384*tile,270)
            channel.bridge.authorize(tile)
            touch(0,'end')
            time.sleep(.035)
        wait_ack(19+10*batch)
    lines=log.read_text().splitlines()
    replies=[line for line in lines if line.startswith('N2A ')]
    assert len(replies)==110,len(replies)
    for seq in range(10,110):
        down=seq%2==0
        assert replies[seq]==f'N2A {seq:04} {0 if down else 2} 0 {45 if down else 50:03} 0',replies[seq]
    assert simulate.audio==(50,False)
    print('100 TAPS OK')
    # Os botões superiores têm eventos separados do mudo de reprodução.
    assert tile_at(440,150) is None
    for seq,x,key in [(110,200,'M'),(111,700,'O')]:
        touch(0,'begin',x,150)
        assert tile_at(x,150)==key
        channel.bridge.authorize(key)
        touch(0,'end')
        assert wait_ack(seq)==f'N2A {seq:04d} {key} 0 050 0'
    time.sleep(.4)
    assert simulate.audio==(50,False) and simulated_devices()==(1,'2/2 HDMI')
    assert 'N2D 1 2/2 HDMI' in log.read_text().splitlines()
    qmp('screendump',filename='controls-test.ppm')
    pixels=(CACHE/'controls-test.ppm').read_bytes().split(b'\n',3)[3]
    check(236,144,'e35469')
    check(80,180,'63e5c4')
    check(480,180,'63e5c4')
    check(644,144,'63e5c4')
    save_png(pixels,'audio-controls.png')
    simulate.mic=2
    simulate.output=0
    deadline=time.monotonic()+5
    while 'N2D 2 1/2 FONES' not in log.read_text().splitlines():
        if time.monotonic()>deadline:raise TimeoutError('Sem atualização de dispositivos')
        time.sleep(.1)
    time.sleep(.35)
    qmp('screendump',filename='controls-test.ppm')
    pixels=(CACHE/'controls-test.ppm').read_bytes().split(b'\n',3)[3]
    check(236,148,'eed663')
    check(642,144,'192639')
    touch(0,'begin',180,150)
    channel.bridge.authorize('M')
    touch(0,'end')
    assert wait_ack(112)=='N2A 0112 M 2 050 0'
    assert simulate.mic==2
    print('MIC + OUTPUT OK')
    (results/'controls.txt').write_text(log.read_text()+'SIMULATED ACTIONS / PIXELS OK\n',encoding='utf8')
    print('CONTROLS OK')

def test_link():
    wait_for('FRAME 0000 N=00')
    for i in range(4):
        state='1'*(i+1)+'0'*(3-i)
        step(state,1,contact(0,'begin',280+576*(i%2),320+240*(i//2)))
        step(state,0,contact(0,'end'))
        deadline=time.monotonic()+6
        while time.monotonic()<deadline:
            if len(channel.bridge.sent)>i and 'ACK '+channel.bridge.sent[i] in log.read_text().splitlines():break
            time.sleep(.08)
        else: raise RuntimeError(log.read_text()[-500:])
    assert len(channel.bridge.sent)==4
    capture('1111')
    (results/'windows.txt').write_text(log.read_text()+'PIXELS OK'+chr(10),encoding='utf8')
    print('WINDOWS OK',channel.bridge.sent)

with subprocess.Popen(cmd,cwd=CACHE,stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) as vm:
    try:
        if linked:channel.start(vm)
        print(vm.stdout.readline())
        qmp('qmp_capabilities')
        if full:
            ready()
            boot=log.read_text(errors='replace')
            for marker in ('KERNEL 6.12.120','armv7l','Buildroot 2026.11','NEXUS_TOUCH'):
                if marker not in boot:raise RuntimeError('Boot sem '+marker)
        if '--manual' in sys.argv: interactive()
        elif controls:test_controls()
        elif linked:test_link()
        elif '--repeat' in sys.argv: repeat_taps()
        else: test()
    finally:
        if vm.poll() is None: vm.kill()
