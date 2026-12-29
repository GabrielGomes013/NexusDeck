/* Leitor local de telemetria. O console aceita somente ND1 <slot> <dddd>. */
#define _start unused_touch_start
#include "touch.c"
#undef _start
static const unsigned short glyph[10]={0x7b6f,0x2492,0x73e7,0x73cf,0x5bc9,0x79cf,0x79ef,0x7249,0x7bef,0x7bcf};
static void digit(int x,int y,int code){
    for(int j=0;j<15;j++) if(glyph[code]&(1<<(14-j)))
        rect(x+j%3*10,y+j/3*10,10,10,0x63e5c4);
}
#ifndef NEXUS_CONTROLS
static void paint(int id,char *v){
    int x=64+(id%2)*576+337,y=224+(id/2)*240+103;
    rect(x,y,166,51,0x192639);
    int started=0;
    for(int i=0;i<4;i++){
        if(v[i]!='0'||i==3)started=1;
        if(started)digit(x+42*i,y,v[i]-'0');
    }
}
void _start(void){
    int fd=call(5,(long)"/dev/fb0",2,0,0,0,0);
    long addr=call(192,0,4096000,3,1,fd,0);
    if((u32)addr>=0xfffff001u)call(1,2,0,0,0,0,0);
    fb=(volatile u32*)addr;
    logline("ND1 READY\n",10);
    char in[64];
    for(;;){
        int n=call(3,0,(long)in,sizeof(in),0,0,0);
        if(n<=0)break;
        if(n!=11||in[0]!='N'||in[1]!='D'||in[2]!='1'||in[3]!=' '||in[4]<'0'||in[4]>'3'||in[5]!=' '||in[10]!='\n')continue;
        int k=6;
        for(;k<10&&in[k]>='0'&&in[k]<='9';k++){}
        if(k!=10)continue;
        paint(in[4]-'0',in+6);
        in[0]='A';in[1]='C';in[2]='K';
        logline(in,n);
    }
    call(1,0,0,0,0,0,0);
    __builtin_unreachable();
}

#endif
