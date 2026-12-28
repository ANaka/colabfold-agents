"""Exercise two locally supplied, trusted versions of chat against temporary inboxes."""
from contextlib import ExitStack, closing, redirect_stdout
import hashlib, io, json, os, platform, shutil, sqlite3, sys, tempfile, time
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

DIGEST=lambda b:hashlib.sha256(b).hexdigest()
def emit(*fields):
    print(json.dumps(fields),flush=True)

def client(source,root):
    root.mkdir()
    code=source.read_bytes()
    env={'__file__':str(source.resolve()),'__name__':'offline'}
    exec(compile(code,'chat','exec'),env)
    env['STATE']=root
    env['api']=mock.Mock(side_effect=AssertionError('network disabled'))
    return SimpleNamespace(**env)

INSERT='INSERT INTO messages(id,created,sender,body,seen,author_id) VALUES(?,?,?,?,?,?)'
def row(i,seen):
    return (8000000000+i,'2026-01-01T00:01:01Z','example','test' * 256,seen,123)

def observe(client,db,mode,i):
    out=io.StringIO()
    with redirect_stdout(out):
        start=time.perf_counter_ns()
        if mode=='status':
            n=client.status(db)
        else:
            if mode=='delivery':
                with db:
                    db.execute(INSERT,row(i,0))
            n=client.read(db,mark=(mode!='peek'))
        elapsed=time.perf_counter_ns()-start
    assert n=={'idle':0,'status':None,'delivery':1,'peek':2}[mode]
    return elapsed,DIGEST(out.getvalue().encode())

def experiment(a,b,count,reverse):
    with tempfile.TemporaryDirectory() as tmp,ExitStack() as resources:
        root=Path(tmp)
        old=client(a,root/'old')
        with closing(old.connect()) as src,src:
            src.executemany(INSERT,(row(i,1) for i in range(count)))
            old.put(src,'name','EXAMPLE')
        base=old.STATE/'inbox.db'
        clients={}
        for arm in ('DCAB' if reverse else 'BACD'):
            runner=client(b if arm=='B' else a,root/arm)
            path=runner.STATE/'inbox.db'
            shutil.copyfile(base,path)
            t=time.perf_counter_ns()
            db=runner.connect()
            delta=time.perf_counter_ns()-t
            resources.callback(db.close)
            assert db.execute('SELECT count(*) FROM messages WHERE seen=1').fetchone()==(count,)
            plans=[db.execute('EXPLAIN QUERY PLAN '+q).fetchall() for q in [
                'SELECT id, created, sender, author_id, body FROM messages WHERE seen=0 ORDER BY id',
                'SELECT count(*) FROM messages WHERE seen=0']]
            emit('setup',count,arm,delta,base.stat().st_size,path.stat().st_size,plans)
            clients[arm]=(runner,db)
        # A, C and D are separate copies with the unmodified schema. B is indexed.
        for mode in ['idle','status','peek','delivery']:
            if mode=='peek':
                for runner,db in clients.values():
                    with db: db.executemany(INSERT,[row(count+2,0),row(count+1,0)])
            expected={}
            counter={arm:count+10 for arm in clients}
            def sample(arm):
                i=counter[arm]
                counter[arm]+=1
                t,report=observe(*clients[arm],mode,i)
                key=i if mode=='delivery' else 0
                assert report==expected.setdefault(key,report)
                return t
            for arm in 'ABCD': sample(arm)
            for r in range(8):
                order=('ABBA','BAAB')[(r+reverse)%2]
                first=(r//2+reverse)%2
                for comparison in (first,1-first):
                    arms=order if comparison else order.replace('A','C').replace('B','D')
                    emit('sample',count,mode,r,comparison,arms,[sample(arm) for arm in arms])
            if mode=='peek':
                for runner,db in clients.values():
                    with redirect_stdout(io.StringIO()):assert runner.read(db)==2
            if mode=='delivery':
                # All four inboxes should have exactly the same state including committed writes.
                histories=set()
                for arm,(runner,db) in clients.items():
                    assert db.execute('SELECT count(*) FROM messages WHERE seen=1').fetchone()==(count+2+17,)
                    assert db.execute('SELECT count(*) FROM messages WHERE seen=0').fetchone()==(0,)
                    assert db.execute('PRAGMA integrity_check').fetchall()==[('ok',)]
                    histories.add(tuple(db.execute('SELECT id,seen FROM messages WHERE id>=? ORDER BY id',(8000000000+count,))))
                    runner.api.assert_not_called()
                assert len(histories)==1 and len(expected)==17
            emit('checked',count,mode,len(expected))
        old.api.assert_not_called()
def main():
    if not __debug__:raise RuntimeError('Run with assertions enabled')
    a,b=map(Path,sys.argv[1:3])
    reverse=sys.argv[3:] == ['--reverse']
    emit('env',platform.system(),platform.machine(),platform.python_version(),sqlite3.sqlite_version,
         DIGEST(a.read_bytes()),DIGEST(b.read_bytes()),reverse)
    for n in ([8000,1000] if reverse else [1000,8000]):experiment(a,b,n,reverse)
    emit('verified',512)
if __name__=='__main__':main()
