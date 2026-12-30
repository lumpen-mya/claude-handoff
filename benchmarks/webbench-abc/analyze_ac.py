"""python3 analyze_ac.py <rows.jsonl>... : a two-arm run (BENCH_ARMS=AC): checks, totals and savings C vs. A by project with bootstrap 95% CI."""
import collections,json,random,sys
rows=[json.loads(l) for f in sys.argv[1:] for l in open(f) if l.strip()]; rows=[r for r in rows if r['arm'] in 'AC']
P=['draw','svg','tailwind','dom','react','form','styled-components','pull-loading']; K=('input','cache_write','cache_read','output')
R={(r['project'],r['arm'],r['request']):r for r in rows}; assert len(R)==len(rows)==320 and {p for p,_,_ in R}==set(P),len(rows)
print('errors',[r['error'] for r in rows if r['error']],'ungraded',sum(r['passed'] is None for r in rows),'source',collections.Counter(r['source'] for r in rows),'denied',{len(r['denied']) for r in rows if r['arm']=='C'},'restores',sum(r.get('restores') or 0 for r in rows),'redone',sum(r['redone'] for r in rows),'blocked',sum(r['blocked'] for r in rows),'outside',sum(r['outside'] for r in rows),'max context',{a:max(r['context'] or 0 for r in rows if r['arm']==a) for a in 'AC'})
print('own sum of the session records differs by at most $%.3f per request'%max(abs(r['record']['cost']-r['cost']) for r in rows))
S={(p,a):(sum(sum(R[p,a,n][k] for k in K) for n in range(1,21)),sum(R[p,a,n]['cost'] for n in range(1,21)),sum(bool(R[p,a,n]['passed']) for n in range(1,21)),sum(R[p,a,n]['turns'] or 0 for n in range(1,21))) for p in P for a in 'AC'}
for p in P: A,C=S[p,'A'],S[p,'C']; print(f'{p:18} tokens {A[0]:>8} {C[0]:>8} {100-100*C[0]/A[0]:5.1f}%  cost {A[1]:.3f} {C[1]:.3f} {100-100*C[1]/A[1]:5.1f}%  passed {A[2]} {C[2]}  turns {A[3]} {C[3]}')
for a in 'AC': print(a,{k:sum(r[k] for r in rows if r['arm']==a) for k in K},'total',sum(S[p,a][0] for p in P),'cost %.3f'%sum(S[p,a][1] for p in P),'passed',sum(S[p,a][2] for p in P),'passed_all',sum(bool(r['grade'].get('all')) for r in rows if r['arm']==a),'turns',sum(S[p,a][3] for p in P))
rnd=random.Random(1)
for n,i in (('tokens',0),('cost',1)):
    tot=lambda s:1-sum(S[p,'C'][i] for p in s)/sum(S[p,'A'][i] for p in s); mean=lambda s:sum(1-S[p,'C'][i]/S[p,'A'][i] for p in s)/len(s)
    for m,g in (('total',tot),('mean of projects',mean)):
        b=sorted(g([rnd.choice(P) for _ in P]) for _ in range(10000)); print(f'{n} saved, {m}: {100*g(P):.1f}% ({100*b[250]:.0f} to {100*b[9750]:.0f})')
