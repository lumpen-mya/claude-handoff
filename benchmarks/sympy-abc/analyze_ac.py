"""python3 analyze_ac.py <rows.jsonl>... : a two-arm run (BENCH_ARMS=AC): checks, totals and paired savings C vs. A with bootstrap 95% CI."""
import json,os,random,sys
fs=sys.argv[1:]
rows=[json.loads(l) for f in fs for l in open(f) if l.strip()]
rows=[r for r in rows if r['error']!='limit' and (r.get('output') or r['error']=='timeout')]
R={(r['task'],r['arm']):r for r in rows}; assert len(R)==len(rows),'duplicate rows'
want=[l.strip() for l in open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'results','main_tasks.txt')) if l.strip()]
T=[t for t in want if all((t,a) in R and R[t,a].get('output') for a in 'AC')]
print('tasks',len(want),'complete',len(T),'missing',[t for t in want if t not in T],'extra',sorted({t for t,_ in R}-set(want)))
print('errors',[(k,r['error']) for k,r in R.items() if not r['ok']],'denied',sorted({len(r['denied']) for r in rows if r['arm']=='C'}))
K=('input','cache_write','cache_read','output'); tok=lambda r:sum(r[k] for k in K)
for a in 'AC': print(a,{k:sum(R[t,a][k] for t in T) for k in K},'total',sum(tok(R[t,a]) for t in T),'cost %.3f'%sum(R[t,a]['cost'] for t in T),'solved',sum(R[t,a]['grade']['resolved'] for t in T),'turns',sum(R[t,a]['turns'] for t in T),'minutes %.1f'%(sum(R[t,a]['secs'] for t in T)/60))
rnd=random.Random(1)
for n,f in (('tokens',tok),('cost',lambda r:r['cost'])):
    tot=lambda s:1-sum(f(R[t,'C']) for t in s)/sum(f(R[t,'A']) for t in s); mean=lambda s:sum(1-f(R[t,'C'])/f(R[t,'A']) for t in s)/len(s)
    for m,g in (('total',tot),('mean per task',mean)):
        b=sorted(g([rnd.choice(T) for _ in T]) for _ in range(10000)); print(f'{n} saved, {m}: {100*g(T):.1f}% ({100*b[250]:.0f} to {100*b[9750]:.0f})')
print('only C',[t for t in T if R[t,'C']['grade']['resolved']>R[t,'A']['grade']['resolved']],'only A',[t for t in T if R[t,'C']['grade']['resolved']<R[t,'A']['grade']['resolved']])
