// D8 flow routing by priority flood (Barnes 2014). Input: float32 dem H*W. For each site write upstream cells aggregated to MRMS grid and distance bin.
#include <stdio.h>
#include <stdlib.h>
#include <math.h>
#include <string.h>
typedef struct{float z;int i;unsigned s;}E;static E*hp;static long hn=0;static unsigned seq=0;
static int lt(E a,E b){return a.z<b.z||(a.z==b.z&&a.s<b.s);}
static void push(float z,int i){long k=hn++;E e={z,i,seq++};while(k){long p=(k-1)/2;if(!lt(e,hp[p]))break;hp[k]=hp[p];k=p;}hp[k]=e;}
static E pop(){E r=hp[0],e=hp[--hn];long k=0;for(;;){long c=2*k+1;if(c>=hn)break;if(c+1<hn&&lt(hp[c+1],hp[c]))c++;if(!lt(hp[c],e))break;hp[k]=hp[c];k=c;}hp[k]=e;return r;}
static int dx[8]={1,1,0,-1,-1,-1,0,1},dy[8]={0,1,1,1,0,-1,-1,-1};
int main(int c,char**v){int H=atoi(v[2]),W=atoi(v[3]),n=atoi(v[5]),snap=atoi(v[6]);long N=(long)H*W;
 float*z=malloc(N*4);FILE*f=fopen(v[1],"rb");if(fread(z,4,N,f)!=N)return 1;fclose(f);
 int*to=malloc(N*4),*ord=malloc(N*4);char*cl=calloc(N,1);hp=malloc((N+1)*sizeof(E));float*acc=malloc(N*4);
 for(int y=0;y<H;y++)for(int x=0;x<W;x++)if(!y||!x||y==H-1||x==W-1){int i=y*W+x;cl[i]=1;to[i]=-1;push(z[i],i);}
 long m=0;while(hn){E e=pop();int i=e.i;ord[m++]=i;int y=i/W,x=i%W;for(int k=0;k<8;k++){int a=y+dy[k],b=x+dx[k];if(a<0||b<0||a>=H||b>=W)continue;int j=a*W+b;if(cl[j])continue;cl[j]=1;to[j]=i;push(z[j]>e.z?z[j]:e.z,j);}}
 for(long i=0;i<N;i++)acc[i]=1;for(long k=N-1;k>=0;k--){int i=ord[k];if(to[i]>=0)acc[to[i]]+=acc[i];}
 int*site=malloc(n*8);f=fopen(v[4],"rb");if(fread(site,8,n,f)!=n)return 1;fclose(f);
 FILE*o=fopen(v[7],"w");float*d=malloc(N*4);int*st=malloc(N*4);
 for(int s=0;s<n;s++){int y=site[2*s],x=site[2*s+1],b=-1;float ba=0;for(int a=-snap;a<=snap;a++)for(int g=-snap;g<=snap;g++){if(a*a+g*g>snap*snap)continue;int i=(y+a)*W+x+g;if(acc[i]>ba){ba=acc[i];b=i;}}
  fprintf(o,"S %d %d %d %.0f %.1f\n",s,b/W,b%W,ba,z[b]);
  static float cnt[160][200][12];memset(cnt,0,sizeof cnt);long sp=0;st[sp++]=b;d[b]=0;double zs=0;long q=0;float dm=0;
  while(sp){int i=st[--sp];int yy=i/W,xx=i%W;int k=d[i]/3600;if(k>11)k=11;int gy=yy/36,gx=xx/36;if(gy<160&&gx<200)cnt[gy][gx][k]++;zs+=z[i];q++;if(d[i]>dm)dm=d[i];
   for(int e=0;e<8;e++){int a=yy+dy[e],g=xx+dx[e];if(a<0||g<0||a>=H||g>=W)continue;int j=a*W+g;if(to[j]==i){float ddx=dx[e]*26.1,ddy=dy[e]*30.9;d[j]=d[i]+sqrtf(ddx*ddx+ddy*ddy);st[sp++]=j;}}}
  fprintf(o,"M %.1f %.0f\n",zs/q,dm);
  for(int a=0;a<160;a++)for(int g=0;g<200;g++)for(int k=0;k<12;k++)if(cnt[a][g][k]>0)fprintf(o,"C %d %d %d %.0f\n",a,g,k,cnt[a][g][k]);}
 fclose(o);return 0;}
