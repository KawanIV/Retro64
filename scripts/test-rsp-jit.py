#!/usr/bin/env python3
"""Compile and execute the real hot-tier RSP JIT against synthetic IMEM."""
import argparse,json,subprocess,tempfile
from pathlib import Path
import build,optimize
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument("--jobs",type=int,default=4);p.add_argument("--offline",action="store_true")
 a=p.parse_args()
 if not 1<=a.jobs<=128:p.error("jobs 1..128")
 build.UPSTREAM.mkdir(exist_ok=True)
 lock=json.loads(build.LOCK.read_text());src=build.source_for("next",lock,a.offline);commit=lock["next"]["commit"]
 with tempfile.TemporaryDirectory(prefix="retro64-test-rsp-",dir=build.UPSTREAM) as temp:
  work=Path(temp);tree=work/"source";tree.mkdir();tar=work/"source.tar"
  build.run(["git","archive","--format=tar","-o",str(tar),commit],cwd=src)
  build.run(["tar","-xf",str(tar),"-C",str(tree)])
  optimize.apply_many(tree,commit,[optimize.MANIFEST,*optimize.NEW_MANIFESTS.values()])
  r=tree/"mupen64plus-rsp-paraLLEl"
  sources=[r/"parallel.cpp",r/"rsp_jit.cpp",r/"rsp_disasm.cpp",r/"jit_allocator.cpp",*r.glob("rsp/*.cpp"),*r.glob("arch/simd/rsp/*.cpp")]
  sources += [r/"lightning/lib"/(n+".c") for n in ("lightning","jit_disasm","jit_memory","jit_names","jit_note","jit_print","jit_size")]
  objs=[x.with_suffix(".o") for x in sources]
  flags=[x if x!="HAVE_PARALLEL_RSP=0" else "HAVE_PARALLEL_RSP=1" for x in build.SOURCES["next"]["flags"]]
  build.run(["make",f"-j{a.jobs}","platform=unix",*flags,"GIT_VERSION="+commit[:7],*[str(x.relative_to(tree)) for x in objs]],cwd=tree)
  dest=work/"rsp-test"
  build.run(["g++","-std=c++11","-O2","-msse2","-I"+str(r),"-I"+str(r/"arch/simd/rsp"),"-I"+str(r/"lightning/include"),str(build.ROOT/"tests/rsp_tier_integration.cpp"),*map(str,objs),"-lpthread","-ldl","-o",str(dest)],cwd=tree)
  build.run([str(dest)],cwd=tree)
if __name__=="__main__":main()
