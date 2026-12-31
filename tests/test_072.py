"""Native differential audit and the legacy constant-chain boundary defect."""
import platform, unittest, tempfile
from pathlib import Path
from test_020 import compile_run
from test_040 import entries
from ssa_audit_report import parse_log

class Tests072(unittest.TestCase):
    def test_report_does_not_claim_first_instruction(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"retroarch.log"
            p.write_text("Retro64 AUDIT mismatch: pc=80001000 len=6 regs=1\n"
                         "Retro64 AUDIT word: pc=80001000 word=64220001\n"
                         "Retro64 AUDIT reg: r=2 before=0000000000000000 expected=0000000000000001 actual=0000000000000002 last=3\n"
                         "Retro64 SSA constant boundary: pc=80001014 guest=2 host=0 current=00000001 final=00000002\n"
                         "Retro64 AUDIT summary: checked=8 mismatch=1 unsupported=0 skipped=0\n")
            r=parse_log(p)
            self.assertEqual(r["status"],"native_region_mismatch")
            self.assertEqual(r["mismatches"][0]["registers"][0]["last_writer_pc"],"0x8000100c")
            self.assertFalse(r["mismatches"][0]["complete_dump"])
            self.assertEqual(len(r["constant_boundaries"]),1)

    def test_eager_is_reenabled(self):
        e=entries("ssa072","new_dynarec.c")[0]
        for eager in (False,True):
            compile_run("#include <assert.h>\nstatic int minimum(int hot,int loop){\n"+e["new"]+"\n}\nint main(){assert(minimum(0,0)=="+("6" if eager else "8")+");assert(minimum(1,0)==6);}",flags=("-DRETRO64_SSA_EAGER",) if eager else ())

    def test_constant_chain_boundary(self):
        e=entries("ssa072","new_dynarec.c")[1]["new"]
        helper=e[e.index("static void r64_restore_legacy_constants"):e.index("static void r64_emit_region")]
        original=entries("const050","new_dynarec.c")[0]["new"]
        compile_run(r"""
#include <stdint.h>
#include <assert.h>
#define HOST_REGS 8
#define EXCLUDE_REG 4
#define M64MSG_INFO 1
#define DebugMessage(...) ((void)0)
static unsigned r64_const_reloads,r64_const_early;
static int r64_ssa_trace,r64_ssa_audit,start;
#define UJUMP 12
#define RJUMP 13
#define CJUMP 14
#define SJUMP 15
static int slen=2,bt[2],itype[2];static uint64_t unneeded_reg[2],unneeded_reg_upper[2];
static int v[8],constmap[2][8];
static struct {signed char regmap[8];unsigned isconst;uint64_t is32;}regs[2];
static int get_reg(signed char *a,int g){for(int i=0;i<8;i++)if(a[i]==g)return i;return -1;}
static void emit_movimm(int x,int h){v[h]=x;}
static void emit_sarimm(int a,int n,int b){v[b]=v[a]>>n;}
"""+original+helper+r"""
int main(){
 for(int i=0;i<8;i++){regs[0].regmap[i]=regs[1].regmap[i]=-1;r64_const_last[i]=7;}
 regs[0].regmap[0]=regs[1].regmap[0]=3;regs[0].regmap[1]=regs[1].regmap[1]=67;regs[0].isconst=regs[1].isconst=3;regs[0].is32=regs[1].is32=1u<<3;
 // SSA committed intermediate 0x1234; next legacy folded instruction
 // emits no code because its expected pre-materialized value is -2.
 constmap[0][0]=0x1234;constmap[1][0]=-2;
 v[0]=0x1234;v[1]=0;
 r64_restore_legacy_constants(0);
 assert(v[0]==-2&&v[1]==-1&&r64_const_early==1&&r64_const_reloads==2);
}
""")

    @unittest.skipUnless(platform.machine()=="x86_64","native x86-64 audit")
    def test_native_audit_and_fault_detection(self):
        e=entries("ssa070","new_dynarec.c")[0]["new"]
        ir=e[:e.index("// Bounded, instruction-granular CFG")]
        a=entries("ssa072","new_dynarec.c")[1]["new"]
        audit=a[:a.index("// The legacy allocator")]
        compile_run(r"""
#define _GNU_SOURCE
#include <stdint.h>
#include <stddef.h>
#include <string.h>
#include <assert.h>
#include <sys/mman.h>
#include <unistd.h>
#define HOST_TEMPREG 15
#define M64MSG_ERROR 1
static unsigned long long r64_audit_checked,r64_audit_mismatch,r64_audit_unsupported;
#define DebugMessage(...) ((void)0)
static unsigned char *out,*base_addr,*base_addr_rx;
static uint32_t *source,start;
static struct {struct {struct {uint64_t *regs;}new_dynarec_hot_state;}r4300;}g_dev;
static void output_byte(unsigned b){*out++=b;}
static void output_w32(uint32_t v){memcpy(out,&v,4);out+=4;}
static void output_w64(uint64_t v){memcpy(out,&v,8);out+=8;}
static void output_rex(int w,int r,int x,int b){output_byte(0x40|(w<<3)|(r<<2)|(x<<1)|b);}
static void output_modrm(int m,int rm,int ext){output_byte((m<<6)|(ext<<3)|rm);}
static void output_sib(int s,int i,int b){output_byte((s<<6)|(i<<3)|b);}
static void emit_mov64(int a,int b){if(a==b)return;output_rex(1,a>>3,0,b>>3);output_byte(0x89);output_modrm(3,b&7,a&7);}
static void emit_movimm64(int64_t v,int r){output_rex(1,0,0,r>>3);output_byte(0xb8+(r&7));output_w64(v);}
static void emit_pushreg(int r){if(r>=8)output_rex(0,0,0,1);output_byte(0x50+(r&7));}
static void emit_popreg(int r){if(r>=8)output_rex(0,0,0,1);output_byte(0x58+(r&7));}
static void emit_jmp(intptr_t a){output_byte(0xe9);output_w32(a-(intptr_t)out-4);}
"""+ir+audit+r"""
static __attribute__((noinline)) void clobber(void){
 __asm__ volatile("pxor %%xmm0,%%xmm0; xor %%eax,%%eax; clc" ::: "xmm0","rax","cc");
}
int main(){
 size_t page=sysconf(_SC_PAGESIZE),size=page*8;
 unsigned char *m=mmap(0,size,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANONYMOUS,-1,0);assert(m!=MAP_FAILED);
 uint64_t *guest=(void*)(m+page*7);g_dev.r4300.new_dynarec_hot_state.regs=guest;
 base_addr=base_addr_rx=m;
 uint32_t words[]={0x64220001,0x64430004,0x00622014,0x64850007,0x00a23026,0x64c70002};
 source=words;start=0x80002000;
 struct r64_ssa s;r64_ssa_init(&s);
 for(int i=0;i<6;i++)assert(r64_decode_ssa(&s,words[i]));
 r64_ssa_allocate(&s);
 for(int fault=0;fault<2;fault++){
  assert(!mprotect(m,page*7,PROT_READ|PROT_WRITE));out=m;
  emit_pushreg(15);
  r64_audit_emit_begin(0,6);r64_ssa_emit(&s);
  if(fault){emit_movimm64(0x1234,15);r64_ssa_rip(15,7,0);}
  r64_audit_call((intptr_t)r64_audit_end,0,0,0);
  emit_popreg(15);output_byte(0xc3);
  assert(!mprotect(m,page*7,PROT_READ|PROT_EXEC));
  for(int i=0;i<100;i++){
   memset(guest,0,256);guest[1]=i+100;
   ((void(*)(void))m)();
  }
  assert(r64_audit_checked==(unsigned long long)(fault+1)*100);
  assert(r64_audit_mismatch==(fault?100:0));assert(!r64_audit_unsupported);
 }
 // The audit trampoline must not alter flags, host registers or XMM state.
 assert(!mprotect(m,page*7,PROT_READ|PROT_WRITE));out=m;
 emit_pushreg(3);emit_pushreg(15);
 emit_movimm64(0x1122334455667788ULL,0);
 emit_movimm64(0x8877665544332211ULL,3);
 // movq xmm0,rax
 output_byte(0x66);output_byte(0x48);output_byte(0x0f);output_byte(0x6e);output_byte(0xc0);
 output_byte(0xf9); // stc
 r64_audit_call((intptr_t)clobber,0,0,0);
 // pushfq; pop rcx
 output_byte(0x9c);emit_popreg(1);
 r64_ssa_rip(0,1,0);r64_ssa_rip(3,2,0);r64_ssa_rip(1,3,0);
 // movq rdx,xmm0
 output_byte(0x66);output_byte(0x48);output_byte(0x0f);output_byte(0x7e);output_byte(0xc2);
 r64_ssa_rip(2,4,0);
 emit_popreg(15);emit_popreg(3);output_byte(0xc3);
 assert(!mprotect(m,page*7,PROT_READ|PROT_EXEC));((void(*)(void))m)();
 assert(guest[1]==0x1122334455667788ULL&&guest[2]==0x8877665544332211ULL);
 assert((guest[3]&1)&&guest[4]==0x1122334455667788ULL);
 munmap(m,size);
}
""")
