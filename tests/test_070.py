"""Native and CFG regression tests for 0.7.0."""
import platform, unittest, tempfile, subprocess, sys, os, json, shutil
from pathlib import Path
from test_020 import compile_run
from test_040 import entries

class Tests070(unittest.TestCase):
    @unittest.skipUnless(platform.machine()=="x86_64","native SSA emitter")
    def test_ssa_native_variable_shifts(self):
        e=entries("ssa070","new_dynarec.c")[0]["new"]
        helper=e[:e.index("// Bounded, instruction-granular CFG")]
        helper+=e[e.index("static void r64_emit_guarded_ssa"):e.index("static void r64_emit_region")]
        compile_run(r"""
#define _GNU_SOURCE
#include <stdint.h>
#include <stddef.h>
#include <string.h>
#include <assert.h>
#include <sys/mman.h>
#include <unistd.h>
#define HOST_TEMPREG 15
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
  assert(!mprotect(m,page*7,PROT_READ|PROT_WRITE));out=m;struct r64_ssa s;r64_ssa_init(&s);
  uint32_t instr[32];
  for(unsigned i=0;i<32;i++){
   uint32_t rs=rnd()%32,rt=rnd()%32,rd=rnd()%32,sh=rnd()%32;
   if(k==0)instr[i]=(0x19u<<26)|((i%31)+1)<<21|((i%31)+1)<<16|1; // 24 distinct architectural outputs force spills
   else if(rnd()&1){unsigned f=fn[rnd()%(sizeof(fn)/sizeof(*fn))];if(f==0||f==2||f==3||f>=0x38)rs=0;else sh=0;
    instr[i]=(rs<<21)|(rt<<16)|(rd<<11)|(sh<<6)|f;}
   else {unsigned o=it[rnd()%8];if(o==0xf)rs=0;instr[i]=(o<<26)|(rs<<21)|(rt<<16)|(rnd()&0xffff);}
   assert(r64_decode_ssa(&s,instr[i]));
  }
  r64_ssa_allocate(&s);
  if(k==0){assert(s.used==0x7fefu);assert(s.spills>0);}
  emit_pushreg(15);r64_ssa_emit(&s);emit_popreg(15);output_byte(0xc3);assert(out<m+page*7);
  assert(!mprotect(m,page*7,PROT_READ|PROT_EXEC));
  for(int j=0;j<5;j++){
   uint64_t expected[32];guest[0]=expected[0]=0;
   for(int g=1;g<32;g++)guest[g]=expected[g]=rnd();
   for(int i=0;i<32;i++)reference(expected,instr[i]);
   ((void(*)(void))m)();
   assert(!memcmp(expected,guest,sizeof(expected)));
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
 r64_ssa_allocate(&u);r64_ssa_allocate(&v);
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
    def test_cfg_phi_loop_and_memory_versions(self):
        e=entries("ssa070","new_dynarec.c")[0]["new"]
        a=e.index("// Bounded, instruction-granular CFG")
        b=e.index("static int r64_cfg_pure_dst")
        # standalone exact analysis functions, use real SSA decoder without emitter.
        ir=e[:e.index("static void r64_ssa_stack")]
        ir+=e[e.index("static int r64_decode_ssa"):a]
        cfg=e[a:b]
        compile_run(r'''
#include <stdint.h>
#include <string.h>
#include <assert.h>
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
 assert(g.in[3][1]==r64_cfg_id(3,1,1));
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

    def test_state_checkpoint_proxy_and_comparison(self):
        from validate import compare_states
        root=Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);core=d/"fake.so";proxy=d/"proxy.so"
            subprocess.run(["gcc","-shared","-fPIC",str(root/"tests/fake_core.c"),"-o",str(core)],check=True)
            subprocess.run(["make","-C",str(root/"profiler"),f"OUT={proxy}"],check=True)
            rows=[]
            for label in ("reference","candidate"):
                folder=d/f"01-{label}";folder.mkdir()
                env=dict(os.environ,RETRO64_TARGET_CORE=str(core),RETRO64_PROFILE_OUT=str(folder/"trace.csv"),
                         RETRO64_PROFILE_MAX_RUNS="6",RETRO64_VALIDATE_STATE_INTERVAL="2",
                         RETRO64_VALIDATE_STATE_OUT=str(folder/"state.csv"))
                subprocess.run([sys.executable,str(root/"tests/fake_frontend.py"),"-L",str(proxy),"--max-frames","6"],env=env,check=True)
                rows.append(dict(case=label,repeat=1,requested_frames=6,status="measured_pending_visual_validation",
                                 completion_confirmed=True,profile_sha256="same"))
            (d/"metadata.json").write_text(json.dumps(dict(state_validation=True,state_interval=2)))
            (d/"results.json").write_text(json.dumps(rows))
            self.assertEqual(compare_states(d,"reference")["state_status"],"matching")
            p=d/"01-candidate"/"state.csv";lines=p.read_text().splitlines();lines[-1]="6,4,0000000000000000"
            p.write_text("\n".join(lines)+"\n")
            self.assertEqual(compare_states(d,"reference")["comparisons"][0]["different_checkpoints"],[6])

if __name__=="__main__":unittest.main()
