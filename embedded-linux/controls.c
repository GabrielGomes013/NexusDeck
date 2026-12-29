/* ARMv7: uma ação por contato completo, sem comandos de texto. */
#define NEXUS_CONTROLS
#include "meter.c"

static int serial=-1, candidate=-1, was_down, last_slot=-1;
static unsigned seq;
static const u32 dim=0x344359, active=0x63e5c4, pending=0xeed663, fail=0xe35469;

enum { MIC=10, OUTPUT=11 };
static int hit(Point p){
    if(p.y>=122 && p.y<184){
        if(p.x>=64 && p.x<432)return MIC;
        if(p.x>=448 && p.x<1200)return OUTPUT;
    }
    int x=p.x-64, y=p.y-196;
    if(x<0 || x>=1152 || y<0 || y>=528 || x%384>=368 || y%176>=160) return -1;
    return (y/176)*3+x/384;
}
static void bar(int id,u32 color){
    if(id==MIC)rect(64,178,368,6,color);
    if(id==OUTPUT)rect(448,178,752,6,color);
    if(id>=0 && id<9)rect(64+384*(id%3),344+176*(id/3),368,12,color);
}
static void request(int action){
    char msg[]="N2T 0000 0\n";
    if(action!=9) seq=(seq%9999)+1;
    unsigned n=seq;
    for(int i=7;i>=4;i--){msg[i]+=n%10;n/=10;}
    msg[9]=action==MIC?'M':action==OUTPUT?'O':'0'+action;
    logline(msg,sizeof(msg)-1);
}
static void control_frame(void){
    if(serial<0){
        serial=call(5,(long)"/dev/ttyAMA0",2,0,0,0,0);
        if(serial<0)return;
        for(int i=0;i<9;i++)bar(i,dim);
        bar(MIC,dim);
        bar(OUTPUT,dim);
        request(9);
        return;
    }
    int count=0, id=-1, slot=-1;
    for(int i=0;i<16;i++) if(finger[i].active){
        count++;
        slot=i;
        id=hit(finger[i]);
    }
    if(!was_down && count==1){
        candidate=id;
        last_slot=slot;
        bar(candidate,pending);
    }else if(count && (count!=1 || slot!=last_slot || id!=candidate)){
        bar(candidate,dim);
        candidate=-1;
    }else if(was_down && !count){
        if(candidate>=0)request(candidate);
        candidate=-1;
        last_slot=-1;
    }
    was_down=count>0;
}
static void show_audio(int volume,int muted){
    rect(853,58,122,56,0x0d141e);
    if(volume<=100){
        if(volume==100)digit(855,60,1);
        if(volume>=10)digit(897,60,volume/10%10);
        digit(939,60,volume%10);
    }else{
        for(int x=855;x<=939;x+=42)rect(x,80,30,10,dim);
    }
    rect(1058,77,20,20,muted?fail:dim);
}
/* Fonte de 5x7 em colunas para os nomes curtos enviados pelo agente. */
static const char symbols[]="ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-./()_+ ";
static const unsigned char letters[][5]={
    {126,9,9,9,126},{127,73,73,73,54},{62,65,65,65,34},{127,65,65,34,28},
    {127,73,73,73,65},{127,9,9,9,1},{62,65,73,73,122},{127,8,8,8,127},
    {0,65,127,65,0},{32,64,65,63,1},{127,8,20,34,65},{127,64,64,64,64},
    {127,2,12,2,127},{127,4,8,16,127},{62,65,65,65,62},{127,9,9,9,6},
    {62,65,81,33,94},{127,9,25,41,70},{38,73,73,73,50},{1,1,127,1,1},
    {63,64,64,64,63},{31,32,64,32,31},{63,64,56,64,63},{99,20,8,20,99},
    {3,4,120,4,3},{97,81,73,69,67},
    {62,81,73,69,62},{0,66,127,64,0},{98,81,73,73,70},{34,65,73,73,54},
    {24,20,18,127,16},{39,69,69,69,57},{62,73,73,73,50},{1,113,9,5,3},
    {54,73,73,73,54},{38,73,73,73,62},{8,8,8,8,8},{0,96,96,0,0},
    {32,16,8,4,2},{0,28,34,65,0},{0,65,34,28,0},{64,64,64,64,64},
    {8,8,62,8,8},{0,0,0,0,0}
};
static void label(int x,const char *text,int len,u32 color){
    for(int i=0;i<len && text[i];i++){
        int k=0;
        while(symbols[k] && text[i]!=symbols[k])k++;
        if(!symbols[k])continue;
        for(int col=0;col<5;col++)for(int row=0;row<7;row++){
            if(letters[k][col] & (1<<row))rect(x+12*i+2*col,144+row*2,2,2,color);
        }
    }
}
static void response(char *s,int n){
    /* N2D <0 ativo, 1 mudo, 2 ausente> <índice/total e nome da saída> */
    if(n>=8 && n<=52 && s[0]=='N' && s[1]=='2' && s[2]=='D' && s[3]==' ' &&
       s[4]>='0' && s[4]<='2' && s[5]==' ' && s[n-1]=='\n'){
        rect(236,136,184,30,0x192639);
        rect(640,136,550,30,0x192639);
        label(236,s[4]=='0'?"ATIVO":s[4]=='1'?"MUDO":"AUSENTE",12,
              s[4]=='0'?active:s[4]=='1'?fail:pending);
        label(640,s+6,n-7,active);
        logline("N2K\n",4);
        return;
    }
    /* Atualização externa de áudio. Preserva a última ação e seus indicadores. */
    if(n==10 && s[0]=='N' && s[1]=='2' && s[2]=='V' && s[3]==' ' &&
       s[7]==' ' && (s[8]=='0'||s[8]=='1') && s[9]=='\n'){
        for(int i=4;i<=6;i++)if(s[i]<'0'||s[i]>'9')return;
        int v=100*(s[4]-'0')+10*(s[5]-'0')+s[6]-'0';
        if(v>100 && v!=999)return;
        show_audio(v,s[8]=='1');
        s[2]='S';
        logline(s,n);
        return;
    }
    /* N2R 0001 0 0 075 0 */
    if(n!=19 || s[0]!='N'||s[1]!='2'||s[2]!='R'||s[18]!='\n')return;
    for(int i=3;i<18;i++){
        if(i==3||i==8||i==10||i==12||i==16){if(s[i]!=' ')return;}
        else if(i==9 && (s[i]=='M'||s[i]=='O'))continue;
        else if(s[i]<'0'||s[i]>'9')return;
    }
    int id=s[9]=='M'?MIC:s[9]=='O'?OUTPUT:s[9]-'0', status=s[11]-'0', volume=100*(s[13]-'0')+10*(s[14]-'0')+s[15]-'0';
    if(status>3 || s[17]>'1' || (volume>100 && volume!=999))return;
    show_audio(volume,s[17]=='1');
    bar(id,status==0?active:fail);
    for(int i=0;i<4;i++)rect(65+i*288,751,16,16,i==status?(status?fail:active):dim);
    s[2]='A';
    logline(s,n);
}
static int control_poll(void){
    struct pollfd {int fd;short events,revents;} fds[2]={{0,1,0},{serial,1,0}};
    if(serial<0)return -1;
    for(;;){
        long r=call(168,(long)fds,2,1000,0,0,0);
        if(r==0){
            logline("N2Q\n",4);
            continue;
        }
        if(r==-4)continue;
        if(r<0 || ((fds[0].revents|fds[1].revents)&(8|16|32)))return -1;
        if(fds[1].revents&1){
            char data[64];
            int len=call(3,serial,(long)data,sizeof(data),0,0,0);
            if(len<=0)return -1;
            response(data,len);
        }
        if(fds[0].revents&1)return 0;
    }
}
void _start(void){
    call(1,run(),0,0,0,0,0);
    __builtin_unreachable();
}
