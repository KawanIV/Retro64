"""Differential tests of revision-locked 0.6.0 additions."""
import platform, unittest
from test_020 import compile_run
from test_040 import entries

class Tests060(unittest.TestCase):
    def test_spill_order(self):
        helper=entries("spill060","assem_x64.c")[0]["new"].split("static void alloc_reg(")[0]
        compile_run(r'''
#include <stdint.h>
#include <assert.h>
#define HOST_REGS 8
'''+helper+r'''
int main(){
 uint32_t seed=1;
 for(unsigned k=0;k<100000;k++){
  signed char map[8];uint64_t dirty_guest=0;
  seed=seed*1664525u+1013904223u;unsigned dirty=seed>>24;
  for(int h=0;h<8;h++){seed=seed*1664525u+1013904223u;map[h]=(signed char)(seed>>24);
   if(map[h]>=0&&(dirty&(1u<<h)))dirty_guest|=UINT64_C(1)<<(map[h]&63);}
  uint64_t clean=r64_clean_victims(map,dirty);assert(clean==~dirty_guest);
  uint64_t mask=((uint64_t)seed<<32)|(seed^0xabcd1234u), seen=0;
  bool dirty_seen=0;int last_clean=-1,last_dirty=-1;
  while(mask){unsigned r=r64_take_victim(&mask,clean);assert(!(seen&(UINT64_C(1)<<r)));seen|=UINT64_C(1)<<r;
   if((clean>>r)&1){assert(!dirty_seen && (int)r>last_clean);last_clean=r;}
   else{dirty_seen=1;assert((int)r>last_dirty);last_dirty=r;}}
 }
}
'''.replace('bool dirty_seen','int dirty_seen'))
    @unittest.skipUnless(platform.machine()=="x86_64","native x64 emitter")
    def test_addu_fusion(self):
        helper=entries("fusion060","assem_x64.c")[0]["new"].split("static void emit_adc")[0]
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
static void emit_add(int a,int b,int dst){assert(0);}
'''+helper+r'''
int main(){
 unsigned char *m=mmap(0,4096,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANONYMOUS,-1,0);
 assert(m!=MAP_FAILED);out=m;
 r64_addu(7,6,0);output_byte(0xc3);
 assert(out-m==4);
 unsigned char *second=out;
 output_byte(0x55);output_byte(0x89);output_byte(0xfd); // push rbp; mov ebp,edi
 r64_addu(5,6,0);output_byte(0x5d);output_byte(0xc3);
 assert(!mprotect(m,4096,PROT_READ|PROT_EXEC));
 typedef uint32_t (*fn)(uint32_t,uint32_t);
 uint32_t a=1,b=3;
 for(int i=0;i<100000;i++){a=a*1664525u+1013904223u;b=b*22695477u+1;
  assert(((fn)m)(a,b)==a+b);assert(((fn)second)(a,b)==a+b);}
 munmap(m,4096);
}
''')
    def test_dispatch_preserves_variants(self):
        e=entries("dispatch060","new_dynarec.c")[0]
        prefix=r'''
#include <stdint.h>
#include <assert.h>
#include <stddef.h>
typedef unsigned u_int;
struct ll_entry {struct ll_entry *next;u_int vaddr,reg32;};
struct r4300_core {struct {struct {u_int LUT_r[2];}tlb;}cp0;};
static struct ll_entry *jump_in[4096];
'''
        o=e["old"].replace("get_clean(","old_clean(")
        n=e["new"].replace("get_clean(","new_clean(")
        compile_run(prefix+o+n+r'''
int main(){
 struct r4300_core cpu={0};struct ll_entry a={0,0x80000004,0},b={&a,0x80000008,0},c={&b,0x80000004,1};
 jump_in[0]=&c;
 assert(new_clean(&cpu,a.vaddr,~0u)==&a&&jump_in[0]==&c); // specialized variant stays ahead
 assert(new_clean(&cpu,b.vaddr,~0u)==&b&&jump_in[0]==&b); // other PC promoted
 assert(new_clean(&cpu,a.vaddr,0)==&c);
 assert(old_clean(&cpu,a.vaddr,~0u)==&a);
 assert(new_clean(&cpu,0x80000010,~0u)==NULL);
}
''')
    def test_hot_counter_bounded(self):
        e=entries("hot060","new_dynarec.c")[0]["new"]
        helper=e[e.index("#define R64_HOT_SLOTS"):e.index("static void r64_maybe_recompile")]
        compile_run(r'''
#include <assert.h>
#include <stdint.h>
typedef unsigned u_int;
'''+helper+r'''
int main(){
 for(unsigned pc=0x80000000;pc<0x80000000+65*4;pc+=4)
  for(unsigned hits=1;hits<=80;hits++)
   assert(r64_hot_observe(pc)==(hits==64&&pc<0x80000000+64*4));
 assert(r64_hot_budget==64);
}
''')
    def test_rsp_predicate(self):
        e=entries("tier060","rsp_jit.cpp")[0]["new"]
        helper=e[e.index("static bool r64_lui_ori"):e.index("Func CPU::get_jit_block")]
        compile_run(r'''
