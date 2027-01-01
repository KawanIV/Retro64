#!/usr/bin/env python3
"""Compare the exact source converter and writer with the candidate on x86-64."""
import argparse, json, pathlib, subprocess, tempfile
ROOT = pathlib.Path(__file__).resolve().parents[1]
p = argparse.ArgumentParser(description=__doc__)
p.add_argument('--source', type=pathlib.Path, default=ROOT/'upstream/next')
p.add_argument('--cxx', default='c++')
a = p.parse_args()
base = a.source.resolve()/'GLideN64/src/BufferCopy'
m = json.loads((ROOT/'optimization/fbconv051.json').read_text())['files']
color = m['GLideN64/src/BufferCopy/ColorBufferToRDRAM.cpp']['changes']
writer = m['GLideN64/src/BufferCopy/WriteToRDRAM.h']['changes'][0]
def header(s):
    return '\n'.join(l for l in s.splitlines() if not l.startswith(('#ifndef','#define WriteToRDRAM','#include','#endif')))
old = header(writer['old'])
for name in ('writeToRdram','dummyTester','valueTester'):
    old = old.replace(name,name+'Ref')
dispatch = color[1]['new'].split('#if defined(__x86_64__) || defined(_M_X64)')[1].split('#else')[0]
for oldname,newname in [('m_pCurFrameBuffer->m_startAddress','buffer'),('m_pCurFrameBuffer->m_size','size'),('m_blueNoiseIdx','ColorBufferToRDRAM::m_blueNoiseIdx')]:
    dispatch = dispatch.replace(oldname,newname)
code = r'''
#include <algorithm>
#include <cstdint>
#include <vector>
#include <random>
#include <chrono>
#include <cstdio>
#include "BlueNoiseTexture.h"
using u8=uint8_t; using u16=uint16_t; using u32=uint32_t; using s32=int32_t;
struct Config {
    enum BufferDitheringMode {bdmDisable,bdmBayer,bdmMagicSquare,bdmBlueNoise};
    struct {u32 enableDitheringPattern,rdramImageDitheringMode,hacks;} generalEmulation;
    struct {u32 nativeResFactor;} frameBufferEmulation;
};
static Config config;
#define hack_paper_mario_subscreen (1<<5)
class ColorBufferToRDRAM {
public:
    union RGBA {struct {u8 r,g,b,a;};u32 raw;};
    static u32 m_blueNoiseIdx;
    static u16 _RGBAtoRGBA16(u32,u32,u32);
};
u32 ColorBufferToRDRAM::m_blueNoiseIdx=0;
''' + old + '\n' + header(writer['new']) + '\n' + color[0]['new'] + r'''
#define ARGS u32 *ptr_src,u16 *ptr_dst,u32 width,u32 height,u32 numPixels,u32 _startAddress,u32 buffer,u32 size
__attribute__((noinline)) static void ref(ARGS) {
    writeToRdramRef<u32,u16>(ptr_src,ptr_dst,&ColorBufferToRDRAM::_RGBAtoRGBA16,dummyTesterRef<u32>,1,width,height,numPixels,_startAddress,buffer,size);
}
__attribute__((noinline)) static void candidate(ARGS) {
''' + dispatch + r'''
}
int main() {
    std::mt19937 rng(4430);
    unsigned long long cases=0;
    for (u32 mode=0; mode<5; ++mode)
    for (u32 pattern=0;pattern<2;++pattern)
    for (u32 factor=0;factor<3;++factor)
    for (u32 paper=0;paper<2;++paper)
    for (u32 plane=0;plane<8;++plane) {
        config.generalEmulation={pattern, mode, paper ? 32U : 0U};
        config.frameBufferEmulation={factor};
        ColorBufferToRDRAM::m_blueNoiseIdx=plane;
        for (u32 k=0;k<8;++k) {
            u32 w=16+k*9, h=70, offset=(k*5)%w, n=k%2 ? w*h-offset : w*3+7;
            std::vector<u32> src(w*h+32);
            std::vector<u16> d1(w*h+64,0x1234),d2=d1;
            for(auto &v:src) v=rng();
            for(u32 i=0;i<256;++i) src[i]=i|(i<<8)|(i<<16)|((i%2?255U:0U)<<24);
            ref(src.data(),d1.data()+8+offset,w,h,n,0x1000+offset*2,0x1000,2);
            candidate(src.data(),d2.data()+8+offset,w,h,n,0x1000+offset*2,0x1000,2);
            if(d1!=d2){std::printf("FAIL mode=%u plane=%u offset=%u\n",mode,plane,offset);return 1;}
            ++cases;
        }
    }
    std::printf("Differential: %llu identical cases (including guard areas)\n",cases);
    const u32 w=320,h=240, n=w*h;
    std::vector<u32> src(n);std::vector<u16> dst(n);
    for(auto &v:src)v=rng();
    for(u32 mode=0;mode<4;++mode){
        config.generalEmulation={0,mode,0};config.frameBufferEmulation={1};
        auto run=[&](bool fast){
            auto t=std::chrono::steady_clock::now();
            for(u32 i=0;i<300;++i){
                ColorBufferToRDRAM::m_blueNoiseIdx=i&7;
                if(fast)candidate(src.data(),dst.data(),w,h,n,0x1000,0x1000,2);
                else ref(src.data(),dst.data(),w,h,n,0x1000,0x1000,2);
                asm volatile("" ::: "memory");
            }
            return std::chrono::duration<double,std::milli>(std::chrono::steady_clock::now()-t).count();
        };
        double refsum=0, csum=0;
        for(int r=0;r<3;++r){double x,y;if(r%2){y=run(true);x=run(false);}else{x=run(false);y=run(true);}refsum+=x;csum+=y;}
        std::printf("mode %u: reference %.2f ms candidate %.2f ms local time reduction %.1f%%\n",mode,refsum/3,csum/3,100*(1-csum/refsum));
    }
}
'''
with tempfile.TemporaryDirectory() as td:
    f = pathlib.Path(td)/'test.cpp'
    f.write_text(code)
    exe = f.with_suffix('')
    subprocess.run([a.cxx,'-std=c++11','-O3','-fno-strict-aliasing','-I',str(base),str(f),str(base/'BlueNoiseTexture.cpp'),'-o',str(exe)],check=True)
    subprocess.run([str(exe)],check=True)
