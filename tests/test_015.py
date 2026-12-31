"""Compile exact 0.1.5 patch snippets, compare numerical and cache behavior."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from optimize import MANIFEST, GEOMETRY_MANIFEST, SHADER_MANIFEST, apply_to
from build import VARIANTS


def changes(path):
    return {Path(k).name: v["changes"] for k, v in json.loads(path.read_text())["files"].items()}


GEO = changes(GEOMETRY_MANIFEST)
SHADER = changes(SHADER_MANIFEST)


def run_cpp(source, flags=()):
    with tempfile.TemporaryDirectory() as d:
        src, exe = Path(d)/"test.cpp", Path(d)/"test"
        src.write_text(source)
        subprocess.run(["g++","-std=c++11","-O3","-msse2","-mno-avx","-ffp-contract=off",
                        "-Wall","-Wextra","-Werror","-Wno-sign-compare",*flags,str(src),"-o",str(exe)],check=True)
        subprocess.run([str(exe)],check=True)


class GeometryShaderTests(unittest.TestCase):
    def test_patch_sets_disjoint_and_guarded(self):
        lock=json.loads((ROOT/"sources.lock.json").read_text())["next"]["commit"]
        paths=[MANIFEST,GEOMETRY_MANIFEST,SHADER_MANIFEST,ROOT/"instrumentation"/"edits.json"]
        used=set()
        for p in paths:
            m=json.loads(p.read_text())
            self.assertEqual(m["commit"],lock)
            self.assertTrue(used.isdisjoint(m["files"]))
            used.update(m["files"])
        self.assertEqual(VARIANTS["reference-014"][2:], (True,False,False,False))
        self.assertEqual(VARIANTS["geometry"][2:], (True,True,False,False))
        self.assertEqual(VARIANTS["shader"][2:], (True,False,True,False))
        self.assertEqual(VARIANTS["reference-015"][2:], (True,True,True,False))
        with tempfile.TemporaryDirectory() as d:
            for path in (GEOMETRY_MANIFEST,SHADER_MANIFEST):
                with self.assertRaisesRegex(RuntimeError,"revision mismatch"):
                    apply_to(Path(d),"invalid",path)

    def test_matrix_values_alias_and_simd_self_check(self):
        p=GEO["3DMath.cpp"][0]
        old=p["old"].replace("void MultMatrix(","__attribute__((noinline)) void OriginalMatrix(")
        source=r'''
#include <cstring>
#include <cassert>
#include <random>
#include <cstdio>
'''+old+p["new"]+r'''
int main(){
 std::mt19937 rng(6515);
 const auto val=[&](){return float(int(rng()%20001)-10000)/97.0f;};
#ifdef R64_MATRIX_SSE2
 const bool compatible = r64MatrixSelfCheck();
#ifndef __FAST_MATH__
 assert(compatible);
#endif
#endif
 for(int t=0;t<30000;++t){
  float a[4][4],b[4][4],expected[4][4],actual[4][4];
  for(auto &row:a)for(auto &v:row)v=val();
  for(auto &row:b)for(auto &v:row)v=val();
  if(t%17==0){memset(a,0,sizeof(a));for(int k=0;k<4;k++)a[k][k]=1;}
  OriginalMatrix(a,b,expected); MultMatrix(a,b,actual);
  assert(memcmp(expected,actual,sizeof(actual))==0);
#ifdef R64_MATRIX_SSE2
  if(compatible){r64MultMatrixSSE2(a,b,actual);assert(memcmp(expected,actual,sizeof(actual))==0);}
#endif
  float origA[4][4],origB[4][4],newA[4][4],newB[4][4];
  memcpy(origA,a,sizeof(a));memcpy(newA,a,sizeof(a));memcpy(origB,b,sizeof(b));memcpy(newB,b,sizeof(b));
  if(t%2){OriginalMatrix(origA,origB,origA);MultMatrix(newA,newB,newA);}
  else{OriginalMatrix(origA,origB,origB);MultMatrix(newA,newB,newB);}
  assert(memcmp(origA,newA,sizeof(a))==0 && memcmp(origB,newB,sizeof(b))==0);
 }
 // Deliberately unaligned to 16-byte boundary, while float-aligned.
 alignas(16) float arr[49]={};
 auto a=reinterpret_cast<float (*)[4]>(arr+1);
 auto b=reinterpret_cast<float (*)[4]>(arr+17);
 auto c=reinterpret_cast<float (*)[4]>(arr+33);
 for(int j=0;j<4;++j){a[j][j]=1;b[j][j]=2;}
 MultMatrix(a,b,c);
 for(int j=0;j<4;++j)for(int k=0;k<4;++k)assert(c[j][k]==(j==k?2.0f:0.0f));
}
'''
        run_cpp(source,["-fno-fast-math"])
        run_cpp(source,["-ffast-math","-fno-strict-aliasing"])
        run_cpp(source,["-fno-fast-math","-U__SSE2__"])

    def test_vertex_clip_and_preservation(self):
        edits=GEO["gSP.cpp"]
        source=r'''
#include <cstring>
#include <cassert>
#include <cstddef>
#include <random>
#include <algorithm>
'''+edits[0]["new"]+r'''
using u32=unsigned; using u8=unsigned char; using f32=float;
#define CLIP_NEGX 1
#define CLIP_POSX 2
#define CLIP_NEGY 4
#define CLIP_POSY 8
#define CLIP_W 16
struct SPVertex {float x,y,z,w;float rest[18];u32 modify;u8 HWLight,clip;short flag;};
struct Window {float scale=1;float getAdjustScale(){return scale;}};
Window window;
Window &dwnd(){return window;}
'''+edits[1]["old"].replace("gSPTransformVector_default","originalVector").replace("void originalVector", "__attribute__((noinline)) void originalVector")+edits[1]["new"].replace("void gSPTransformVector_default", "__attribute__((noinline)) void gSPTransformVector_default")+edits[2]["old"].replace("gSPClipVertex","originalClip")+edits[2]["new"]+edits[3]["old"].replace("gSPTransformVertex","originalVertex").replace("void originalVertex", "__attribute__((noinline)) void originalVertex")+edits[3]["new"].replace("void gSPTransformVertex", "__attribute__((noinline)) void gSPTransformVertex")+r'''
int main(){
 std::mt19937 rng(153);
 auto val=[&](){return float(int(rng()%20001)-10000)/77.0f;};
 for(int t=0;t<20000;++t){
  float m[4][4],a[4],b[4];
  for(auto &row:m)for(auto &v:row)v=val();
  for(auto &v:a)v=val();
  memcpy(b,a,sizeof(a));originalVector(a,m);gSPTransformVector_default(b,m);
  assert(memcmp(a,b,sizeof(a))==0);
  SPVertex old[5]={},fast[5]={};
  for(auto &v:old){v.x=val();v.y=val();v.z=val();v.w=val();v.modify=rng();v.HWLight=31;v.flag=19;for(auto& c:v.rest)c=val();}
  memcpy(fast,old,sizeof(old));
  originalVertex<4>(1,old,m);gSPTransformVertex<4>(1,fast,m);
  assert(memcmp(old,fast,sizeof(old))==0);
  originalVertex<1>(0,old,m);gSPTransformVertex<1>(0,fast,m);
  assert(memcmp(old,fast,sizeof(old))==0);
  window.scale=val()/20.0f;
  originalClip<4>(1,old);gSPClipVertex<4>(1,fast);
  originalClip<1>(0,old);gSPClipVertex<1>(0,fast);
  assert(memcmp(old,fast,sizeof(old))==0);
 }
 // Boundary, negative W, zero and exact threshold.
 for(float w:{-1.f,-0.f,0.f,0.01f,1.f})for(float x:{-1.f,-0.f,0.f,0.01f,1.f}){
  SPVertex a={};a.x=x;a.y=-x;a.w=w;SPVertex b=a;window.scale=1;
  originalClip<1>(0,&a);gSPClipVertex<1>(0,&b);assert(a.clip==b.clip);
 }
}
'''
        run_cpp(source,["-fno-fast-math"])
        run_cpp(source,["-ffast-math","-fno-strict-aliasing"])
        run_cpp(source,["-fno-fast-math","-U__SSE2__"])

    def test_lighting_position_branch(self):
        edit=GEO["gSP.cpp"][4]
        src=r'''
#include <cassert>
#include <cstring>
using u32=unsigned;
#define G_LIGHTING 1
#define G_POINT_LIGHTING 2
struct SPVertex {float x,y,z;u32 modify;};
struct {u32 geometryMode;} gSP;
struct {bool legacy;bool isLegacyVertexPipeline(){return legacy;}} GBI;
bool g_ConkerUcode;
template<u32 VNUM> void verify(u32 v, SPVertex *spVtx){
'''+edit["new"]+r'''
 bool consumer=(gSP.geometryMode&G_LIGHTING)&&(!GBI.legacy||((gSP.geometryMode&G_POINT_LIGHTING)&&!g_ConkerUcode));
 assert(needPosition==consumer);
 for(unsigned i=0;i<VNUM;++i){
  assert(spVtx[v+i].modify==0);
  if(consumer)assert(vPos[i][0]==spVtx[v+i].x&&vPos[i][1]==spVtx[v+i].y&&vPos[i][2]==spVtx[v+i].z&&vPos[i][3]==0);
 }
}
int main(){for(unsigned mode=0;mode<4;++mode)for(bool legacy:{false,true})for(bool conker:{false,true}){
 gSP.geometryMode=mode;GBI.legacy=legacy;g_ConkerUcode=conker;
 SPVertex vertices[4]={{1,2,3,42},{4,5,6,42},{7,8,9,42},{10,11,12,42}};
 verify<4>(0,vertices);
}}
'''
        run_cpp("#include <initializer_list>\n"+src)

    def test_lazy_point_light_order(self):
        edit=GEO["gSP.cpp"][6]
        prefix=r"""
