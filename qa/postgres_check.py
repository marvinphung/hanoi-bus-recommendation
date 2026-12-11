import os
import socket
import subprocess
import tempfile
from pathlib import Path

from qa.run_acceptance import ROOT


def main():
    pg=Path(os.environ.get('QA_PG_BIN','/usr/lib/postgresql/16/bin'))
    share=os.environ.get('QA_PG_SHARE','/usr/share/postgresql/16')
    work=ROOT/'.qa-work'
    work.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=work) as d:
        d=Path(d)
        with socket.socket() as sock:
            sock.bind(('127.0.0.1',0))
            port=sock.getsockname()[1]
        def command(name,*args):
            return subprocess.run([str(pg/name if (pg/name).exists() else Path('/usr/lib/postgresql/16/bin')/name),*map(str,args)],check=True,text=True)
        command('initdb','-D',d/'pg','-L',share,'-A','trust','--no-locale','-E','UTF8')
        command('pg_ctl','-D',d/'pg','-l',d/'pg.log','-o',f"-h 127.0.0.1 -k '' -p {port}",'-w','start')
        try:
            for mode,seed in [('real','seed_postgresql.sql'),('synthetic','seed_postgresql_mo_phong.sql')]:
                opts=('-h','127.0.0.1','-p',port)
                command('createdb',*opts,mode)
                command('psql',*opts,'-d',mode,'-v','ON_ERROR_STOP=1','-f','database/schema_postgresql.sql','-f','database/'+seed)
                command('psql',*opts,'-d',mode,'-v','ON_ERROR_STOP=1','-c','SELECT count(*) FROM TUYEN_DUONG')
        finally:
            command('pg_ctl','-D',d/'pg','-m','fast','-w','stop')


if __name__=='__main__':
    main()
