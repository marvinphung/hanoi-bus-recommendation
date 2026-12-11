"""Chạy validator và dựng ngoại tuyến trong bản sao tạm."""
import hashlib
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

from qa.run_acceptance import OUT, ROOT, dump


def tables(path):
    with sqlite3.connect(path.as_uri()+'?mode=ro',uri=True) as db:
        return {name:(len(rows),hashlib.sha256(repr(sorted(rows,key=repr)).encode()).hexdigest())
                for (name,) in db.execute("select name from sqlite_master where type='table' and name not glob 'sqlite_*'")
                for rows in [list(db.execute(f'SELECT * FROM "{name}"'))]}


def main():
    work=ROOT/'.qa-work'
    work.mkdir(exist_ok=True)
    runs=[]
    with tempfile.TemporaryDirectory(dir=work) as temp:
        root=Path(temp)
        for d in ('scripts','config','database','data'):
            shutil.copytree(ROOT/d,root/d,ignore=shutil.ignore_patterns('interim','__pycache__'))
        (root/'reports').mkdir()
        for stem in ('validate_data','validate_network','build_all'):
            cases=['--offline'] if stem=='build_all' else ['real','synthetic']
            for mode in cases:
                args=[sys.executable,f'scripts/{stem}.py']+([mode] if mode.startswith('--') else ['--mode',mode])
                log=OUT/f'evidence/logs/{stem}-{mode}.log'
                if stem=='build_all':
                    args[-1]='--offline'
                with log.open('w') as f:
                    result=subprocess.run(args,cwd=root,stdout=f,stderr=subprocess.STDOUT,timeout=300)
                runs.append(dict(cmd=args[1:],rc=result.returncode,log=str(log.relative_to(OUT))))
                if stem.startswith('validate'):
                    report=root/f'reports/{stem.replace("validate_data","validation").replace("validate_network","network")}_{mode}.json'
                    if report.exists():
                        shutil.copyfile(report,OUT/'evidence'/report.name)
        comparison={}
        for original in (ROOT/'database').glob('*.sqlite3'):
            before=tables(original); after=tables(root/'database'/original.name)
            comparison[original.name]={k:dict(original=before.get(k),rebuilt=after.get(k),same=before.get(k)==after.get(k)) for k in sorted(before.keys()|after.keys())}
        dump('evidence/logs/rebuild-comparison.json',dict(runs=runs,comparison=comparison))
    return any(r['rc'] for r in runs)


if __name__=='__main__':
    raise SystemExit(main())