#include <cassert>
#include <vector>
#include <random>
using u32=unsigned;
struct SPVertex {float value=0;};
struct {unsigned numLights; struct {bool is_point[12];} lights;
 struct {unsigned modelViewi=0; float modelView[1][4][4]={};} matrix;} gSP;
unsigned transforms;
std::vector<unsigned> events;
void gSPTransformVector(float *pos,float (*)[4]){++transforms;pos[0]*=2;}
void processPointLight(unsigned i,float *pos,SPVertex &v){events.push_back(i*2);v.value+=pos[0]+i;}
void processDirectionalLight(bool first,unsigned i,SPVertex &v){events.push_back(i*2+1);v.value+=i+(first?1:0);}
"""
        def wrap(name,side):
            return f"""
void {name}(float _vecPos[1][4],SPVertex &vtx) {{
 const unsigned j=0;const bool useFirstColor=true;
 {edit[side]}
}}
"""
        main=r"""
int main(){
 std::mt19937 rng(150);
 for(unsigned t=0;t<10000;++t){
  gSP.numLights=rng()%13;bool hasPoint=false;
  for(unsigned l=0;l<gSP.numLights;++l){gSP.lights.is_point[l]=(rng()%3)==0;hasPoint|=gSP.lights.is_point[l];}
  float a[1][4]={{3,1,2,0}},b[1][4]={{3,1,2,0}};SPVertex x,y;
  transforms=0;events.clear();oldLoop(a,x);auto expected=events;assert(transforms==1);
  transforms=0;events.clear();newLoop(b,y);
  assert(events==expected&&x.value==y.value&&transforms==unsigned(hasPoint));
 }
}
"""
        run_cpp(prefix+wrap("oldLoop","old")+wrap("newLoop","new")+main)

    def test_shader_cache_collisions_and_lifecycle(self):
        h=SHADER["Combiner.h"][0]
        edit=SHADER["Combiner.cpp"][2]
        prefix=r'''
#include <cassert>
#include <map>
#include <vector>
#include <memory>
#include <random>
using u64=unsigned long long;
struct CombinerKey {u64 mux;explicit CombinerKey(u64 v):mux(v){} u64 getMux() const{return mux;}
 bool operator==(const CombinerKey& b)const{return mux==b.mux;}
 bool operator<(const CombinerKey& b)const{return mux<b.mux;}};
namespace graphics {
struct CombinerProgram{CombinerKey key;unsigned serial;unsigned updates=0;
 CombinerProgram(CombinerKey k,unsigned id):key(k),serial(id){}
 const CombinerKey& getKey() const{return key;}
 void update(bool){++updates;}
};
using Combiners=std::map<CombinerKey,CombinerProgram*>;
}
'''
        def cls(name,side):
            clear="r64InvalidateCombiners();" if side=="new" else ""
            return f'''
struct {name} {{
 bool m_bChanged=false;
 graphics::CombinerProgram *m_pCurrent=nullptr;
 unsigned compiles=0;
 std::vector<std::unique_ptr<graphics::CombinerProgram>> owned;
 {h[side]}
 graphics::CombinerProgram *Combiner_Compile(CombinerKey requested) {{
   // Simulate canonicalization to a different key on selected requests.
   CombinerKey actual(requested.mux%7==0 ? requested.mux ^ 0x1000000ULL : requested.mux);
   owned.emplace_back(new graphics::CombinerProgram(actual,++compiles));
   return owned.back().get();
 }}
 void setCombine(u64 requested){{
  const CombinerKey key(requested);
  if(m_pCurrent!=nullptr && m_pCurrent->getKey()==key){{m_bChanged=false;return;}}
  {edit[side]}
 }}
 void reset(){{{clear} m_pCurrent=nullptr;m_combiners.clear();owned.clear();compiles=0;}}
 void special(){{m_pCurrent=nullptr;}}
}};
'''
        main=r'''
int main(){
 Old a;New b;std::mt19937_64 rng(1093);
 for(unsigned i=0;i<100000;++i){
  if(i%251==0){a.reset();b.reset();}
  if(i%19==0){a.special();b.special();}
  u64 k=(rng()%283)|((rng()%4)<<56);
  if(i%3==0)k=1;
  if(i%3==1)k=2;
  a.setCombine(k);b.setCombine(k);
  assert(a.compiles==b.compiles&&a.m_bChanged==b.m_bChanged);
  assert(a.m_pCurrent->serial==b.m_pCurrent->serial&&a.m_pCurrent->key==b.m_pCurrent->key);
  assert(a.m_pCurrent->updates==b.m_pCurrent->updates);
  assert(a.m_combiners.size()==b.m_combiners.size());
 }
 b.reset();for(auto &e:b.m_r64Recent)assert(e.program==nullptr);
 // More than 64 keys guarantee direct-cache collisions; fallback is still correct.
 for(unsigned i=1;i<200;++i)b.setCombine(i);
}
'''
        run_cpp(prefix+cls("Old","old")+cls("New","new")+main)


if __name__ == "__main__":
    unittest.main()
