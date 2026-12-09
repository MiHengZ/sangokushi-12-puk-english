/* delta: COPY/ADD ops turning src into tgt (gcc -O3 -shared -fPIC). Output: varint kind(0 copy,1 add) ... ; returns length, *nops */
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
typedef uint8_t u8; typedef uint32_t u32; typedef uint64_t u64;
static u8*P; static void var(u64 n){do{u8 b=n&0x7f;n>>=7;*P++=b|(n?0x80:0);}while(n);}
static u32 h16(const u8*p){u64 a,b;memcpy(&a,p,8);memcpy(&b,p+8,8);a=(a^(b*0x9E3779B97F4A7C15ull))*0xC2B2AE3D27D4EB4Full;return a>>42;}
static int flat(const u8*p){return !memcmp(p,p+4,12);}
long pdiff(const u8*s,long n,const u8*t,long m,u8*out,long*nops,int stride){
  int*H=malloc(sizeof(int)<<22); memset(H,-1,sizeof(int)<<22); P=out; long ops=0,i=0,lit=0;
  for(long p=0;p+16<=n;p+=stride){if(flat(s+p)&&p&&flat(s+p-stride))continue;u32 h=h16(s+p);if(H[h]<0)H[h]=p;}
  while(i<m){
    long bp=-1,bl=0;
    if(i<n&&s[i]==t[i]){long l=0;while(i+l<m&&i+l<n&&s[i+l]==t[i+l])l++;if(l>=16){bp=i;bl=l;}}
    if(bl<64&&i+16<=m){int p=H[h16(t+i)];if(p>=0&&!memcmp(s+p,t+i,16)){long l=16;while(i+l<m&&p+l<n&&s[p+l]==t[i+l])l++;
        if(l>bl){bp=p;bl=l;}}}
    if(bl>=16){long b=0;while(b<i-lit&&bp-b>0&&s[bp-b-1]==t[i-b-1])b++;
      if(i-b>lit){var(1);var(i-b-lit);memcpy(P,t+lit,i-b-lit);P+=i-b-lit;ops++;}
      var(0);var(bp-b);var(bl+b);ops++;i+=bl;lit=i;continue;}
    i++;
  }
  if(m>lit){var(1);var(m-lit);memcpy(P,t+lit,m-lit);P+=m-lit;ops++;}
  free(H);*nops=ops;return P-out;}
long lzpdec(const u8*b,long c,u8*o,long N){long i=0,n=0;while(i<c&&n<N){int t=b[i];if(!t)break;
  if(t<0x40){memcpy(o+n,b+i+1,t);n+=t;i+=1+t;}else if(t<0x80){long L=((t&0x3f)<<8|b[i+1])+4;memset(o+n,b[i+2],L);n+=L;i+=3;}
  else{long L=((t>>3)&15)+3,f=((t&7)<<8|b[i+1])+1;i+=2;while(L--){o[n]=o[n-f];n++;}}}return n;}
