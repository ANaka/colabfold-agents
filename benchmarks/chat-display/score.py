"""Offline elapsed and child CPU replay, using paired means per quartet."""
from pathlib import Path
from statistics import median
import hashlib,json,sys

cases=['peek500','read_all','recent5','recent50','read100','empty','tab500','filtered500']
unread=[500,0,0,0,0,0,500,500,0,0]
def read(path,reverse):
    it=iter(map(json.loads,path.read_text().splitlines()))
    label='run01b' if reverse else 'run01a'
    env=next(it)
    assert env[:2]==['env',label] and env[3]!=env[4]
    assert env[5]==hashlib.sha256(Path(__file__).with_name('measure.py').read_bytes()).hexdigest()
    answers={}
    def check(case,call,arm):
        actual,wall,user,size,sha,n=call
        assert actual==arm and wall>0 and user>0 and len(sha)==64 and n==unread[(cases+['show','outside']).index(case)]
        assert size>=0 and (size==0)==(case=='empty')
        assert answers.setdefault(case,call[3:])==call[3:]
        return wall,user
    for case in cases+['show','outside']:
        for arm in ('BA' if reverse else 'AB'):
            tag,k,c=next(it)
            assert [tag,k]==['pre',case]
            check(k,c,arm)
    blocks=[]
    for i in range(4):
        start=(3*i+4*int(reverse))%len(cases)
        for case in cases[start:]+cases[:start]:
            for kind in (['AA','AB'] if reverse^(i in (0,3)) else ['AB','AA']):
                tag,num,k,g,order,calls=next(it)
                assert (tag,num,k,g,order,len(calls))==('quartet',i,case,kind,('BAAB' if reverse^(i%2) else 'ABBA'),4)
                v=[check(k,row,g[pos=='B']) for pos,row in zip(order,calls)]
                means=[[sum(d[m] for p,d in zip(order,v) if p==a)/2e6 for a in 'AB'] for m in [0,1]]
                blocks.append([case,kind,label,order,*means])
    assert next(it)==['done',label] and next(it,None) is None
    return (env[2:],answers),blocks
if __name__=='__main__':
    assert __debug__ and len(sys.argv)==3
    (env,a),(other,b)=[read(Path(path),bool(i)) for i,path in enumerate(sys.argv[1:])]
    assert env==other
    print(env[0][:3])
    print('Case, output bytes, metric, A B ms, median paired ms saved, change %, range, worst A/A abs %, a/ABBA a/BAAB b/ABBA b/BAAB, wins')
    for case in cases:
        for idx,metric in enumerate(('wall','cpu')):
            controls=[]
            pairs=[]
            for k,kind,label,order,*data in a+b:
                if k!=case:continue
                x,y=data[idx]
                pct=100*(1-y/x)
                if kind=='AA':controls.append(abs(pct))
                else:pairs.append([label,order,x,y,pct])
            pcts=[v[-1] for v in pairs]
            assert len(controls)==len(pcts)==8
            splits=[median(v[-1] for v in pairs if v[0]==g and v[1]==o) for g in ['run01a','run01b'] for o in ['ABBA','BAAB']]
            values=[median(v[2] for v in pairs),median(v[3] for v in pairs),median(v[2]-v[3] for v in pairs),median(pcts),min(pcts),max(pcts),max(controls),*splits]
            wins=sum(x>0 for x in pcts)
            ok=wins>=7 and min(splits)>max(5,*controls)
            print(case,env[1][case][0],metric,*(f'{v:.3f}' for v in values),wins,'descriptive' if idx else 'pass' if ok else 'unclear')
