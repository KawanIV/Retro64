#!/usr/bin/env python3
"""Compile only the RGBA16 candidate; validate before paired throughput tests."""
import argparse, datetime, json, pathlib, shutil, subprocess, sys
ROOT=pathlib.Path(__file__).resolve().parents[1]
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('rom',type=pathlib.Path)
    p.add_argument('--jobs',type=int,default=4)
    p.add_argument('--repeat',type=int,default=12)
    p.add_argument('--skip-build',action='store_true')
    a=p.parse_args()
    rom=a.rom.expanduser().resolve()
    if not rom.is_file() or rom.suffix.lower() not in ('.z64','.n64','.v64'):
        p.error('Provide an authorized local N64 ROM.')
    if not 1<=a.jobs<=128 or not 2<=a.repeat<=20:
        p.error('Jobs 1..128; repeat 2..20.')
    out=ROOT/'results'/('fbconv-051-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f'))
    out.mkdir(parents=True)
    def run(args, name):
        cmd=[sys.executable,*args]
        with (out/name).open('w') as f:
            f.write(repr(cmd)+'\n');f.flush()
            with subprocess.Popen(cmd,cwd=ROOT,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,errors='replace') as proc:
                for line in proc.stdout:
                    print(line,end='',flush=True);f.write(line);f.flush()
                if proc.wait(): raise subprocess.CalledProcessError(proc.returncode,cmd)
    stage='build'; status='failed'
    try:
        if not a.skip_build:
            run(['scripts/build.py','--target','candidate-fbconv','--offline','--jobs',str(a.jobs)],'build.log')
        stage='unit_test'
        run(['scripts/test_fbconv.py'],'unit-test.log')
        stage='state_validation'
        common=['--neutral-input','--frames','18000','--warmup','1800','--order-seed','5060']
        run(['scripts/benchmark.py',str(rom),'--cases','next-internal-reference','retro64-optimized','retro64-fbconv',
            '--validate-state','--state-interval','300','--repeat','2','--out',str(out/'validation'),*common],'validation.log')
        run(['scripts/validate.py',str(out/'validation')],'validation-report.log')
        stage='throughput'
        run(['scripts/benchmark.py',str(rom),'--cases','retro64-optimized','retro64-fbconv',
             '--validation-results',str(out/'validation'),'--repeat',str(a.repeat),'--out',str(out/'performance'),*common],'performance.log')
        status='complete'
    except (OSError,ValueError,subprocess.CalledProcessError) as e:
        (out/'failure.txt').write_text(str(e)+'\n')
        print(e,file=sys.stderr)
    finally:
        (out/'status.json').write_text(json.dumps({'status':status,'last_stage':stage,'scope':'RAM checkpoints and paired throughput; visual compatibility not yet verified.'},indent=2)+'\n')
        print('Logs:',shutil.make_archive(str(out),'zip',root_dir=out.parent,base_dir=out.name),flush=True)
    return 0 if status=='complete' else 1
if __name__=='__main__':
    sys.exit(main())