#include <cassert>
#include <cstdint>
'''+helper+r'''
int main(){
 for(unsigned a=0;a<32;a++)for(unsigned b=0;b<32;b++)for(unsigned c=0;c<32;c++){
  uint32_t x=0x3c008123|(a<<16),y=0x34004567|(b<<21)|(c<<16);
  assert(r64_lui_ori(x,y)==(a&&a==b&&a==c));
 }
}
''',cxx=True)
    @unittest.skipUnless(platform.machine()=="x86_64","native SSA emitter")
    def test_ssa_native_full_register_pressure(self):
        e=entries("ssa060","new_dynarec.c")[0]["new"]
        helper=e[:e.index("static int r64_region_end")]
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
 unsigned fn[]={0x21,0x23,0x2d,0x2f,0x24,0x25,0x26,0x27,0x2a,0x2b,0,2,3,0x38,0x3a,0x3b,0x3c,0x3e,0x3f};
 unsigned it[]={9,0x19,0xc,0xd,0xe,0xa,0xb,0xf};
 for(unsigned k=0;k<1600;k++){
  assert(!mprotect(m,page*7,PROT_READ|PROT_WRITE));out=m;struct r64_ssa s;r64_ssa_init(&s);
  uint32_t instr[24];
  for(unsigned i=0;i<24;i++){
   uint32_t rs=rnd()%32,rt=rnd()%32,rd=rnd()%32,sh=rnd()%32;
   if(k==0)instr[i]=(0x19u<<26)|(i+1)<<21|(i+1)<<16|1; // 24 distinct architectural outputs force spills
   else if(rnd()&1){unsigned f=fn[rnd()%19];if(f==0||f==2||f==3||f>=0x38)rs=0;else sh=0;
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
   for(int i=0;i<24;i++)reference(expected,instr[i]);
   ((void(*)(void))m)();
   assert(!memcmp(expected,guest,sizeof(expected)));
  }
 }
 munmap(m,size);
}
""")
    def test_pipeline_fences_shapes_and_fallback(self):
        e=entries("pipeline060","opengl_ColorBufferReaderWithBufferStorage.cpp")[-1]["new"]
        compile_run(r'''
#include <cassert>
#include <cstdint>
using u32=unsigned;using u8=unsigned char;using GLenum=unsigned;using GLsync=void*;
enum {GL_SYNC_GPU_COMMANDS_COMPLETE,GL_SYNC_FLUSH_COMMANDS_BIT,GL_ALREADY_SIGNALED,GL_CONDITION_SATISFIED,GL_WAIT_FAILED,GL_TIMEOUT_EXPIRED,GL_PIXEL_PACK_BUFFER};
static unsigned writes,reads,finishes,deletes,waits,bound; static bool threaded=false,fail=false,timeout=false;
struct FunctionWrapper{static bool r64IsThreaded(){return threaded;}};
static unsigned char pixels[3];
static GLsync glFenceSync(int,int){return fail?nullptr:(void*)(uintptr_t)(writes+1);}
static GLenum waitfn(GLsync,int,unsigned long long){waits++;return timeout?GL_TIMEOUT_EXPIRED:GL_ALREADY_SIGNALED;}
static auto ptrFenceSync=glFenceSync;static auto ptrClientWaitSync=waitfn;
static void glDeleteSync(GLsync){deletes++;}
static auto ptrDeleteSync=glDeleteSync;
static void glFinish(){finishes++;}
static void glReadPixels(int,int,unsigned,unsigned,GLenum,GLenum,void*){pixels[bound]=++writes;}
using Parameter=unsigned;using ObjectHandle=unsigned;
struct Binder{void bind(unsigned,unsigned n){bound=n;}};
struct Texture{unsigned width=32;};
struct ColorBufferReaderWithBufferStorage{
 struct ReadColorBufferParams{int x0,y0;u32 width,height;bool sync;unsigned colorFormat,colorType,colorFormatBytes;};
 u32 m_curIndex=0,m_numPBO=2,m_PBO[3]={0,1,2};
 GLsync m_fence[3]={};bool m_ready[3]={},m_valid[3]={};ReadColorBufferParams m_params[3]={};
 void *m_PBOData[3]={pixels,pixels+1,pixels+2};
 Binder binder;Binder*m_bindBuffer=&binder;Texture tex;Texture*m_pTexture=&tex;
 void _retire(u32,bool);
 const u8 *_readPixels(const ReadColorBufferParams&,u32&,u32&);
};
'''+e+r'''
int main(){
 ColorBufferReaderWithBufferStorage c;u32 off,stride;
 ColorBufferReaderWithBufferStorage::ReadColorBufferParams p={0,0,32,24,false,1,2,4};
 auto rd=[&](){return *c._readPixels(p,off,stride);};
 assert(rd()==1); // first frame initialized
 assert(rd()==1); // previous matching frame
 assert(rd()==2);
 p.height=16;assert(rd()==4); // size mismatch reads current
 assert(rd()==4);assert(rd()==5);
 p.sync=true;assert(rd()==7);
 p.sync=false;assert(rd()==8); // stale queue discarded after sync
 fail=true;p.sync=true;assert(rd()==9&&finishes);
 fail=false;timeout=true;unsigned prior=finishes;assert(rd()==10&&finishes==prior+1);
 threaded=true;prior=finishes;assert(rd()==11&&finishes==prior+1);
 assert(off==0&&stride==32);
}
''',cxx=True)

if __name__=="__main__":unittest.main()
