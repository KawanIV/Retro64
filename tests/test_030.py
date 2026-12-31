"""Exact patch-snippet differential tests and executable x86 code generation."""
import json, pathlib, sys, unittest
from test_020 import compile_run
ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from optimize import NEW_MANIFESTS
def edits(group,suffix):
    files=json.loads(NEW_MANIFESTS[group].read_text())["files"]
    return next(v["changes"] for k,v in files.items() if k.endswith(suffix))
def byname(ed,needle):
    return next(e for e in ed if needle in e["old"])
class Tests030(unittest.TestCase):
    def test_regmap_sse2(self):
        e=edits("dynarec","new_dynarec.c")
        a=byname(e,"get_reg(signed")
        b=byname(e,"get_reg2(signed")
        pre=r'''
#include <assert.h>
#include <stdint.h>
#include <emmintrin.h>
#define HOST_REGS 8
#define EXCLUDE_REG 4
#define NEW_DYNAREC_X64 2
#define NEW_DYNAREC 2
'''
        code=pre
        for x in (a,b):
            code+=x["old"].replace("get_reg","old_reg")+"\n"+x["new"]+"\n"
        code+=r'''
int main(){uint32_t s=1; signed char a[8],b[8];
for(int i=0;i<200000;i++){for(int j=0;j<8;j++){s=s*1664525u+1013904223u;a[j]=(signed char)(s>>24);s=s*1664525u+1013904223u;b[j]=(i%2)?a[j]:(signed char)(s>>24);}
for(int k=-130;k<=130;k++){assert(old_reg(a,k)==get_reg(a,k));assert(old_reg2(a,b,k)==get_reg2(a,b,k));}}
}
'''
        compile_run(code)
    def test_native_x64_emitter(self):
        e=edits("dynarec","assem_x64.c")
        pre=r'''
#define _GNU_SOURCE
#include <stdint.h>
#include <assert.h>
#include <string.h>
#include <sys/mman.h>
#include <stdlib.h>
typedef unsigned int u_int;
static unsigned char *out;
#define EAX 0
#define ESP 4
#define EBP 5
#define assem_debug(...) ((void)0)
static void output_byte(unsigned x){*out++=x;}
static void output_modrm(unsigned m,unsigned r,unsigned f){assert(r<8&&f<8);output_byte((m<<6)|(f<<3)|r);}
static void output_rex(unsigned w,unsigned r,unsigned x,unsigned b){output_byte(0x40|(w<<3)|(r<<2)|(x<<1)|b);}
static void output_w32(uint32_t x){memcpy(out,&x,4);out+=4;}
static void output_w64(uint64_t x){memcpy(out,&x,8);out+=8;}
static void emit_movimm(int imm,u_int rt){if(rt>=8)output_rex(0,0,0,1);output_byte(0xb8+(rt&7));output_w32(imm);}
static void emit_mov(int rs,int rt){if(rs>=8||rt>=8)output_rex(0,rs>>3,0,rt>>3);output_byte(0x89);output_modrm(3,rt&7,rs&7);}
static void emit_cmp(int rs,int rt){output_byte(0x39);output_modrm(3,rs,rt);}
static void emit_sbb(int rs,int rt){output_byte(0x19);output_modrm(3,rt,rs);}
static void emit_movzbl_reg(int rs,int rt){if(rs>=4||rt>=8)output_rex(0,rt>>3,0,rs>>3);output_byte(0x0f);output_byte(0xb6);output_modrm(3,rs&7,rt&7);}
'''
        code=pre
        for n in ["emit_mov64(","emit_movimm64(","emit_cmpimm(","emit_setl(","emit_slti32(","emit_set_if_less32(","emit_set_gz32(","emit_set_if_less64_32("]:
            code+=byname(e,n)["new"]+"\n"
        code+=r'''
typedef uint64_t(*call4)(uint64_t,uint64_t,uint64_t,uint64_t);
int main(){
 unsigned char *page=mmap(0,4096,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANONYMOUS,-1,0);assert(page!=MAP_FAILED);
 uint64_t nums[]={0,1,127,128,0xffffffff,0x100000000ULL,0xffffffff80000000ULL,0x8000000000000000ULL,0xffffffffffffffffULL,0x123456789abcdef0ULL};
 for(int k=0;k<10;k++)for(int r=0;r<16;r++)if(r!=4&&r!=12&&r!=13&&r!=14&&r!=15){
  assert(mprotect(page,4096,PROT_READ|PROT_WRITE)==0);out=page;output_byte(0x53);output_byte(0x55);
  emit_movimm64(nums[k],r);emit_mov64(r,0);output_byte(0x5d);output_byte(0x5b);output_byte(0xc3);
  assert(mprotect(page,4096,PROT_READ|PROT_EXEC)==0);
  assert(((call4)page)(0,0,0,0)==nums[k]);
 }
 uint32_t s=12345;
 for(int r=0;r<8;r++)if(r!=4)for(int mode=0;mode<4;mode++){
  if(mode==3&&(r==6||r==1))continue;
  int imm=(r%2)?-123456:255;
  assert(mprotect(page,4096,PROT_READ|PROT_WRITE)==0);out=page;output_byte(0x53);output_byte(0x55);
  if(mode==0)emit_slti32(7,imm,r);
  if(mode==1)emit_set_if_less32(7,6,r);
  if(mode==2)emit_set_gz32(7,r);
  if(mode==3)emit_set_if_less64_32(6,7,1,2,r);
  emit_mov(r,0);output_byte(0x5d);output_byte(0x5b);output_byte(0xc3);
  assert(mprotect(page,4096,PROT_READ|PROT_EXEC)==0);
  for(int i=0;i<2000;i++){
    s=s*1664525u+1013904223u;uint32_t a=s;s=s*1664525u+1013904223u;uint32_t b=s;
    s=s*1664525u+1013904223u;uint32_t c=s;s=s*1664525u+1013904223u;uint32_t d=s;
    if(i==0)a=b=c=d=0;
    if(i==1){a=0xffffffff;b=0x7fffffff;c=0;d=0x80000000;}
    int expected=mode==0?(int32_t)a<imm:mode==1?(int32_t)a<(int32_t)b:mode==2?(int32_t)a>=1:
      (int64_t)(((uint64_t)b<<32)|a)<(int64_t)(((uint64_t)d<<32)|c);
    assert(((call4)page)(a,b,c,d)==(uint64_t)expected);
  }
 }
 munmap(page,4096);
}
'''
        # R12..R15 are callee-saved, RSP excluded; R8..R11 exercised.
        compile_run(code)
    def test_fastmem_guard(self):
        e=edits("dynarec","new_dynarec.c")
        code=byname(e,"static void load_assemble")["new"].split("#endif\nstatic void load_assemble")[0]
        code=code[code.index("static uintptr_t"):].strip()
        compile_run("#include <stddef.h>\n#include <stdint.h>\n#include <stdbool.h>\n#include <assert.h>\n"+code+r"""
int main(){
 uintptr_t ram=0x100000000ULL,jit=ram+0x10000000;
 assert(r64_fast_lw_address(0x80000000,0x400000,ram,jit,true)==ram);
 assert(r64_fast_lw_address(0x803ffffc,0x400000,ram,jit,true)==ram+0x3ffffc);
 assert(!r64_fast_lw_address(0x80400000,0x400000,ram,jit,true));
 assert(!r64_fast_lw_address(0x80000001,0x400000,ram,jit,true));
 assert(!r64_fast_lw_address(0xa0000000,0x400000,ram,jit,true));
 assert(!r64_fast_lw_address(0x80000000,0x400000,ram,jit,false));
 assert(!r64_fast_lw_address(0x80000000,0x400000,ram,jit+0x80000000ULL,true));
 assert(!r64_fast_lw_address(0x80000000,0x400000,0,0,true));
}
""")
    def test_rsp_vector_swizzle(self):
        e=edits("rspvec","su.c")
        code=r'''
#include <stdint.h>
#include <assert.h>
#include <emmintrin.h>
typedef __m128i v16;
static _Alignas(16) uint16_t VR[32][8];
'''
        for side in ("old","new"):
            for i in (0,1):
                code+=f"static v16 {side}{i}(int op,int vt){{v16 target;_Alignas(16) uint16_t shuffle_temporary[8]={{0}};\n"+e[i][side]+"\nreturn target;}\n"
        code+=r'''
int main(){uint32_t s=1;for(int i=0;i<20000;i++){
for(int j=0;j<8;j++){s=s*1664525u+1013904223u;VR[0][j]=s>>16;}
for(int op=0x12;op<=0x17;op++){
 v16 a=op<0x14?old0(op,0):old1(op,0),b=op<0x14?new0(op,0):new1(op,0);
 assert(_mm_movemask_epi8(_mm_cmpeq_epi8(a,b))==65535);}
}}
'''
        compile_run(code)
    def test_microcode_cache_and_sum(self):
        e=edits("microcode","hle.c")
        u=edits("microcode","ucodes.h")
        pre=r'''
#include <assert.h>
#include <stdint.h>
#include <stdbool.h>
#include <string.h>
#include <stdlib.h>
#include <emmintrin.h>
#define min(a,b) ((a)<(b)?(a):(b))
#define CACHED_UCODES_MAX_SIZE 16
struct hle_t;
typedef void(*ucode_func_t)(struct hle_t*);
struct ucode_info_t {uint32_t uc_start,uc_dstart;
'''
        code=pre+u[0]["new"]+'\n};\nstruct cached_ucodes_t{struct ucode_info_t infos[16];\n'+u[1]["new"]+r'''
enum {TASK_TYPE,TASK_UCODE,TASK_UCODE_DATA,TASK_UCODE_DATA_SIZE,TASK_UCODE_SIZE,TASK_UCODE_BOOT_SIZE};
struct hle_t {uint8_t *dram;uint32_t dm[6];int hle_gfx,hle_aud;struct cached_ucodes_t cached_ucodes;};
static uint32_t* dmem_u32(struct hle_t*h,int a){return &h->dm[a];}
static bool is_task(struct hle_t*h){return h->dm[TASK_UCODE_BOOT_SIZE]<=0x1000;}
static int detections,result;
static void a(struct hle_t*h){(void)h;result=1;}
static void b(struct hle_t*h){(void)h;result=2;}
static ucode_func_t task_detection(struct hle_t*h){detections++;return h->dram[h->dm[TASK_UCODE]&0xffff]?b:a;}
'''
        # u[1] includes closing brace for cache
        code+=byname(e,"void hle_execute")["new"]+"\n"
        s=byname(e,"unsigned int sum_bytes")
        code+=s["old"].replace("sum_bytes","old_sum")+"\n"+s["new"]+r'''
int main(){
 struct hle_t h={0}; h.dram=calloc(1,0x400000);assert(h.dram);
 h.dm[TASK_TYPE]=1;h.dm[TASK_UCODE_SIZE]=0xf80;h.hle_gfx=1;
 hle_execute(&h);assert(detections==1&&result==1);hle_execute(&h);assert(detections==1);
 h.dram[0]=1;hle_execute(&h);assert(detections==2&&result==2);
 h.dm[TASK_TYPE]=2;hle_execute(&h);hle_execute(&h);assert(detections==4);
 h.dm[TASK_TYPE]=1;
 for(unsigned i=0;i<100;i++){h.dm[TASK_UCODE]=i*4;hle_execute(&h);assert(h.cached_ucodes.count<=16);}
 h.cached_ucodes.count=0; hle_execute(&h);assert(h.cached_ucodes.count==1);
 uint32_t st=111;for(unsigned i=0;i<8192;i++){st=st*1664525u+1013904223u;h.dram[i]=st>>24;}
 for(unsigned n=0;n<4096;n++)for(unsigned j=0;j<16;j++)assert(old_sum(h.dram+j,n)==sum_bytes(h.dram+j,n));
 free(h.dram);
}
'''
        # edits include the initial structure's terminator in the second anchor.
        compile_run(code)
    def test_gbi_content_and_lru(self):
        e=edits("display","GBI.cpp")
        h=edits("display","GBI.h")
        code=r'''
#include <algorithm>
#include <list>
#include <cstring>
#include <cassert>
#include <cstdint>
using u32=uint32_t;using u16=uint16_t;using u8=uint8_t;
static u8 RDRAM[16384];
static u32 RDRAMSize=sizeof(RDRAM)-1;
struct MicrocodeInfo {
'''+h[0]["new"]+r'''
u16 dataSize=0;};
struct GBIInfo {
 std::list<MicrocodeInfo> m_list;
 MicrocodeInfo *m_pCurrent=nullptr;
 void _makeCurrent(MicrocodeInfo*p){m_pCurrent=p;}
 bool r64CurrentMatches(u32,u32,u16)const;
 bool _makeExistingMicrocodeCurrent(u32,u32,u32);
 void add(u32,u32,u16);
};
'''+byname(e,"bool GBIInfo::_makeExistingMicrocodeCurrent")["new"]+r'''
void GBIInfo::add(u32 uc_start,u32 uc_dstart,u16 uc_dsize){
'''+byname(e,"m_list.emplace_front")["new"]+r'''
current.address=uc_start;current.dataAddress=uc_dstart;current.dataSize=uc_dsize;
memcpy(current.r64Code,RDRAM+uc_start,4096);memcpy(current.r64Data,RDRAM+uc_dstart,2048);current.r64Snapshot=true;
_makeCurrent(&current);}
int main(){GBIInfo g;g.add(0,4096,2048);assert(g.r64CurrentMatches(0,4096,2048));
RDRAM[3]=9;assert(!g.r64CurrentMatches(0,4096,2048));g.add(0,4096,2048);
assert(g.r64CurrentMatches(0,4096,2048));RDRAM[3]=0;assert(g._makeExistingMicrocodeCurrent(0,4096,2048));assert(g.r64CurrentMatches(0,4096,2048));
for(unsigned i=0;i<100;i++){g.add(i*4,4096,2048);assert(g.m_list.size()<=16);assert(g.r64CurrentMatches(i*4,4096,2048));}
}
'''
        compile_run(code,True)
if __name__=="__main__":unittest.main()
