"""Differential tests of exact revision-locked 0.4.0 changes."""
import json, pathlib, sys, unittest
from test_020 import compile_run
ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from optimize import NEW_MANIFESTS

def entries(group,suffix):
    return next(v["changes"] for k,v in json.loads(NEW_MANIFESTS[group].read_text())["files"].items() if k.endswith(suffix))

class Tests040(unittest.TestCase):
    def test_allocator_victim_order(self):
        e=entries("alloc040","assem_x64.c")
        helper=e[0]["new"].split("static void alloc_reg(")[0]
        compile_run('''
#include <stdint.h>
#include <assert.h>
#define HOST_REGS 8
#define MAXREG 45
'''+helper+r'''
int main(){
 uint32_t state=1;
 for(int i=0;i<200000;i++){
   signed char map[8];
   for(int j=0;j<8;j++){state=state*1664525u+1013904223u;map[j]=state>>24;}
   uint64_t m=r64_mapped_victims(map);
   for(int r=1;r<=MAXREG;r++){
     int found=0;
     for(int h=0;h<8;h++)if(map[h]==r||map[h]==r+64)found=1;
     assert(found==(int)((m>>r)&1));
   }
 }
}
''')
    def test_integer_load_guards_and_endianness(self):
        e=entries("fastmem040","new_dynarec.c")
        compile_run('''
#include <stdint.h>
#include <stdbool.h>
#include <stddef.h>
#include <assert.h>
'''+e[0]["new"]+r'''
int main(){
 uintptr_t ram=0x100000000ULL,code=ram+0x100000;
 for(unsigned w=1;w<=8;w*=2)
 for(unsigned x=0;x<32768;x++){
   uintptr_t a=r64_fast_load_address(0x80000000U+x,w,0x400000,ram,code,w<4?7:6,true);
   assert(a==((x&(w-1))?0:ram+(x^(w<4?4-w:0))));
 }
 for(unsigned w=1;w<=8;w*=2){
 assert(r64_fast_load_address(0x80400000U-w,w,0x400000,ram,code,w<4?7:6,true));
 assert(!r64_fast_load_address(0x80400000U,w,0x400000,ram,code,6,true));
 assert(!r64_fast_load_address(0xa0000000U,w,0x800000,ram,code,6,true));
 assert(!r64_fast_load_address(0x80000000U,w,0x800000,ram,code,6,false));
 assert(!r64_fast_load_address(0x80000000U,w,0x800000,ram,ram+0x90000000ULL,6,true));
 assert(!r64_fast_load_address(0x80000000U,w,0x800000,ram,UINTPTR_MAX-2,6,true));
 }
}
''')
    def test_alu_native_result_and_flags(self):
        e=entries("alloc040","assem_x64.c")[3:]
        pre=r'''
#define _GNU_SOURCE
#include <stdint.h>
#include <assert.h>
#include <string.h>
#include <sys/mman.h>
#define EAX 0
#define assem_debug(...) ((void)0)
static unsigned char *out;
static void output_byte(unsigned x){*out++=x;}
static void output_modrm(unsigned m,unsigned r,unsigned f){assert(r<8&&f<8);output_byte((m<<6)|(f<<3)|r);}
static void output_w32(uint32_t v){memcpy(out,&v,4);out+=4;}
static void emit_mov(int r,int t){output_byte(0x89);output_modrm(3,t,r);}
static void emit_zeroreg(int t){output_byte(0x31);output_modrm(3,t,t);}
'''
        names=["emit_addimm","emit_addimm_and_set_flags","emit_andimm","emit_orimm","emit_xorimm"]
        for side in ("old","new"):
            for x in e:
                fn=x[side]
                for name in sorted(names,key=len,reverse=True):
                    import re
                    fn=re.sub(r'\b'+name+r'\b',side+"_"+name,fn)
                pre+=fn+"\n"
        pre+=r'''
typedef uint64_t (*proc)(uint32_t);
int main(){
 unsigned char *p=mmap(0,4096,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANONYMOUS,-1,0);
 assert(p!=MAP_FAILED);
 const int imm[]={-2147483647-1,-129,-128,-1,0,1,127,128,65535,0x7fffffff};
 for(int k=0;k<5;k++)for(unsigned n=0;n<sizeof(imm)/sizeof(*imm);n++){
  assert(!mprotect(p,4096,PROT_READ|PROT_WRITE)); unsigned lengths[2];
  for(int v=0;v<2;v++){
   unsigned char *base=p+v*128;out=base;
   emit_mov(7,0); // edi -> eax
   // Establish identical flags before a potential no-op instruction.
   output_byte(0x39); output_modrm(3,0,0);
   unsigned char *begin=out;
   if(!v){switch(k){case 0:old_emit_addimm(0,imm[n],0);break;case 1:old_emit_addimm_and_set_flags(imm[n],0);break;case 2:old_emit_andimm(0,imm[n],0);break;case 3:old_emit_orimm(0,imm[n],0);break;case 4:old_emit_xorimm(0,imm[n],0);break;}}
   else {switch(k){case 0:new_emit_addimm(0,imm[n],0);break;case 1:new_emit_addimm_and_set_flags(imm[n],0);break;case 2:new_emit_andimm(0,imm[n],0);break;case 3:new_emit_orimm(0,imm[n],0);break;case 4:new_emit_xorimm(0,imm[n],0);break;}}
   lengths[v]=out-begin;
   // pushfq; pop rdx; shl rdx,32; or rax,rdx; ret
   const unsigned char tail[]={0x9c,0x5a,0x48,0xc1,0xe2,32,0x48,0x09,0xd0,0xc3};
   memcpy(out,tail,sizeof(tail));
  }
  assert(lengths[1]<=lengths[0]);
  if(imm[n]>127||imm[n]<-128)assert(lengths[1]+1==lengths[0]);
  assert(!mprotect(p,4096,PROT_READ|PROT_EXEC));
  for(uint32_t a=0;a<1000;a++){
    uint64_t x=((proc)p)(a*0x9e3779b9U),y=((proc)(p+128))(a*0x9e3779b9U);
    uint64_t mask=UINT64_C(0xffffffff)|((uint64_t)(k<2?0x8d5:0x8c5)<<32);
    assert((x&mask)==(y&mask));
  }
 }
 munmap(p,4096);
}
'''
        compile_run(pre)
    def test_tmem_wrap_and_alias(self):
        e=entries("tmem040","convert.cpp")
        code=r'''
#include <stdint.h>
#include <string.h>
#include <assert.h>
#include <emmintrin.h>
typedef uint8_t u8;typedef uint32_t u32;
'''
        for side in ("old","new"):
            for x in e[1:]:
                code+=x[side].replace("UnswapCopyWrap",side+"_copy").replace("DWordInterleaveWrap",side+"_interleave")+"\n"
        code+=r'''
int main(){
 u8 a[8192],b[8192],src[8192]; uint32_t seed=1;
 for(unsigned j=0;j<8192;j++){seed=seed*1664525u+1013904223u;src[j]=seed>>24;}
 for(unsigned z=0;z<20000;z++){
   seed=seed*1664525u+1013904223u;unsigned s=seed&1023;
   seed=seed*1664525u+1013904223u;unsigned d=seed&8191;
   unsigned mask=(z%3==0?4095:z%3==1?1023:4096);
   unsigned len=z%1024;
   memcpy(a,src,8192);memcpy(b,src,8192);
   old_copy(src,s,a,d,mask,len);new_copy(src,s,b,d,mask,len);assert(!memcmp(a,b,8192));
   old_interleave((u32*)a,d,1023,z%700);new_interleave((u32*)b,d,1023,z%700);assert(!memcmp(a,b,8192));
   memcpy(a,src,8192);memcpy(b,src,8192);
   old_copy(a,s,a,d,mask,len);new_copy(b,s,b,d,mask,len);assert(!memcmp(a,b,8192));
 }
}
'''
        compile_run(code,cxx=True)
    def test_rsp_resample_fixed_point(self):
        e=entries("rspaudio040","alist.c")[0]
        code=r'''
#include <stdint.h>
#include <assert.h>
#include <emmintrin.h>
#define R64_AUDIO_SSE2 1
struct hle_t{uint8_t alist_buffer[4096];};
static int16_t *sample(struct hle_t *h,unsigned p){return (int16_t*)h->alist_buffer+(p^1);}
static int16_t clamp_s16(int v){return v>32767?32767:v<-32768?-32768:v;}
'''
        for side in ("old","new"):
            code+='static int16_t '+side+r'''_dot(struct hle_t* hle,unsigned ipos,const int16_t* lut){
unsigned opos=0;
'''+e[side]+'''
return *sample(hle,0);
}
'''
        code+=r'''
int main(){
 struct hle_t a,b;uint32_t s=1;int16_t lut[4];
 for(int i=0;i<100000;i++){
  unsigned pos=2+(i%2043);
  for(int j=0;j<4;j++){s=s*1664525u+1013904223u;lut[j]=(int16_t)(s>>19);s=s*1664525u+1013904223u;*sample(&a,pos+j)=*sample(&b,pos+j)=(int16_t)(s>>16);}
  // ensure four coefficients have sum of absolute values comfortably below 65536
  lut[0]=-lut[0];lut[2]=-lut[2];
  assert(old_dot(&a,pos,lut)==new_dot(&b,pos,lut));
 }
}
'''
        # input positions including odd need all four samples in array
        compile_run(code)
    def test_rsp_dma_copy(self):
        helper=entries("ucode040","rsp_core.c")[0]["new"].split("static void do_sp_dma(")[0]
        compile_run('''
#include <stdint.h>
#include <stddef.h>
#include <assert.h>
#include <string.h>
'''+helper+r'''
int main(){
 unsigned char a[4096],b[4096],src[8192];uint32_t s=1;
 for(int i=0;i<8192;i++){s=s*1664525u+1013904223u;src[i]=s>>24;}
 for(unsigned m=0;m<4096;m+=8)for(unsigned d=0;d<64;d++)for(unsigned l=8;l<=128;l+=8){
  if(r64_sp_dma_bulk(m,d,l,8192)){
   memset(a,0,4096);memset(b,0,4096);
   for(unsigned j=0;j<l;j++)a[(m+j)^3]=src[(d+j)^3];
   memcpy(b+m,src+d,l);assert(!memcmp(a,b,4096));
  }
 }
 assert(!r64_sp_dma_bulk(4092,0,8,8192));
 assert(!r64_sp_dma_bulk(0,0x7ffffc,8,0x800000));
 assert(!r64_sp_dma_bulk(0,8192,8,8192));
}
''')
    def test_cxd4_flags_all_values(self):
        e=entries("ucode040","vu.c")
        code=r''' 
#include <stdint.h>
#include <assert.h>
#include <string.h>
#include <emmintrin.h>
typedef uint16_t u16;
typedef uint8_t u8;
typedef __m128i v16;
#define ARCH_MIN_SSE2
#define N 8
_Alignas(16) int16_t cf_co[8],cf_ne[8],cf_clip[8],cf_comp[8],cf_vce[8];
'''
        for side in ("old","new"):
            for x in e:
                code+=x[side].replace("void set_","void "+side+"_set_")+"\n"
        code+=r'''
int main(){
  int16_t save[5][8];
  for(unsigned i=0;i<65536;i++){
   old_set_VCO(i);old_set_VCC(i);old_set_VCE(i);
   memcpy(save[0],cf_co,16);memcpy(save[1],cf_ne,16);memcpy(save[2],cf_comp,16);memcpy(save[3],cf_clip,16);memcpy(save[4],cf_vce,16);
   new_set_VCO(i);new_set_VCC(i);new_set_VCE(i);
   assert(!memcmp(save[0],cf_co,16)&&!memcmp(save[1],cf_ne,16)&&!memcmp(save[2],cf_comp,16)&&!memcmp(save[3],cf_clip,16)&&!memcmp(save[4],cf_vce,16));
  }
}
'''
        compile_run(code)
    def test_microcode_prefix_detector(self):
        e=entries("ucode040","hle.c")[0]
        # Compare the exact detectors with synthetic signatures and instrument
        # how much input each scans; all handlers are inert identity functions.
        header=r'''
#include <stdint.h>
#include <assert.h>
#include <stddef.h>
#include <string.h>
#define min(a,b) ((a)<(b)?(a):(b))
#define TASK_UCODE 0
#define TASK_UCODE_SIZE 1
struct hle_t {uint32_t m[2]; unsigned char code[2048];int hle_gfx;};
typedef void (*ucode_func_t)(struct hle_t*);
static uint32_t *dmem_u32(struct hle_t*h,unsigned n){return &h->m[n];}
static uint32_t *dram_u32(struct hle_t*h,unsigned n){(void)n;return (uint32_t*)h->code;}
static unsigned scanned;
static unsigned sum_bytes(const unsigned char*p,unsigned n){scanned+=n;unsigned s=0;while(n--)s+=*p++;return s;}
'''
        import re
        handlers=set(re.findall(r"return &(\w+);",e["old"]))
        for h in handlers:header+='static void '+h+'(struct hle_t*h){(void)h;}\n'
        for side in ("old","new"):header+=e[side].replace("try_normal_task_detection",side+"_detect")+"\n"
        header+=r'''
int main(){
 struct hle_t h={0};uint32_t s=1;
 for(unsigned n=0;n<4096;n++){
  h.m[1]=n;h.hle_gfx=n&1;
  for(int i=0;i<2048;i++){s=s*1664525u+1013904223u;h.code[i]=s>>24;}
  scanned=0;ucode_func_t a=old_detect(&h);unsigned prev=scanned;
  scanned=0;ucode_func_t b=new_detect(&h);assert(a==b);assert(scanned<=prev);
 }
 // Exact first signature, one byte read per original request.
 memset(h.code,0,2048);h.m[1]=10;h.code[0]=255;h.code[1]=255;h.code[2]=122;
 assert(old_detect(&h)==task_done);assert(new_detect(&h)==task_done);
}
'''
        compile_run(header)

if __name__=="__main__":unittest.main()
