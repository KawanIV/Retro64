"""Execute newly emitted x86-64 code and differential-test SIMD/readback."""
import json, unittest, platform
from test_020 import compile_run
from test_040 import entries

class Tests050(unittest.TestCase):
    @unittest.skipUnless(platform.machine()=="x86_64","native code requires x86-64")
    def test_native_muldiv(self):
        helper=entries("native050","assem_x64.c")[0]["new"].split("static void multdiv_assemble_x64")[0]
        pre=r'''
#define _GNU_SOURCE
#include <stdint.h>
#include <assert.h>
#include <string.h>
#include <sys/mman.h>
#include <unistd.h>
#define EAX 0
#define EDX 2
#define ESP 4
#define EBP 5
#define R8 8
#define R9 9
#define R10 10
#define R11 11
#define HOST_TEMPREG 15
static unsigned char *out;
static void output_byte(unsigned b){*out++=b;}
static void output_w32(uint32_t v){memcpy(out,&v,4);out+=4;}
static void output_rex(int w,int r,int x,int b){output_byte(0x40|(w<<3)|(r<<2)|(x<<1)|b);}
static void output_modrm(int m,int rm,int ext){output_byte((m<<6)|(ext<<3)|rm);}
static void output_sib(int s,int i,int b){output_byte((s<<6)|(i<<3)|b);}
static void emit_mov(int r,int t){if(r>=8||t>=8)output_rex(0,r>>3,0,t>>3);output_byte(0x89);output_modrm(3,t&7,r&7);}
static void emit_mov64(int r,int t){output_rex(1,r>>3,0,t>>3);output_byte(0x89);output_modrm(3,t&7,r&7);}
static void emit_shlimm64(int r,int n,int t){assert(r==t);output_rex(1,0,0,t>>3);output_byte(0xc1);output_modrm(3,t&7,4);output_byte(n);}
static void emit_zeroreg(int t){output_byte(0x31);output_modrm(3,t,t);}
static void emit_movimm(int v,int t){if(t>=8)output_rex(0,0,0,t>>3);output_byte(0xb8+(t&7));output_w32(v);}
static void emit_movimm64(int64_t v,int t){assert(v==-1);output_rex(1,0,0,t>>3);output_byte(0xc7);output_modrm(3,t&7,0);output_w32(v);}
static void emit_writedword(int r,intptr_t a){output_rex(1,r>>3,0,0);output_byte(0x89);output_modrm(0,5,r&7);output_w32(a-(intptr_t)out-4);}
static void emit_test64(int r,int t){output_rex(1,0,0,0);output_byte(0x85);output_modrm(3,r,t);}
static void emit_jmp(intptr_t a){(void)a;output_byte(0xe9);output_w32(0);}
static void jcc(int op,intptr_t a){(void)a;output_byte(0x0f);output_byte(op);output_w32(0);}
static void emit_jeq(intptr_t a){jcc(0x84,a);}
static void emit_jne(intptr_t a){jcc(0x85,a);}
static void emit_jns(intptr_t a){jcc(0x89,a);}
static void set_jump_target(intptr_t a,intptr_t t){unsigned char *p=(void*)a;int n=*p==0x0f?6:5;int32_t d=t-a-n;memcpy(p+n-4,&d,4);}
'''
        main=r'''
static uint64_t random64(void){static uint64_t s=0x123456789abcdefULL;s^=s<<13;s^=s>>7;s^=s<<17;return s;}
typedef uint64_t (*run)(uint32_t,uint32_t,uint32_t,uint32_t);
int main(void){
 size_t page=sysconf(_SC_PAGESIZE);
 unsigned char *m=mmap(0,page*2,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANONYMOUS,-1,0);
 assert(m!=MAP_FAILED);
 uint64_t *d=(void*)(m+page);
 uint64_t edge[]={0,1,2,UINT64_MAX,UINT64_MAX-1,INT64_MAX,UINT64_C(1)<<63,0xffffffff,0x100000000ULL};
 for(int op=0x1c;op<=0x1f;op++){
  assert(!mprotect(m,page,PROT_READ|PROT_WRITE));
  out=m;
  // Save callee-saved R15; initialize RAX with a marker and verify restoration.
  output_byte(0x41);output_byte(0x57);emit_movimm(0x12345678,EAX);
  r64_native_muldiv64(op,7,6,2,1,(intptr_t)&d[0],(intptr_t)&d[1],
     (intptr_t)&d[2],(intptr_t)&d[3],(intptr_t)&d[4]);
  output_byte(0x41);output_byte(0x5f);output_byte(0xc3);
  assert(!mprotect(m,page,PROT_READ|PROT_EXEC));
  for(unsigned i=0;i<20200;i++){
   uint64_t a=i<81?edge[i/9]:random64(), b=i<81?edge[i%9]:random64();
   uint64_t lo,hi;unsigned __int128 prod;
   if(op==0x1c){prod=(unsigned __int128)((__int128)(int64_t)a*(__int128)(int64_t)b);lo=prod;hi=prod>>64;}
   else if(op==0x1d){prod=(unsigned __int128)a*b;lo=prod;hi=prod>>64;}
   else if(!b){lo=op==0x1e&&(int64_t)a<0?1:UINT64_MAX;hi=a;}
   else if(op==0x1e){if(a==(UINT64_C(1)<<63)&&b==UINT64_MAX){lo=a;hi=0;}else{lo=(int64_t)a/(int64_t)b;hi=(int64_t)a%(int64_t)b;}}
   else{lo=a/b;hi=a%b;}
   d[4]=0x80000000;
   assert(((run)m)(a>>32,a,b>>32,b)==0x12345678);
   assert(d[0]==a&&d[1]==b&&d[2]==lo&&d[3]==hi&&d[4]==0x80000004);
  }
 }
 munmap(m,page*2);
}
'''
        compile_run(pre+helper+main)
    def test_scaled_tlb_emitter(self):
        helper=entries("dynmem050","assem_x64.c")[0]["new"].split("static void emit_readword_indexed_tlb")[0]
        compile_run(r''' 
#define _GNU_SOURCE
#include <stdint.h>
#include <assert.h>
#include <sys/mman.h>
#define ESP 4
#define EBP 5
static unsigned char *out;
static void output_byte(unsigned b){*out++=b;}
static void output_modrm(int m,int rm,int ext){output_byte((m<<6)|(ext<<3)|rm);}
static void output_sib(int s,int i,int b){output_byte((s<<6)|(i<<3)|b);}
'''+helper+r'''
int main(){
 uint32_t a[128];for(int i=0;i<128;i++)a[i]=i*0x12345678u;
 unsigned char *m=mmap(0,4096,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANONYMOUS,-1,0);
 assert(m!=MAP_FAILED);out=m;
 r64_readword_scaled_tlb(7,6,0);output_byte(0xc3);
 // RBP base special displacement encoding; move RDI to RBP after saving it.
 unsigned char *second=out;output_byte(0x55);output_byte(0x48);output_byte(0x89);output_byte(0xfd);
 r64_readword_scaled_tlb(5,6,0);output_byte(0x5d);output_byte(0xc3);
 assert(!mprotect(m,4096,PROT_READ|PROT_EXEC));
 typedef uint32_t (*fn)(uint32_t*,int64_t);
 for(int i=0;i<128;i++){assert(((fn)m)(a,i)==a[i]);assert(((fn)second)(a+127,i-127)==a[i]);}
 munmap(m,4096);
}
''')
    def test_constant_run_memo(self):
        e=entries("const050","new_dynarec.c")[0]
        pre=r'''
#include <stdint.h>
#include <assert.h>
#define HOST_REGS 8
#define MAXBLOCK 256
enum {UJUMP=1,RJUMP,CJUMP,SJUMP};
static int slen;
static struct {signed char regmap[HOST_REGS];unsigned isconst;} regs[MAXBLOCK];
static unsigned char bt[MAXBLOCK],itype[MAXBLOCK];
static int constmap[MAXBLOCK][HOST_REGS];
static uint64_t unneeded_reg[MAXBLOCK],unneeded_reg_upper[MAXBLOCK];
'''
        # Define the intended upper-register shift in the reference as well.
        old=e["old"].replace("get_final_value","old_final").replace("unneeded_reg_upper[i+1]>>reg","unneeded_reg_upper[i+1]>>(reg&63)")
        compile_run(pre+old+e["new"]+r'''
static uint32_t rand32(void){static uint32_t s=37;s=s*1664525+1013904223;return s^(s>>13);}
int main(){
 for(int n=0;n<800;n++){
  slen=1+rand32()%MAXBLOCK;
  for(int h=0;h<HOST_REGS;h++)r64_const_last[h]=-1;
  for(int i=0;i<slen;i++){
   bt[i]=rand32()%19==0;itype[i]=rand32()%32;
   unneeded_reg[i]=((uint64_t)rand32()<<32)|rand32();unneeded_reg_upper[i]=((uint64_t)rand32()<<32)|rand32();
   regs[i].isconst=rand32()|0xf0;
   for(int h=0;h<HOST_REGS;h++){regs[i].regmap[h]=i&&rand32()%5?regs[i-1].regmap[h]:rand32()%128;constmap[i][h]=rand32();}
  }
  for(int j=0;j<slen*4;j++){int i=rand32()%slen,h=rand32()%8,a,b;
   assert(old_final(h,i,&a)==get_final_value(h,i,&b));assert(a==b);}
 }
}
''')
    def test_rsp_merge(self):
        e=entries("rsp050","select.c")[0]
        pre=r'''
#include <stdint.h>
#include <assert.h>
#include <string.h>
#include <emmintrin.h>
#define ARCH_MIN_SSE2
#define N 8
typedef int16_t i16,*pi16;
'''
        main=r'''
int main(void){
 uint32_t s=123;
 for(int n=0;n<24000;n++){
   i16 a[8],b[8],c[8],x[8],y[8];
   for(int i=0;i<8;i++){s=s*1664525+1013904223;a[i]=s>>16;s=s*1664525+1013904223;b[i]=s>>16;c[i]=(s>>4)&1;}
   old_merge(x,c,a,b);new_merge(y,c,a,b);assert(!memcmp(x,y,sizeof x));
   memcpy(x,a,sizeof x);memcpy(y,a,sizeof y);
   old_merge(x,c,x,b);new_merge(y,c,y,b);assert(!memcmp(x,y,sizeof x));
   memcpy(x,c,sizeof x);memcpy(y,c,sizeof y);
   old_merge(x,x,a,b);new_merge(y,y,a,b);assert(!memcmp(x,y,sizeof x));
 }
}
'''
        compile_run(pre+e["old"].replace("void merge(","void old_merge(")+e["new"].replace("void merge(","void new_merge(")+main)
    def test_readback_fence_status(self):
        e=entries("readback050","opengl_ColorBufferReaderWithBufferStorage.cpp")[0]
        compile_run(r'''
#include <cassert>
using GLenum=unsigned;using GLsync=void*;
enum {GL_SYNC_GPU_COMMANDS_COMPLETE,GL_SYNC_FLUSH_COMMANDS_BIT,GL_ALREADY_SIGNALED,GL_CONDITION_SATISFIED,GL_WAIT_FAILED,GL_TIMEOUT_EXPIRED};
static GLenum result;static bool valid;static int finish,deleted,waits;
static GLsync glFenceSync(int,int){return valid?(void*)1:nullptr;}
static GLenum glClientWaitSync(GLsync,int,unsigned long long){waits++;return result;}
static void glFinish(){finish++;}
struct FunctionWrapper{static bool r64IsThreaded(){return false;}};
static void glDeleteSync(GLsync){deleted++;}
static auto ptrFenceSync=glFenceSync;
static auto ptrClientWaitSync=glClientWaitSync;
static auto ptrDeleteSync=glDeleteSync;
void sync(){'''+e["new"]+r'''}
int main(){for(int v=0;v<2;v++)for(unsigned s=GL_ALREADY_SIGNALED;s<=GL_TIMEOUT_EXPIRED;s++){
 valid=v;result=s;finish=deleted=waits=0;sync();
 assert(finish==(!v||s==GL_WAIT_FAILED||s==GL_TIMEOUT_EXPIRED));
 assert(waits==v&&deleted==v);
}}
''',cxx=True)
    def test_readback_integer_copy(self):
        e=entries("readback050","/ColorBufferReader.cpp")[0]
        prefix=r'''
#include <cassert>
#include <cstdint>
#include <cstring>
#include <vector>
using u32=uint32_t;using u8=uint8_t;
'''
        def fn(side):
            return 'void copy_'+side+'(std::vector<u8>&m_pixelData,const u8*_gpuData,u32 _height,u32 widthBytes,u32 strideBytes,u32 _heightOffset){u8*pixelDataAlloc=m_pixelData.data();\n'+e[side].replace('return pixelDataAlloc;','return;')+'\n}\n'
        compile_run(prefix+fn("old")+fn("new")+r'''
int main(){
 std::vector<u8>src(65536);for(unsigned i=0;i<src.size();i++)src[i]=i*77;
 for(unsigned w=1;w<100;w++)for(unsigned h=1;h<20;h++)for(unsigned extra=0;extra<4;extra++){
  std::vector<u8>a(w*h/2+3,0xcc),b=a;
  copy_old(a,src.data(),h,w,w+extra,3);copy_new(b,src.data(),h,w,w+extra,3);assert(a==b);
 }
}
''',cxx=True)

if __name__=="__main__":unittest.main()
