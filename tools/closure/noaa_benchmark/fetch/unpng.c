static inline unsigned char pa(int a,int b,int c){int p=a+b-c,x=p>a?p-a:a-p,y=p>b?p-b:b-p,z=p>c?p-c:c-p;return x<=y&&x<=z?a:y<=z?b:c;}
// Undo PNG filters for the first `nb` bytes of each row only: no filter looks right of the current pixel.
int unfilter(unsigned char*d,long rows,long rb,int bpp,long nb){
  for(long r=0;r<rows;r++){unsigned char f=d[r*(rb+1)],*c=d+r*(rb+1)+1,*p=r?c-(rb+1):0;
    if(f==1) for(long k=bpp;k<nb;k++) c[k]+=c[k-bpp];
    else if(f==2){ if(p) for(long k=0;k<nb;k++) c[k]+=p[k]; }
    else if(f==3) for(long k=0;k<nb;k++) c[k]+=((k>=bpp?c[k-bpp]:0)+(p?p[k]:0))>>1;
    else if(f==4) for(long k=0;k<nb;k++) c[k]+=pa(k>=bpp?c[k-bpp]:0,p?p[k]:0,p&&k>=bpp?p[k-bpp]:0);}
  return 0;}
