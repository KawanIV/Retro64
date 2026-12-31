"""Differential tests of exact 0.2.0 patch snippets; no copyrighted ROM required."""
import json, pathlib, subprocess, tempfile, unittest, sys, hashlib
ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import optimize
def changes(k):return next(iter(json.loads(optimize.NEW_MANIFESTS[k].read_text())["files"].values()))["changes"]
def compile_run(code, cxx=False, flags=()):
    with tempfile.TemporaryDirectory() as d:
        p=pathlib.Path(d)/("test.cpp" if cxx else "test.c")
        p.write_text(code)
        out=p.with_suffix("")
        subprocess.run(["g++" if cxx else "gcc","-std=c++11" if cxx else "-std=c11","-O2","-fno-strict-aliasing","-march=x86-64",*flags,str(p),"-o",str(out)],check=True)
        subprocess.run([str(out)],check=True)
class Tests020(unittest.TestCase):
    def test_audio_exact(self):
        ed=changes("audio")
        header=r'''
#include <stdint.h>
#include <stdbool.h>
#include <stdlib.h>
#include <string.h>
#include <assert.h>
#include <stdio.h>
struct hle_t { _Alignas(16) uint8_t alist_buffer[4096]; };
static uint8_t *alist_u8(struct hle_t *h,uint16_t a){return h->alist_buffer+((a^3)&4095);}
static int16_t clamp_s16(int x){return x>32767?32767:x<-32768?-32768:x;}
static void sample_mix(int16_t *d,int16_t s,int16_t g){*d=clamp_s16(*d+((s*g)>>15));}
'''
        helper=ed[0]["new"].replace('#include "memory.h"','')
        out=header+helper
        for side in ("old","new"):
            for i in (1,2,4,5,6):
                body=ed[i][side]
                if i==2:body+='\n        *alist_u8(hle, dmemo++) = *alist_u8(hle, dmemi++);\n        --count;\n    }\n}\n'
                out+=body.replace("void alist_","void "+side+"_alist_")+"\n"
            out+=('void '+side+'''_alist_interleave(struct hle_t* hle,uint16_t dmemo,uint16_t left,uint16_t right,uint16_t count){
uint16_t *dst=(uint16_t*)(hle->alist_buffer+dmemo);
const uint16_t *srcL=(uint16_t*)(hle->alist_buffer+left),*srcR=(uint16_t*)(hle->alist_buffer+right);
'''+ed[3][side]+'''=*(srcL++); uint16_t l2=*(srcL++); uint16_t r1=*(srcR++); uint16_t r2=*(srcR++);
*(dst++)=r2;*(dst++)=l2;*(dst++)=r1;*(dst++)=l1;--count;}}\n''')
        out+=r'''
static uint32_t state=0x12345;
static uint32_t rnd(void){state=state*1664525u+1013904223u;return state;}
int main(void){
struct hle_t a,b;
for(unsigned i=0;i<16000;i++){
 for(unsigned j=0;j<4096;j++) a.alist_buffer[j]=rnd()>>24;
 ((int16_t*)a.alist_buffer)[0]=-32768;((int16_t*)a.alist_buffer)[512]=-32768;
 b=a;unsigned n=rnd()%256, dst=(rnd()%7==0)?2:0,src=i%3==0?dst:i%3==1?dst+2:1024;
 int16_t gain=i%3==0?-32768:(int16_t)rnd();int8_t q=(int8_t)gain;
 switch(i%6){
 case 0:old_alist_mix(&a,dst,src,n,gain);new_alist_mix(&b,dst,src,n,gain);break;
 case 1:old_alist_add(&a,dst,src,n);new_alist_add(&b,dst,src,n);break;
 case 2:old_alist_multQ44(&a,dst,n,q);new_alist_multQ44(&b,dst,n,q);break;
 case 3:dst=rnd()%65536;old_alist_clear(&a,dst,n);new_alist_clear(&b,dst,n);break;
 case 4:dst=rnd()%65536;src=i%2?dst+2:1024;old_alist_move(&a,dst,src,n);new_alist_move(&b,dst,src,n);break;
 case 5:old_alist_interleave(&a,dst,src,2048,n);new_alist_interleave(&b,dst,src,2048,n);break;
 }if(memcmp(&a,&b,sizeof a)!=0){fprintf(stderr,"mismatch i=%u mode=%u n=%u dst=%u src=%u gain=%d\n",i,i%6,n,dst,src,gain);abort();}
}
return 0;}
'''
        compile_run(out)
        # Disable AVX2 dispatch explicitly to exercise SSE2 on modern hosts.
        compile_run(out.replace('#define R64_AUDIO_AVX2 1','/* SSE2 only */'))
    def test_jit_pool(self):
        code=changes("jit")[0]["new"].split("// Add virtual")[0]
        compile_run('#include <stdlib.h>\n#include <assert.h>\nstruct ll_entry{struct ll_entry *next;unsigned addr;};\n'+code+r'''
int main(void){struct ll_entry *a[900];for(int cycle=0;cycle<12;cycle++){
for(int i=0;i<900;i++){a[i]=r64_ll_alloc();assert(a[i]);a[i]->addr=i;for(int j=0;j<i;j++)assert(a[i]!=a[j]);}
for(int i=0;i<900;i++)r64_ll_release(a[i]);assert(r64_ll_pool_size==512);
}r64_ll_flush();assert(!r64_ll_pool&&!r64_ll_pool_size);}
''')
    def test_crc_strict(self):
        ed=changes("graphics")
        code='#include <cassert>\n#include <cstdint>\n#include <cstring>\nusing u32=uint32_t;using u8=uint8_t;\n'
        for side in ("old","new"):
            text=ed[0][side]+r'''
static void init(){for(unsigned i=0;i<256;i++){u32 c=i;for(int j=0;j<8;j++)c=(c>>1)^((c&1)?0xedb88320U:0);
'''+ed[1][side].replace('Reflect( crc, 32 )','c')+'\nstatic u32 crc_fn(u32 crc,const void *buffer,u32 count){u8 *p;u32 orig=crc;\n'+ed[2][side]+'\nreturn crc^orig;}\n'
            code+='namespace n_'+side+' {\n'+text+'\n}\n'
        code+=r'''
int main(){n_old::init();n_new::init();u8 b[8192];u32 s=12345;for(auto &x:b){s=s*1664525u+1013904223u;x=s>>24;}
for(unsigned n=0;n<4096;n++)for(unsigned off=0;off<8;off++){s=s*1664525u+1013904223u;assert(n_old::crc_fn(s,b+off,n)==n_new::crc_fn(s,b+off,n));}}
'''
        compile_run(code,True)
    def test_combined_preimage(self):
        with tempfile.TemporaryDirectory() as d:
            tree=pathlib.Path(d);(tree/'x').write_text('a b c')
            h=hashlib.sha256(b'a b c').hexdigest(); patches=[]
            for i,(old,new) in enumerate([('a','A'),('b','B')]):
                p=tree/str(i);p.write_text(json.dumps(dict(commit='x',files={'x':dict(sha256=h,changes=[dict(old=old,new=new)])})));patches.append(p)
            optimize.apply_many(tree,'x',patches);self.assertEqual((tree/'x').read_text(),'A B c')
if __name__=='__main__':unittest.main()
