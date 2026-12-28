// Lunar near side. Surface: NASA/GSFC/Arizona State University, LROC and LOLA.
// https://science.nasa.gov/svs/cgi-moon-kit/ . Stylized perspective and lighting.
#include <math.h>
#include <stdlib.h>
#include <stdio.h>
#include <stdint.h>
#define W 3840
#define H 2160
#define R 1384
#define X 2110
#define Y 327
typedef unsigned char byte;
static byte pix[H][W][3],alb[H][W];
static int16_t height[H][W];
static double sat(double x){return x<0?0:x>1?1:x;}
static byte clip(double x){return 255*sat(x/255+.002);}
#ifdef BUILD
static uint16_t d[2880][5760];static byte a[4096][8192];
#define lerp(a,b,x) ((a)+((b)-(a))*(x))
#define val(A,i,j,x,y) lerp(lerp(A[j][i],A[j][i+1],x),lerp(A[j+1][i],A[j+1][i+1],x),y)
int main(){
 if(!fread(d,sizeof d,1,fopen("dem","rb"))||!fread(a,sizeof a,1,fopen("color","rb")))return 1;
 for(int j=0;j<H;j++)for(int i=0;i<W;i++){
 double x=(i-X)/(double)R,y=(j-Y)/(double)R,z=1-x*x-y*y;if(z<0)continue;
 double u=.5+atan2(.848048*x-.529919*y,sqrt(z))/(2*M_PI),v=.5+asin(.529919*x+.848048*y)/M_PI;
 double p=u*8192-.5,q=fmin(4094.99,v*4096-.5);
 int k=p,l=q; double c=val(a,k,l,p-k,q-l);alb[j][i]=clip(c);
 p=u*5760-.5;q=fmin(2878.99,v*2880-.5);k=p;l=q;
 height[j][i]=round((val(d,k,l,p-k,q-l)-20000)/16.);
 }
 // Horizontal predictive coding
 for(int j=0;j<H;j++)for(int i=W-1;i>0;i--){height[j][i]-=height[j][i-1];alb[j][i]-=alb[j][i-1];}
 fwrite(alb,sizeof alb,1,stdout);fwrite(height,sizeof height,1,stdout);
}
#else
extern void *gdk_pixbuf_new_from_data(const byte*,int,int,int,int,int,int,void*,void*);
extern int gdk_pixbuf_save(void*,const char*,const char*,void*,...);
static double rnd(){return rand()/(RAND_MAX+1.);}
static double noise[512][512];
static double cloud(double x,double y){
 int i=x,j=y;double u=x-i,v=y-j;i&=511;j&=511;
 int k=(i+1)&511,l=(j+1)&511;
 u*=u*(3-2*u);v*=v*(3-2*v);
 return (noise[i][j]*(1-u)+noise[k][j]*u)*(1-v)+(noise[i][l]*(1-u)+noise[k][l]*u)*v;
}
int main(int argc,char**argv){
 if(argc!=3||!fread(alb,sizeof alb,1,stdin)||!fread(height,sizeof height,1,stdin))return 2;
 for(int j=0;j<H;j++)for(int i=1;i<W;i++){height[j][i]+=height[j][i-1];alb[j][i]+=alb[j][i-1];}
 double phase=atof(argv[1]),sx=.848048*sin(phase),sy=-.529919*sin(phase),sz=-cos(phase);
 srand(204);
 for(int i=0;i<512;i++)for(int j=0;j<512;j++)noise[i][j]=rnd()-.5;
 for(int j=0;j<H;j++)for(int i=0;i<W;i++){
 double x=(i-X)/(double)R,y=(j-Y)/(double)R,r=hypot(x,y),z=sqrt(fmax(0,1-r*r));
 double p=(i-620.)/1370,q=(j-2080.)/1180,m=exp(-p*p-q*q);
 double grain=rnd()-.5,light=0;
 byte *b=pix[j][i];
 if(r>1){
 double fog=0;
 for(double s=580;s>1;s*=.49)fog+=cloud((i+j*.5)/s,(j+W-i*.36)/s)*(.11+.00043*s);
 light=(.12+m)*fmax(0,65+fog*140+grain*16)+18*exp(-24*(r-1))*(1+sx*x+sy*y);
 b[0]=clip(3+light*.88+grain*4);b[1]=clip(3+light+grain*4);b[2]=clip(9+light*1.14+grain*4);continue;
 }
 double dx=(height[j][i+1]-height[j][i-1])*.0065,dy=(height[j<H-1?j+1:j][i]-height[j?j-1:0][i])*.0065;
 double base=sx*x+sy*y+sz*z,proj=dx*x+dy*y;
 double cosi=(base*(1+proj)-dx*sx-dy*sy)/sqrt(fmax(.01,1+dx*dx+dy*dy-proj*proj));
 double diffuse=0;
 if(cosi>0&&base>-.085){
 double shadow=sat((base+.085)/.08);
 if(base<.32){
 for(int k=2;k<90;k+=1+k/8){
 int a=i+round(sx*k),b=j+round(sy*k);if(a<0||a>=W||b<0||b>=H)break;
 double dh=(height[b][a]-height[j][i])*.00637;
 double gap=k*(base+k*.00036)-dh;
 shadow=fmin(shadow,sat(.5+gap/(.02+.011*k)));
 if(!shadow)break;
 }}
 diffuse=shadow*pow(sat(1.86*cosi/(cosi+z+.04)),.64)*(.68+.32*sqrt(cosi));
 }
 double c=sat((alb[j][i]-64)/144.);
 double dim=1-.81*exp(-pow((i-1960.)/1130,4)-pow(j/860.,2));
 double earth=(7+24*c)*(1-.57*sz)+grain*3;
 light=(48+213*c)*diffuse*dim;
 b[0]=clip(earth*.63+light*1.03);b[1]=clip(earth*.8+light*.986);b[2]=clip(earth*1.12+light*.88);
 }
 for(int n=0;n<28000;n++){
 double x=rnd()*W,y=rnd()*H,r=.24+pow(rnd(),6)*1.46,a=60+rnd()*230;
 int size=ceil(7*r);
 for(int j=y-size;j<=y+size;j++)for(int i=x-size;i<=x+size;i++){
 if(i<0||i>=W||j<0||j>=H||(i-X)*(i-X)+(j-Y)*(j-Y)<R*R)continue;
 double d=((x-i)*(x-i)+(y-j)*(y-j))/(r*r);
 double v=a*(exp(-d*.62)+.135*exp(-d*.063));
 for(int k=0;k<3;k++)pix[j][i][k]=clip(pix[j][i][k]+v);
 }}
 void *img=gdk_pixbuf_new_from_data(&pix[0][0][0],0,0,8,W,H,W*3,NULL,NULL);
 return !img||!gdk_pixbuf_save(img,argv[2],"jpeg",NULL,"quality","96",NULL);
}
#endif
