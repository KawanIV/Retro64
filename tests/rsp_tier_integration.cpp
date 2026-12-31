// Standalone actual ParaLLEl-RSP JIT execution; no ROM or graphics dependency.
#include "rsp_jit.hpp"
#include <cassert>
#include <cstdint>
#include <cstdio>
using namespace RSP;
int main(){
 alignas(64) uint32_t imem[1024]={},dmem[1024]={},rdram[1024]={};
 uint32_t regs[16]={},irq=0;
 JIT::CPU cpu;
 cpu.set_imem(imem);cpu.set_dmem(dmem);cpu.set_rdram(rdram);
 auto &s=cpu.get_state();
 for(unsigned i=0;i<16;i++)s.cp0.cr[i]=&regs[i];
 s.cp0.irq=&irq;
 // First instruction cannot be fused: latent delay slot is possible.
 imem[0]=0; imem[1]=0x3c018123; imem[2]=0x34214567; imem[3]=0x0000000d;
 cpu.invalidate_imem();
 auto run=[&](uint32_t expected){
  s.pc=0;s.sr[1]=0;s.has_delay_slot=0;regs[4]=0;
  assert(cpu.run()==MODE_BREAK);
  assert(s.sr[1]==expected);
 };
 run(0x81234567);
 auto cold=cpu.get_jit_block(0);
 for(unsigned i=0;i<80;i++)run(0x81234567);
 auto hot=cpu.get_jit_block(0);
 assert(cold!=hot);
 // New IMEM version must not execute old code; original version may reuse hot tier.
 imem[2]=0x342100a5;cpu.invalidate_imem();run(0x812300a5);
 assert(cpu.get_jit_block(0)!=hot);
 imem[2]=0x34214567;cpu.invalidate_imem();run(0x81234567);
 assert(cpu.get_jit_block(0)==hot);
 // Branch skips ORI, LUI is executed as delay slot. Hot tier must not fuse.
 imem[0]=0x10000002;imem[1]=0x3c018123;imem[2]=0x34214567;imem[3]=0x0000000d;
 cpu.invalidate_imem();for(unsigned i=0;i<90;i++)run(0x81230000);
 // Branch targets ORI directly, so LUI must not be moved across entry.
 imem[0]=0x10000001;imem[1]=0;imem[2]=0x34214567;imem[3]=0x0000000d;
 cpu.invalidate_imem();for(unsigned i=0;i<90;i++)run(0x4567);
 puts("Actual RSP JIT: cold/hot code, IMEM invalidation and delay slots OK");
}
