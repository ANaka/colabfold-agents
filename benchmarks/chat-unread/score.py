"""Replay the local unread query timing logs. Times on disk are integer nanoseconds."""
import json,sys
from pathlib import Path
from statistics import median as med

def replay(path):
    rows=iter(map(json.loads,Path(path).read_text().splitlines()))
    env=next(rows)
    assert env[0]=='env' and len(env)==8 and type(env[-1]) is bool
    rev=env[-1]
    print(Path(path).name,*env[1:5])
    for n in ([8000,1000] if rev else [1000,8000]):
        setup={}
        for a in ('DCAB' if rev else 'BACD'):
            item=next(rows)
            assert item[:3]==['setup',n,a] and 0<item[3]
            setup[a]=item[3]/1e6
            if a=='B': growth=item[5]-item[4]
        print(n,'rows, first indexed connect %.3f ms, median unindexed %.3f ms, growth %d bytes' %
              (setup['B'],med(setup[a] for a in 'ACD'),growth))
        print('method      A µs       B µs      A/A orders %        A/B orders %    paired %    wins    min %     max %')
        for mode in ['idle','status','peek','delivery']:
            summaries=[]
            for r in range(8):
                order='BAAB' if (r%2)^rev else 'ABBA'
                first=(r//2%2)^rev
                for c in (first,1-first):
                    row=next(rows)
                    arms=order if c else order.translate(str.maketrans('AB','CD'))
                    assert row[:-1]==['sample',n,mode,r,c,arms]
                    values=row[-1]
                    assert len(values)==4 and all(type(x) is int and 0<x<10**10 for x in values)
                    a,b=[sum(x for arm,x in zip(order,values) if arm==label)/2000 for label in 'AB']
                    summaries.append((c,order,100*(1-b/a),a,b))
            assert next(rows)==['checked',n,mode,17 if mode=='delivery' else 1]
            controls,changes=([med(x for c,o,x,*_ in summaries if c==arm and o==order) for order in ('ABBA','BAAB')] for arm in (0,1))
            gains=[x for c,o,x,*_ in summaries if c]
            a,b=[med(s[i] for s in summaries if s[0]) for i in [3,4]]
            if mode=='idle':assert min(changes)>max(30,*map(abs,controls))
            print(f'{mode:<9} {a:8.2f}   {b:8.2f}    {controls[0]:+7.2f} {controls[1]:+7.2f}    '
                  f'{changes[0]:+7.2f} {changes[1]:+7.2f}    {med(gains):+7.2f}    {sum(x>0 for x in gains):2}/8   '
                  f'{min(gains):+7.2f}   {max(gains):+7.2f}')
    assert next(rows)==['verified',512] and next(rows,None) is None
if __name__=='__main__':
    if not __debug__: raise RuntimeError('Run with assertions enabled')
    for p in sys.argv[1:]:replay(p)
