"""Tests compile the exact 0.8.0 manifest snippets and execute native x86-64 code."""
import platform, unittest
from test_020 import compile_run
from test_040 import entries

def patched_ir():
    s=entries("ssa070","new_dynarec.c")[0]["new"]
    # Cumulative anchors outside the SSA snippet are intentionally ignored.
    for group in ("ssa071","ssa072","ssa080"):
        for e in entries(group,"new_dynarec.c"):
            if e["old"] in s:
                assert s.count(e["old"])==1
                s=s.replace(e["old"],e["new"],1)
    return s

class Tests080(unittest.TestCase):
    @unittest.skipUnless(platform.machine()=="x86_64","native SSA emitter")
    def test_native_global_alloc_and_exit_forwarding(self):
        e=patched_ir()
        helper=e[:e.index("// Bounded, instruction-granular CFG")]
        helper+=e[e.index("static void r64_emit_guarded_ssa"):e.index("// Independent scalar semantics")]
        compile_run(r"""
#define _GNU_SOURCE
#include <stdint.h>
#include <stddef.h>
#include <string.h>
#include <assert.h>
#include <sys/mman.h>
#include <unistd.h>
#define HOST_TEMPREG 15
static int r64_080_enabled=1;
static unsigned char *out;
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
static void emit_jne(intptr_t a){output_byte(0x0f);output_byte(0x85);output_w32(a-(intptr_t)out-4);}
static void emit_jmp(intptr_t a){output_byte(0xe9);output_w32(a-(intptr_t)out-4);}
static void set_jump_target(intptr_t a,intptr_t b){
 int n=*(unsigned char*)a==0x0f?6:5;int32_t rel=b-a-n;memcpy((void*)(a+n-4),&rel,4);
}
"""+helper+r"""
static uint64_t rnd(void){static uint64_t s=1234567;s^=s<<13;s^=s>>7;s^=s<<17;return s;}
static uint64_t sx(uint32_t v){return (int64_t)(int32_t)v;}
static void reference(uint64_t *r,uint32_t instr){
 unsigned op=instr>>26,fn=instr&63,rs=(instr>>21)&31,rt=(instr>>16)&31,rd=(instr>>11)&31,sh=(instr>>6)&31;
 uint64_t a=r[rs],b=r[rt],v=0,imm=(int64_t)(int16_t)instr;
 if(op==0){
 switch(fn){
 case 0x21:v=sx((uint32_t)a+(uint32_t)b);break;case 0x23:v=sx((uint32_t)a-(uint32_t)b);break;
 case 0x2d:v=a+b;break;case 0x2f:v=a-b;break;
 case 0x24:v=a&b;break;case 0x25:v=a|b;break;case 0x26:v=a^b;break;case 0x27:v=~(a|b);break;
 case 0x2a:v=(int64_t)a<(int64_t)b;break;case 0x2b:v=a<b;break;
 case 0:v=sx((uint32_t)b<<sh);break;case 2:v=sx((uint32_t)b>>sh);break;case 3:v=sx((int32_t)b>>sh);break;
 case 4:v=sx((uint32_t)b<<(a&31));break;case 6:v=sx((uint32_t)b>>(a&31));break;case 7:v=sx((int32_t)b>>(a&31));break;
 case 0x14:v=b<<(a&63);break;case 0x16:v=b>>(a&63);break;case 0x17:v=(int64_t)b>>(a&63);break;
 case 0x38:v=b<<sh;break;case 0x3a:v=b>>sh;break;case 0x3b:v=(int64_t)b>>sh;break;
 case 0x3c:v=b<<(sh+32);break;case 0x3e:v=b>>(sh+32);break;case 0x3f:v=(int64_t)b>>(sh+32);break;
 default:assert(0);
 }
 if(rd)r[rd]=v;
 }else{
 switch(op){
 case 9:v=sx((uint32_t)a+(uint32_t)imm);break;case 0x19:v=a+imm;break;
 case 0xc:v=a&(uint16_t)instr;break;case 0xd:v=a|(uint16_t)instr;break;case 0xe:v=a^(uint16_t)instr;break;
 case 0xa:v=(int64_t)a<(int64_t)imm;break;case 0xb:v=a<imm;break;case 0xf:v=sx(instr<<16);break;
 default:assert(0);
 }
 if(rt)r[rt]=v;
 }
}
int main(){
 size_t page=sysconf(_SC_PAGESIZE),size=page*8;
 unsigned char *m=mmap(0,size,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANONYMOUS,-1,0);assert(m!=MAP_FAILED);
 uint64_t *guest=(void*)(m+page*7);g_dev.r4300.new_dynarec_hot_state.regs=guest;
 unsigned fn[]={0x21,0x23,0x2d,0x2f,0x24,0x25,0x26,0x27,0x2a,0x2b,0,2,3,0x38,0x3a,0x3b,0x3c,0x3e,0x3f,4,6,7,0x14,0x16,0x17};
 unsigned it[]={9,0x19,0xc,0xd,0xe,0xa,0xb,0xf};
 for(unsigned k=0;k<1600;k++){
  assert(!mprotect(m,page*7,PROT_READ|PROT_WRITE));out=m;struct r64_ssa s;r64_ssa_init(&s);s.global_alloc=1;
  uint32_t instr[32];
  for(unsigned i=0;i<32;i++){
   uint32_t rs=rnd()%32,rt=rnd()%32,rd=rnd()%32,sh=rnd()%32;
   if(k==0)instr[i]=(0x19u<<26)|((i%31)+1)<<21|((i%31)+1)<<16|1; // 24 distinct architectural outputs force spills
   else if(rnd()&1){unsigned f=fn[rnd()%(sizeof(fn)/sizeof(*fn))];if(f==0||f==2||f==3||f>=0x38)rs=0;else sh=0;
    instr[i]=(rs<<21)|(rt<<16)|(rd<<11)|(sh<<6)|f;}
   else {unsigned o=it[rnd()%8];if(o==0xf)rs=0;instr[i]=(o<<26)|(rs<<21)|(rt<<16)|(rnd()&0xffff);}
   assert(r64_decode_ssa(&s,instr[i]));
  }
  for(int i=0;i<s.count;i++)s.v[i].prefer=rnd()%16;
  r64_ssa_allocate(&s);
  if(k==0){assert(s.used==0x7fefu);assert(s.spills>0);}
  unsigned direct=0;
  for(int g=1;g<32;g++)if(s.written[g]&&s.v[s.current[g]].reg>=0&&rnd()%2)direct|=1u<<s.v[s.current[g]].reg;
  for(int h=0;h<16;h++)if(direct&(1u<<h))emit_pushreg(h);
  emit_pushreg(15);r64_ssa_emit_mask(&s,direct);
  for(int g=1;g<32;g++)if(s.written[g]&&s.v[s.current[g]].reg>=0&&(direct&(1u<<s.v[s.current[g]].reg)))
    r64_ssa_rip(s.v[s.current[g]].reg,g+32,0);
  emit_popreg(15);
  for(int h=15;h>=0;h--)if(direct&(1u<<h))emit_popreg(h);
  output_byte(0xc3);assert(out<m+page*7);
  assert(!mprotect(m,page*7,PROT_READ|PROT_EXEC));
  for(int j=0;j<5;j++){
   uint64_t expected[32];guest[0]=expected[0]=0;
   for(int g=1;g<32;g++)guest[g]=expected[g]=rnd();
   for(int i=0;i<32;i++)reference(expected,instr[i]);
   ((void(*)(void))m)();
   assert(!memcmp(expected,guest,sizeof(expected)));
   for(int g=1;g<32;g++)if(s.written[g]&&s.v[s.current[g]].reg>=0&&(direct&(1u<<s.v[s.current[g]].reg)))assert(guest[g+32]==(uint32_t)expected[g]);
  }
 }
 // Test real guarded machine code on both matching and failing inputs.
 assert(!mprotect(m,page*7,PROT_READ|PROT_WRITE));out=m;
 struct r64_ssa u,v;r64_ssa_init(&u);r64_ssa_init(&v);
 v.current[1]=r64_constant(&v,7);
 uint32_t seq[8];for(unsigned i=0;i<8;i++){
   seq[i]=(0x19u<<26)|(1u<<21)|((i+2)<<16)|(i+1);
   assert(r64_decode_ssa(&u,seq[i]));assert(r64_decode_ssa(&v,seq[i]));
 }
 u.global_alloc=v.global_alloc=1;r64_ssa_allocate(&u);r64_ssa_allocate(&v);
 emit_pushreg(15);r64_emit_guarded_ssa(&u,&v,1,7);emit_popreg(15);output_byte(0xc3);
 assert(!mprotect(m,page*7,PROT_READ|PROT_EXEC));
 for(unsigned i=0;i<100;i++){
   uint64_t expected[32];for(int g=0;g<32;g++)guest[g]=expected[g]=g?rnd():0;
   if(i&1)guest[1]=expected[1]=7;
   for(int j=0;j<8;j++)reference(expected,seq[j]);
   ((void(*)(void))m)();assert(!memcmp(expected,guest,sizeof(expected)));
 }
 munmap(m,size);
}
""")
    def test_global_cfg_phi_intervals(self):
        e=patched_ir()
        a=e.index("// Bounded, instruction-granular CFG")
        b=e.index("static int r64_cfg_pure_dst",e.index("static void r64_cfg_plan_fp"))
        cfg=e[a:b]
        x=cfg.index("static int r64_cfg_pure_dst")
        y=cfg.index("static struct r64_fp_interval r64_fp_intervals")
        cfg=cfg[:x]+cfg[y:]
        # standalone exact analysis functions, use real SSA decoder without emitter.
        ir=e[:e.index("static void r64_ssa_stack")]
        ir+=e[e.index("static int r64_decode_ssa"):a]
        compile_run(r'''
#include <stdint.h>
#include <string.h>
#include <assert.h>
static int r64_080_enabled=1;
static unsigned r64_global_values,r64_global_spills,r64_global_mask,r64_global_phi_edges;
'''+ir+cfg+r'''
int main(){
 struct r64_cfg g={0};g.n=7;g.v[0].entry=1;
 for(int i=0;i<g.n;i++)g.v[i].dst=-1;
 // diamond: both sides define r1=7, but only one side writes memory.
 g.v[1].dst=1;g.v[1].ins=0x64010007; // daddiu r1,r0,7
 g.v[2].dst=1;g.v[2].ins=0x64010007;g.v[2].memwrite=1;
 g.v[4].dst=2;g.v[4].ins=0x64220001; // r2=r1+1
 r64_cfg_edge(&g,0,1);r64_cfg_edge(&g,0,2);
 r64_cfg_edge(&g,1,3);r64_cfg_edge(&g,2,3);
 r64_cfg_edge(&g,3,4);r64_cfg_edge(&g,4,5);r64_cfg_edge(&g,5,4);r64_cfg_edge(&g,5,6);
 r64_cfg_dominators(&g);r64_cfg_versions(&g);r64_cfg_constants(&g);
 assert(r64_bit(g.dom[3],0)&&!r64_bit(g.dom[3],1));
 assert(g.loops==1&&g.loop[4]&&g.loop[5]&&!g.loop[3]);
 assert(g.rounds&&g.phis&&g.memphis);
 assert(!(g.loop_invariant[4]&(1u<<2))&&(g.loop_invariant[4]&(1u<<1)));
 assert(g.in[3][1]==r64_cfg_id(3,1,1));
 r64_cfg_plan_gpr(&g);assert(r64_global_values&&r64_global_mask&&r64_global_phi_edges);
 for(int x=1;x<R64_CFG_IDS;x++)if(r64_gpr_color[x]>=0)
  for(int y=x+1;y<R64_CFG_IDS;y++)if(r64_gpr_color[y]==r64_gpr_color[x])
   assert(r64_gpr_interval[x].last<r64_gpr_interval[y].first||r64_gpr_interval[y].last<r64_gpr_interval[x].first);

 assert(g.known[3][1]&&g.value[3][1]==7);
 // Separate bank: COP1 writes pair 4/5, then reads it.
 g.v[1].ins=0x44802000; r64_cfg_fp_operands(&g.v[1]);
 g.v[2].ins=0x44002000; r64_cfg_fp_operands(&g.v[2]);
 assert(g.v[1].fpr_write==(3u<<4)&&g.v[2].fpr_read==(3u<<4));
 r64_cfg_versions(&g);
 unsigned values,spills,mask;r64_cfg_plan_fp(&g,&values,&spills,&mask);
 assert(values>=2&&mask&&spills==0);
 g.v[1].ins=0x64010007;
 // Different values cannot become a constant at merge.
 g.v[2].ins=0x64010008;
 memset(g.out_known,0,sizeof(g.out_known));memset(g.out_value,0,sizeof(g.out_value));
 r64_cfg_constants(&g);assert(!g.known[3][1]);
 // External entry suppresses speculation.
 g.v[2].ins=0x64010007;g.v[3].entry=1;
 r64_cfg_constants(&g);assert(!g.known[3][1]);
}
''')


    @unittest.skipUnless(platform.machine()=="x86_64","native trace")
    def test_trace_alternate_entry(self):
        e=patched_ir()
        helper=e[:e.index("// Bounded, instruction-granular CFG")]
        trace=e[e.index("static int r64_trace_end"):e.index("static void r64_emit_guarded_ssa")]
        compile_run(r"""
#define _GNU_SOURCE
#include <stdint.h>
#include <stddef.h>
#include <string.h>
#include <assert.h>
#include <sys/mman.h>
#include <unistd.h>
#define HOST_TEMPREG 15
static int r64_080_enabled=1;
static unsigned char *out;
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
static void emit_jne(intptr_t a){output_byte(0x0f);output_byte(0x85);output_w32(a-(intptr_t)out-4);}
static void emit_jmp(intptr_t a){output_byte(0xe9);output_w32(a-(intptr_t)out-4);}
static void set_jump_target(intptr_t a,intptr_t b){
 int n=*(unsigned char*)a==0x0f?6:5;int32_t rel=b-a-n;memcpy((void*)(a+n-4),&rel,4);
}
"""+helper+r"""
#define HOST_REGS 8
static int slen=15,bt[32],is_ds[32];
static uint32_t source[32];
static signed char regmap_pre[32][HOST_REGS];
static struct {signed char regmap[HOST_REGS];unsigned isconst;}regs[32];
static struct {int n,rounds;}r64_global={15,1};
"""+trace+r"""
int main(){
 for(int i=0;i<slen;i++)source[i]=(0x19u<<26)|(1u<<21)|(1u<<16)|1; // daddiu r1,r1,1
 memset(regmap_pre,-1,sizeof(regmap_pre));memset(regs,0,sizeof(regs));
 for(int i=0;i<slen;i++)memset(regs[i].regmap,-1,HOST_REGS);
 bt[7]=1;bt[10]=1;int first,blocks;
 int end=r64_trace_end(2,&first,&blocks);assert(end==14&&first==7&&blocks==3);
 is_ds[6]=1;assert(r64_trace_end(2,&first,&blocks)==2);is_ds[6]=0;
 uint32_t old=source[6];source[6]=0x10000000;assert(r64_trace_end(2,&first,&blocks)==2);source[6]=old;
 regs[6].regmap[0]=40;assert(r64_trace_end(2,&first,&blocks)==2);regs[6].regmap[0]=-1;
 end=r64_trace_end(2,&first,&blocks);assert(end==14&&first==7);
 size_t page=sysconf(_SC_PAGESIZE);unsigned char *m=mmap(0,2*page,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANONYMOUS,-1,0);
 assert(m!=MAP_FAILED);uint64_t *g=(void*)(m+page);g_dev.r4300.new_dynarec_hot_state.regs=g;out=m;
 struct r64_ssa fast,alt;r64_ssa_init(&fast);r64_ssa_init(&alt);fast.global_alloc=alt.global_alloc=1;
 for(int i=2;i<end;i++)assert(r64_decode_ssa(&fast,source[i]));
 for(int i=first;i<end;i++)assert(r64_decode_ssa(&alt,source[i]));
 r64_ssa_allocate(&fast);r64_ssa_allocate(&alt);
 emit_pushreg(15);r64_ssa_emit(&fast);intptr_t jump=(intptr_t)out;emit_jmp(0);
 unsigned char *entry=out;emit_pushreg(15);r64_ssa_emit(&alt);
 set_jump_target(jump,(intptr_t)out);emit_popreg(15);output_byte(0xc3);
 assert(!mprotect(m,page,PROT_READ|PROT_EXEC));
 for(int j=0;j<1000;j++){
   g[1]=UINT64_MAX-j;((void(*)(void))m)();assert(g[1]==UINT64_MAX-j+(end-2));
   g[1]=UINT64_MAX-j;((void(*)(void))entry)();assert(g[1]==UINT64_MAX-j+(end-first));
 }
 munmap(m,2*page);
}
""")

    def test_memory_forwarding_proof(self):
        e=next(e["new"] for e in entries("ssa080","new_dynarec.c") if "static int r64_memory_previous_lw" in e["new"])
        helper=e[e.index("static int r64_memory_previous_lw"):e.index("#endif")]
        for edit in entries("ssa080","new_dynarec.c"):
            if edit["old"] in helper:helper=helper.replace(edit["old"],edit["new"],1)
        compile_run(r"""
#include <stdint.h>
#include <assert.h>
#include <string.h>
#define LOAD 5
static int r64_080_enabled=1;
static int bt[4],is_ds[4],itype[4],opcode[4],rs1[4],rt1[4],imm[4];
static signed char regmap_pre[4][8];
struct regstat {signed char regmap[8],regmap_entry[8];};
static struct regstat regs[4];
static struct {int n,rounds;unsigned short in[4][65];}r64_global={4,1};
static int get_reg(signed char *m,int g){for(int h=0;h<8;h++)if(m[h]==g)return h;return -1;}
"""+helper+r"""
int main(){
 struct regstat r;memset(&r,-1,sizeof(r));memset(regmap_pre,-1,sizeof(regmap_pre));
 itype[0]=LOAD;opcode[0]=opcode[1]=0x23;rs1[0]=rs1[1]=5;rt1[0]=6;rt1[1]=7;imm[0]=imm[1]=4;
 r.regmap[3]=r.regmap_entry[3]=regmap_pre[1][3]=regs[0].regmap[3]=6;
 assert(r64_memory_previous_lw(1,&r,0,1,2)==3);
 r64_global.in[1][32]=1;assert(r64_memory_previous_lw(1,&r,0,1,2)<0);r64_global.in[1][32]=0;
 r64_global.in[1][5]=1;assert(r64_memory_previous_lw(1,&r,0,1,2)<0);r64_global.in[1][5]=0;
 bt[1]=1;assert(r64_memory_previous_lw(1,&r,0,1,2)<0);bt[1]=0;
 is_ds[0]=1;assert(r64_memory_previous_lw(1,&r,0,1,2)<0);is_ds[0]=0;
 imm[0]=8;assert(r64_memory_previous_lw(1,&r,0,1,2)<0);imm[0]=4;
 assert(r64_memory_previous_lw(1,&r,3,1,2)<0);
 regs[0].regmap[3]=5;assert(r64_memory_previous_lw(1,&r,0,1,2)<0);regs[0].regmap[3]=6;
 r.regmap_entry[3]=5;assert(r64_memory_previous_lw(1,&r,0,1,2)<0);
}
""")

    @unittest.skipUnless(platform.machine()=="x86_64","SSE2 machine code")
    def test_fp_native_moves_and_audit(self):
        e=patched_ir()
        helper=e[:e.index("// Bounded, instruction-granular CFG")]
        fp=e[e.index("static void r64_xmm_mem"):e.index("static void r64_restore_legacy_constants")]
        compile_run(r"""
#define _GNU_SOURCE
#include <stdint.h>
#include <stddef.h>
#include <string.h>
#include <assert.h>
#include <sys/mman.h>
#include <unistd.h>
#define HOST_TEMPREG 15
static int r64_080_enabled=1;
static unsigned char *out;
static struct {struct {struct {uint64_t *regs;void *cp1_regs_simple[32],*cp1_regs_double[32];}new_dynarec_hot_state;}r4300;}g_dev;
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
static void emit_jne(intptr_t a){output_byte(0x0f);output_byte(0x85);output_w32(a-(intptr_t)out-4);}
static void emit_jmp(intptr_t a){output_byte(0xe9);output_w32(a-(intptr_t)out-4);}
static void set_jump_target(intptr_t a,intptr_t b){
 int n=*(unsigned char*)a==0x0f?6:5;int32_t rel=b-a-n;memcpy((void*)(a+n-4),&rel,4);
}
"""+helper+r"""
static unsigned r64_fp_native,r64_ssa_audit;
static uint64_t r64_audit_checked,r64_audit_fp_checked,r64_audit_memory_checked,r64_audit_mismatch;
static int is_delayslot,opcode2[2];
static uint32_t source[2],start;
static struct {int n,rounds;unsigned short in[2][65];}r64_global={2,1};
static signed char r64_fpr_color[200];
#define M64MSG_ERROR 1
#define DebugMessage(...) ((void)0)
static void emit_readptr(intptr_t addr,int r){
 emit_movimm64(addr,r);output_rex(1,r>>3,0,r>>3);output_byte(0x8b);output_modrm(2,r&7,r&7);
 if((r&7)==4)output_sib(0,4,4);output_w32(0);
}
static void emit_andimm(int a,int imm,int b){emit_mov64(a,b);r64_ssa_alu_imm(b,4,imm,0);}
static void emit_cmpimm(int r,int imm){r64_ssa_alu_imm(r,7,imm,0);}
static void emit_jeq(intptr_t a){output_byte(0x0f);output_byte(0x84);output_w32(a-(intptr_t)out-4);}
static void x87(int op,int r,int ext){output_rex(0,0,0,r>>3);output_byte(op);output_modrm(2,r&7,ext);if((r&7)==4)output_sib(0,4,4);output_w32(0);}
static void emit_flds(int r){x87(0xd9,r,0);}static void emit_fldl(int r){x87(0xdd,r,0);}
static void emit_fstps(int r){x87(0xd9,r,3);}static void emit_fstpl(int r){x87(0xdd,r,3);}
static void r64_audit_call(intptr_t fn,uint32_t pc,uintptr_t word,unsigned n){assert(0);} // audit callback tested independently below
"""+fp+r"""
int main(){
 size_t page=sysconf(_SC_PAGESIZE);unsigned char *m=mmap(0,page,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANONYMOUS,-1,0);assert(m!=MAP_FAILED);
 uint64_t a=0,b=0,c=0,d=0;g_dev.r4300.new_dynarec_hot_state.cp1_regs_double[1]=&a;g_dev.r4300.new_dynarec_hot_state.cp1_regs_double[2]=&b;
 g_dev.r4300.new_dynarec_hot_state.cp1_regs_simple[1]=&c;g_dev.r4300.new_dynarec_hot_state.cp1_regs_simple[2]=&d;
 r64_global.in[0][34]=1;r64_fpr_color[1]=15;
 for(int wide=0;wide<=1;wide++){
   assert(!mprotect(m,page,PROT_READ|PROT_WRITE));out=m;opcode2[0]=16+wide;source[0]=(17u<<26)|((16u+wide)<<21)|(1u<<11)|(2u<<6)|6;
   emit_pushreg(15);assert(r64_fp_move_native(0,2));emit_popreg(15);output_byte(0xc3);
   assert(!mprotect(m,page,PROT_READ|PROT_EXEC));
   for(int j=0;j<1000;j++){
     a=0x3ff0000000000000ull+j;c=0x3f800000u+j; b=d=0;
     ((void(*)(void))m)();if(wide)assert(a==b);else assert((uint32_t)c==(uint32_t)d);
   }
   a=0x8000000000000000ull;c=0x80000000u;b=d=1;((void(*)(void))m)();if(wide)assert(a==b);else assert((uint32_t)c==(uint32_t)d);
   r64_fp_audit_begin(0x80001000,source[0],0);r64_fp_audit_end();assert(!r64_audit_mismatch);
   r64_fp_audit_begin(0x80001000,source[0],0);if(wide)b^=1;else d^=1;r64_fp_audit_end();
   assert(r64_audit_mismatch==1);r64_audit_mismatch=0;
 }
 assert(r64_fp_native==2&&r64_audit_fp_checked==4);munmap(m,page);
}
""")

    @unittest.skipUnless(platform.machine()=="x86_64","native x86-64 audit")
    def test_global_trace_audit_and_fault_detection(self):
        e=patched_ir()
        ir=e[:e.index("// Bounded, instruction-granular CFG")]
        audit=e[e.index("// Independent scalar semantics"):e.index("// The legacy allocator")]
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
static unsigned long long r64_audit_checked,r64_audit_mismatch,r64_audit_unsupported,r64_audit_trace_checked;
static int r64_080_enabled=1,r64_emitting_trace=1;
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
 struct r64_ssa s;r64_ssa_init(&s);s.global_alloc=1;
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
  assert(r64_audit_checked==(unsigned long long)(fault+1)*100);assert(r64_audit_trace_checked==r64_audit_checked);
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

    def test_report_and_reference_variants(self):
        from build import NEW_GROUPS
        from benchmark import CASES
        from ssa_audit_report import parse_log
        from pathlib import Path
        import tempfile
        assert "ssa080" in NEW_GROUPS["ssa-eager"]
        assert "ssa080" not in NEW_GROUPS["reference-072-eager"]
        assert "ssa072" in NEW_GROUPS["reference-072-eager"]
        assert "retro64-072-eager" in CASES
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"retroarch.log"
            p.write_text("Retro64 AUDIT FP mismatch: pc=80001000 width=4 expected=0000000000000001 actual=0000000000000002\nRetro64 AUDIT extra: memory=8 fp=12 traces=42\nRetro64 AUDIT summary: checked=62 mismatch=1 unsupported=0 skipped=0\n")
            r=parse_log(p)
            assert r["status"]=="native_region_mismatch"
            assert r["extra"]["trace_checked"]==42
            assert r["extra_mismatches"][0]["kind"]=="fp"
