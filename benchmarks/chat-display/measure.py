"""Measure local chat in a fresh process. All rows and paths are synthetic."""
from pathlib import Path
import fcntl,hashlib,json,os,resource,sqlite3,subprocess as sp,sys,tempfile,time

def emit(*a):
    print(json.dumps(a),flush=True)
def digest(b):
    return hashlib.sha256(b).hexdigest()
def cpu():
    r=resource.getrusage(resource.RUSAGE_CHILDREN)
    return round(1e9*(r.ru_utime+r.ru_stime))

N=2500
CASES=[
 ('peek500',500,'mixed',['peek']),
 ('read_all',2500,'mixed',['read']),
 ('recent5',0,'mixed',['recent','5']),
 ('recent50',0,'mixed',['recent','50']),
 ('read100',100,'mixed',['read']),
 ('empty',0,'mixed',['peek']),
 ('tab500',500,'tab',['peek']),
 ('filtered500',500,'filtered',['peek']),
]

def body(i,kind):
    block=[
        '[TEAM → ALL] Local report '+str(i),
        'Tried the revised implementation. Here are the totals from a second run and both control groups.',
        '',
        '| iteration | first option | second option | median |',
        '|--:|--:|--:|--:|',
        *(f'| {j} | {i+j+2} ms | {i+j} ms | {i+j+1} ms |' for j in range(4)),
        'Details — measured in µs. Δ → 3.0%.',
        'No variance in the generated replies on this run. Example https://example.org/test/'+str(i),
        'I can recheck again when the new compiler package is available. Could you share the exact setup?',
    ]
    if kind=='tab':return '\n'.join('\t'+s for s in block)
    if kind=='filtered':return '\n'.join(s+'\x1b[0m\u202e' for s in block)
    if i%4==0:return '[OTHER -> TEAM] Thanks for checking.'
    if i%9==0:block.insert(4,'\tindent\x00byte\u202e\t')
    if i%11==0:block.insert(6,'two\u2028lines\x1b')
    if i%13==0:block+=block[1:]
    return '\n'.join(block)

class Inbox:
    def __init__(self,folder,kind,a,b):
        self.path=folder/kind
        self.state=self.path/'.git/chat'
        self.state.mkdir(parents=True)
        self.lock=(self.state/'listener.lock').open('a')
        fcntl.flock(self.lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        self.env={'PATH':str(folder/'empty'),'HOME':str(folder),'LC_ALL':'C','TMPDIR':str(folder)}
        for label,s in [('A',a),('B',b)]:
            (self.path/label).write_bytes(s)
        self.db=sqlite3.connect(self.state/'inbox.db')
        with self.db as db:
            db.execute('CREATE TABLE messages (id INTEGER PRIMARY KEY, created TEXT, sender TEXT, body TEXT, seen INTEGER DEFAULT 0, author_id INTEGER)')
            db.execute('CREATE INDEX messages_unread ON messages(seen) WHERE seen=0')
            db.execute('CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT)')
            db.executemany('INSERT INTO messages VALUES (?,?,?,?,1,?)',(
                (i,'2026-01-01T00:00:00Z','member' if i%3 else 'peer',body(i,kind),11 if i%3 else 22)
                for i in range(1,N+1)))
            db.executemany('INSERT INTO meta VALUES (?,?)',[('sync','0'),('name','TEAM'),('inline_from','member:11')])
        self.answers={}

    def call(self,label,kind,n,cmd):
        assert cmd[0] in ('recent','show','peek','read')
        with self.db as db:
            db.execute("UPDATE meta SET value=? WHERE key='sync'",(str(int(time.time())),))
            db.execute("UPDATE messages SET seen=1 WHERE seen=0")
            if n:db.execute("UPDATE messages SET seen=0 WHERE id>?",(N-n,))
        args=[sys.executable,'-IBS',label,*cmd]
        startcpu=cpu()
        start=time.monotonic_ns()
        r=sp.run(args,env=self.env,cwd=self.path,stdin=sp.DEVNULL,capture_output=True,timeout=20)
        wall=time.monotonic_ns()-start
        user=cpu()-startcpu
        assert r.returncode==0 and not r.stderr,(args,r.stderr[:310])
        count=n if cmd[0]=='peek' else 0
        assert [row[0] for row in db.execute('SELECT id FROM messages WHERE seen=0 ORDER BY id')]==list(range(N-count+1,N+1))
        expected=1 if cmd[0]=='show' else int(cmd[1]) if cmd[0]=='recent' else n
        assert r.stdout.count(b'End of comment #')==expected
        assert b'\x1b' not in r.stdout and '\u202e'.encode() not in r.stdout
        facts=[len(r.stdout),digest(r.stdout),count]
        assert self.answers.setdefault(kind,facts)==facts
        return [label,wall,user,*facts]
    def close(self):
        self.lock.close()
        self.db.close()

def main(a,b,label):
    assert __debug__ and label in ('run01a','run01b')
    reverse=label.endswith('b')
    emit('env',label,sys.version,digest(a),digest(b),digest(Path(__file__).read_bytes()))
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        (root/'empty').mkdir()
        inbox={k:Inbox(root,k,a,b) for k in ['mixed','tab','filtered']}
        try:
            for case,n,k,cmd in CASES+[('show',0,'mixed',['show','99']),('outside',0,'mixed',['recent','15','--external'])]:
                for arm in ('BA' if reverse else 'AB'):
                    emit('pre',case,inbox[k].call(arm,case,n,cmd))
            for i in range(4):
                order='BAAB' if reverse^(i%2) else 'ABBA'
                turn=(i*3+int(reverse)*4)%len(CASES)
                for case,n,k,cmd in CASES[turn:]+CASES[:turn]:
                    for pair in (['AA','AB'] if reverse^(i in (0,3)) else ['AB','AA']):
                        emit('quartet',i,case,pair,order,
                             [inbox[k].call(pair[x=='B'],case,n,cmd) for x in order])
        finally:
            for box in inbox.values():box.close()
    emit('done',label)
if __name__=='__main__':
    main(Path(sys.argv[1]).resolve().read_bytes(),Path(sys.argv[2]).resolve().read_bytes(),sys.argv[3])
