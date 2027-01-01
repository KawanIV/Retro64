"""Compile actual replacement snippets against a recording OpenGL stub.

No ROM, driver or upstream checkout is required. These tests compare GL call
sequences and cache state, not rendering output or emulator performance.
"""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import optimize
from benchmark import verify_optimized_build
from build import NEW_GROUPS, variant_args

MANIFEST = json.loads(optimize.MANIFEST.read_text())
FILES = {Path(k).name: v for k, v in MANIFEST["files"].items()}


def compile_run(source, defines=()):
    with tempfile.TemporaryDirectory() as d:
        src = Path(d) / "test.cpp"
        exe = Path(d) / "test"
        src.write_text(source)
        subprocess.run(["g++", "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
                        *defines, str(src), "-o", str(exe)], check=True)
        subprocess.run([str(exe)], check=True)


class OptimizationTests(unittest.TestCase):
    def test_revision_and_preimage_guards(self):
        self.assertEqual(MANIFEST["commit"], json.loads((ROOT / "sources.lock.json").read_text())["next"]["commit"])
        with tempfile.TemporaryDirectory() as tmp:
            tree = Path(tmp)
            with self.assertRaisesRegex(RuntimeError, "revision mismatch"):
                optimize.apply_to(tree, "wrong")
            for name in MANIFEST["files"]:
                p = tree / name
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text("not upstream")
            with self.assertRaisesRegex(RuntimeError, "preimage mismatch"):
                optimize.apply_to(tree, MANIFEST["commit"])
            self.assertTrue(all((tree / n).read_text() == "not upstream" for n in MANIFEST["files"]))

    def test_stale_alias_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            binary = d / "retro64_libretro.so"
            binary.write_bytes(b"synthetic")
            (d / "build-manifest.json").write_text(json.dumps({"retro64": {"identical_to": "mupen64plus_next_libretro.so"}}))
            with self.assertRaisesRegex(ValueError, "stale"):
                verify_optimized_build(d, ["retro64-optimized"])
            item = {"variant": "optimized", "make_args":variant_args("optimized",MANIFEST["commit"]), "commit": MANIFEST["commit"],
                    "sha256": hashlib.sha256(binary.read_bytes()).hexdigest(),
                    "optimization_patch_sha256": hashlib.sha256(optimize.MANIFEST.read_bytes()).hexdigest(),
                    "geometry_patch_sha256": None,
                    "shader_patch_sha256": None, **{k + "_patch_sha256": hashlib.sha256(v.read_bytes()).hexdigest() if k in NEW_GROUPS["optimized"] else None for k,v in optimize.NEW_MANIFESTS.items()}}
            (d / "build-manifest.json").write_text(json.dumps({"retro64": item}))
            self.assertIsNotNone(verify_optimized_build(d, ["retro64-optimized"]))
            binary.write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "stale"):
                verify_optimized_build(d, ["retro64-optimized"])

    def test_texture_parameter_calls_equivalent(self):
        edit = FILES["opengl_TextureManipulationObjectFactory.cpp"]["changes"][0]
        # Use both exact method bodies from the patch, with GL/Context stubs.
        prefix = r'''
#include <cassert>
#include <unordered_map>
#include <vector>
#include <array>
#include <random>
using u32 = unsigned;
using GLenum = unsigned;
using GLint = int;
using GLfloat = float;
enum {GL_TEXTURE_MAG_FILTER=1, GL_TEXTURE_MIN_FILTER, GL_TEXTURE_WRAP_S,
 GL_TEXTURE_WRAP_T, GL_TEXTURE_MAX_LEVEL, GL_TEXTURE_MAX_ANISOTROPY_EXT};
struct Param {
 int v = -1;
 Param() = default;
 Param(int n):v(n){}
 bool isValid() const {return v != -1;}
 explicit operator int() const {return v;}
 explicit operator unsigned() const {return unsigned(v);}
 explicit operator float() const {return float(v);}
};
namespace graphics {
 namespace textureParameters { const Param WRAP_CLAMP_TO_EDGE(17); }
 struct Context { struct TexParameters {
  Param handle, textureUnitIndex, target, magFilter, minFilter, wrapS, wrapT, maxMipmapLevel, maxAnisotropy;
 }; };
}
struct texture_params { GLint magFilter,minFilter,wrapS,wrapT,maxMipmapLevel; GLfloat maxAnisotropy; };
using TextureParams = std::unordered_map<u32,texture_params>;
using Call = std::array<int,4>;
std::vector<Call> calls;
void glTexParameteri(GLenum target, GLenum param, GLint v) {calls.push_back({1,int(target),int(param),v});}
void glTexParameterf(GLenum target, GLenum param, GLfloat v) {calls.push_back({2,int(target),int(param),int(v)});}
struct CachedBindTexture { void bind(Param unit, Param target, Param handle) {
 calls.push_back({3,int(unit),int(target),int(handle)});
} };
struct Set2DTextureParameters {
 virtual void setTextureParameters(const graphics::Context::TexParameters &)=0;
 virtual ~Set2DTextureParameters()=default;
};
'''
        def cls(name, method):
            return f'''
struct {name} : Set2DTextureParameters {{
 CachedBindTexture* m_bind;
 TextureParams* m_texparams;
 bool m_supportMipmapLevel;
 {name}(CachedBindTexture* b,TextureParams* t,bool supported):m_bind(b),m_texparams(t),m_supportMipmapLevel(supported){{}}
 {method}
}};
'''
        main = r'''
int main() {
 std::mt19937 rng(1184);
 for(bool mip : {false,true}) {
  CachedBindTexture b;
  TextureParams oldMap,newMap;
  Old old(&b,&oldMap,mip); New fast(&b,&newMap,mip);
  for(int i=0;i<20000;++i) {
   graphics::Context::TexParameters p;
   p.handle = int(rng()%257); p.target=3; p.textureUnitIndex=int(rng()%8);
   auto value=[&](){return int(rng()%9)-1;};
   p.magFilter=value(); p.minFilter=value(); p.wrapS=value(); p.wrapT=value();
   p.maxMipmapLevel=value(); p.maxAnisotropy=value();
   if (i%11==0) {oldMap.erase(unsigned(p.handle));newMap.erase(unsigned(p.handle));}
   if (i%997==0) {oldMap.clear();newMap.clear();}
   calls.clear(); old.setTextureParameters(p); auto expected=calls;
   calls.clear(); fast.setTextureParameters(p); assert(calls==expected);
   assert(oldMap.size()==newMap.size());
   auto a=oldMap.find(unsigned(p.handle)), c=newMap.find(unsigned(p.handle));
   assert((a==oldMap.end())==(c==newMap.end()));
   if(a!=oldMap.end()) {
    const auto &x=a->second,&y=c->second;
    assert(x.magFilter==y.magFilter && x.minFilter==y.minFilter && x.wrapS==y.wrapS
       && x.wrapT==y.wrapT && x.maxMipmapLevel==y.maxMipmapLevel && x.maxAnisotropy==y.maxAnisotropy);
   }
  }
 }
}
'''
        source = prefix + cls("Old", edit["old"]) + cls("New", edit["new"]) + main
        compile_run(source)
        compile_run(source, ["-DEMSCRIPTEN"])

    def test_enable_slots_and_vertex_fast_path(self):
        h = FILES["opengl_CachedFunctions.h"]["changes"]
        c = FILES["opengl_CachedFunctions.cpp"]["changes"]
        prefix = r'''
#include <array>
#include <cassert>
#include <unordered_map>
#include <vector>
#include <utility>
using u32=unsigned;
enum {GL_BLEND=0x0BE2,GL_CULL_FACE=0x0B44,GL_DEPTH_TEST=0x0B71,
 GL_DEPTH_CLAMP=0x864F,GL_CLIP_DISTANCE0=0x3000,GL_DITHER=0x0BD0,
 GL_POLYGON_OFFSET_FILL=0x8037,GL_SCISSOR_TEST=0x0C11};
namespace graphics {
 struct Parameter {
  unsigned v;
  Parameter():v(~0u){}
  Parameter(unsigned value):v(value){}
  explicit operator unsigned()const{return v;}
  bool operator==(Parameter b)const{return v==b.v;}
  void reset(){v=~0u;}
  bool isValid()const{return v!=~0u;}
 };
}
using graphics::Parameter;
struct GLInfo{bool isGLESX;};
std::vector<std::pair<unsigned,bool>> calls;
struct CachedEnable {
 const Parameter parameter;
 Parameter stored;
 CachedEnable(Parameter p):parameter(p){}
 void reset(){stored.reset();}
 void enable(bool v){
  if(!parameter.isValid() || stored==Parameter(unsigned(v)))return;
  stored=Parameter(unsigned(v));
  calls.emplace_back(unsigned(parameter),v);
 }
 unsigned get(){return unsigned(stored);}
};
void glEnableVertexAttribArray(unsigned i){calls.emplace_back(i,true);}
void glDisableVertexAttribArray(unsigned i){calls.emplace_back(i,false);}
constexpr unsigned MaxAttribIndex=16;
'''
        tail = r'''
 if (it == m_enables.end()) {
  auto res=m_enables.emplace(key,_parameter);
  if(res.second) return &(res.first->second);
  return nullptr;
 }
 return &(it->second);
}
'''
        def variant(side, name):
            decl = h[2][side]
            ctor = c[1][side].replace("CachedFunctions::CachedFunctions",f"{name}::{name}")
            return f'''
struct {name} {{
 typedef std::unordered_map<u32,CachedEnable> EnableParameters;
 {decl}
 {name}(const GLInfo&);
 CachedEnable* getCachedEnable(Parameter);
 void reset(){{{c[2][side]}}}
}};
{ctor}
CachedEnable* {name}::getCachedEnable(Parameter _parameter){{
{c[3][side]}
{tail}
'''
        vertex = f'''
class CachedVertexAttribArray {{
public:
 {h[0]["new"]}
 void reset(){{m_attribs.fill(Parameter());}}
private:
 {h[1]["new"]}
}};
{c[0]["new"]}
 if (_enable) glEnableVertexAttribArray(_index);
 else glDisableVertexAttribArray(_index);
}}
'''
        main = r'''
int main(){
 const unsigned keys[]={GL_BLEND,GL_CULL_FACE,GL_DEPTH_TEST,GL_DEPTH_CLAMP,
 GL_CLIP_DISTANCE0,GL_DITHER,GL_POLYGON_OFFSET_FILL,GL_SCISSOR_TEST,35,36};
 for(bool es : {false,true}){
  Old old(GLInfo{es}); New fast(GLInfo{es});
  for(int i=0;i<10000;++i){
   unsigned k=keys[(i*7+i/11)%10];bool value=(i%3)==0;
   calls.clear();old.getCachedEnable(k)->enable(value);auto expected=calls;
   calls.clear();fast.getCachedEnable(k)->enable(value);assert(calls==expected);
   assert(old.getCachedEnable(k)->get()==fast.getCachedEnable(k)->get());
  }
  assert(fast.m_enables.size()==2);
  auto *stable=fast.getCachedEnable(GL_BLEND);
  for(unsigned k=100;k<5000;++k)fast.getCachedEnable(k);
  assert(fast.getCachedEnable(GL_BLEND)==stable);
  fast.getCachedEnable(GL_BLEND)->enable(true);
  fast.reset();calls.clear();
  fast.getCachedEnable(GL_BLEND)->enable(true);
  assert(calls.size()==1);
 }
 CachedVertexAttribArray cache;
 calls.clear();
 cache.enableVertexAttribArray(3,true);
 cache.enableVertexAttribArray(3,true);
 cache.enableVertexAttribArray(3,false);
 cache.enableVertexAttribArray(3,false);
 cache.reset();cache.enableVertexAttribArray(3,false);
 assert(calls.size()==3);
}
'''
        compile_run(prefix + variant("old","Old") + variant("new","New") + vertex + main)


if __name__ == "__main__":
    unittest.main()
