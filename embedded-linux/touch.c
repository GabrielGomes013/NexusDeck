/* Linux ARM EABI, sem libc. Entrada evdev MT tipo B e saída XRGB8888. */
typedef unsigned int u32;
typedef struct { u32 sec,usec; unsigned short type,code; int value; } Event;
typedef struct { int x,y,active; } Point;
static Point finger[16];
static unsigned char lit[4];
static int previous[4];
static volatile u32 *fb;
static int reverse_axes;
typedef struct {int value,min,max,fuzz,flat,resolution;} Axis;
static int scale(int value, Axis axis, int pixels){
    if(value<axis.min) value=axis.min;
    if(value>axis.max) value=axis.max;
    unsigned delta=(unsigned)(value-axis.min);
    unsigned range=(unsigned)(axis.max-axis.min)+1;
    int scaled=(int)(delta*(unsigned)pixels/range);
    return reverse_axes ? pixels-1-scaled : scaled;
}

static inline long call(long n,long a,long b,long c,long d,long e,long f){
    register long r7 asm("r7")=n, r0 asm("r0")=a, r1 asm("r1")=b,
        r2 asm("r2")=c,r3 asm("r3")=d,r4 asm("r4")=e,r5 asm("r5")=f;
    asm volatile("svc 0":"+r"(r0):"r"(r7),"r"(r1),"r"(r2),"r"(r3),"r"(r4),"r"(r5):"memory","cc");
    return r0;
}
static void logline(char *s,int n){call(4,1,(long)s,n,0,0,0);}
static void rect(int x,int y,int w,int h,u32 rgb){
    for(int j=y;j<y+h;j++) for(int i=x;i<x+w;i++) fb[j*1280+i]=rgb;
}
static int tile(int x,int y){
    if (x<64 || x>=1216 || y<224 || y>=704) return -1;
    int col=x>=640,row=y>=464;
    if(x-64-col*576>=552 || y-224-row*240>=216) return -1;
    return col+2*row;
}
static void frame(void){
    int held[4]={0,0,0,0}, count=0;
    for(int i=0;i<16;i++) if(finger[i].active){
        count++;
        int id=tile(finger[i].x,finger[i].y);
        if(id>=0) held[id]=1;
    }
    char line[]="FRAME 0000 N=00\n";
    for(int i=0;i<4;i++){
        if(held[i]&&!previous[i]) lit[i]^=1;
        previous[i]=held[i];
        int x=64+(i%2)*576, y=224+(i/2)*240;
        rect(x,y+204,552,12,lit[i]?0x52e4be:0x344359);
        rect(x+486,y+38,26,26,held[i]?0xffffff:lit[i]?0x52e4be:0x344359);
        line[6+i]+=lit[i];
    }
    line[13]+=count>=10;
    line[14]+=count%10;
    logline(line,sizeof(line)-1);
}
#ifdef NEXUS_CONTROLS
static void control_frame(void);
static int control_poll(void);
#endif
static int run(void){
    int fd=call(5,(long)"/dev/fb0",2,0,0,0,0);
    /* Sem fbcon, o driver DRM precisa ativar o modo escolhido no fb0.
       FBIOGET_VSCREENINFO, FB_ACTIVATE_FORCE e FBIOPUT_VSCREENINFO. */
    u32 screen[40];
    if(fd<0 || call(54,fd,0x4600,(long)screen,0,0,0)<0) return 6;
    if(screen[0]!=1280 || screen[1]!=800 || screen[6]!=32) return 7;
    screen[21]=128;
    if(call(54,fd,0x4601,(long)screen,0,0,0)<0) return 8;
    long addr=call(192,0,4096000,3,1,fd,0);
    if((u32)addr>=0xfffff001u) return 2;
    fb=(volatile u32*)addr;
    /* EVIOCGABS(ABS_MT_POSITION_X/Y) no ABI Linux de 32 bits. */
    Axis ax,ay;
    if(call(54,0,0x80184575,(long)&ax,0,0,0)<0 ||
       call(54,0,0x80184576,(long)&ay,0,0,0)<0) return 4;
    if(ax.min<0 || ay.min<0 || ax.max<=ax.min || ay.max<=ay.min ||
       ax.max>1000000 || ay.max>1000000) return 5;
    reverse_axes=call(33,(long)"/reverse-axes",0,0,0,0,0)==0;
    if(reverse_axes) logline("AXES 180\n",9);
    else logline("AXES 0\n",7);
    int slot=0;
    Event ev;
#ifdef NEXUS_CONTROLS
    control_frame();
#else
    frame();
#endif
    for(;;){
#ifdef NEXUS_CONTROLS
        if(control_poll()<0) return 9;
#endif
        if(call(3,0,(long)&ev,sizeof(ev),0,0,0)!=sizeof(ev))break;
        if(ev.type==0 && ev.code==0){
#ifdef NEXUS_CONTROLS
            control_frame();
#else
            frame();
#endif
            continue;
        }
        if(ev.type==0 && ev.code==3) return 3;
        if(ev.type!=3) continue;
        if(ev.code==47) slot=ev.value;
        if((unsigned)slot>=16) continue;
        Point *p=&finger[slot];
        if(ev.code==57) p->active=ev.value>=0;
        if(ev.code==53) p->x=scale(ev.value,ax,1280);
        if(ev.code==54) p->y=scale(ev.value,ay,800);
    }
    return 1;
}
void _start(void){
    call(1,run(),0,0,0,0,0);
    __builtin_unreachable();
}
