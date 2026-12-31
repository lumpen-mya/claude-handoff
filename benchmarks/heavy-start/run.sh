# One pair: the published 0.7.6 (c$REP) and the same with this checkout's auto-compact.py (d$REP), side by side on one machine.
# REP=1 bash run.sh    needs a signed-in Claude Code and about $20; results in ~/big/bench/big-[cd]$REP.jsonl
set -eo pipefail
HERE=$(cd "$(dirname "$0")" && pwd); W=$HERE; export BENCH_REPO=${BENCH_REPO:-$HERE/../..} BENCH_DIR=${BENCH_DIR:-$HOME/big/bench}
export BENCH_ARMS=C
python3 $W/big.py setup
for r in c$REP d$REP; do
  export BENCH_REP=$r; H=$BENCH_DIR/homes-$r/C
  [ -d $H ] || python3 $W/big.py homes | grep -i "save-my-tokens" | cut -c1-200
  python3 $W/pad.py 25000 68000 $H; mv $H/CLAUDE.md $H/.claude/CLAUDE.md
done
P=$(echo $H/.claude/plugins/cache/*/save-my-tokens/0.7.6/skills/save-my-tokens/scripts/auto-compact.py)
cp $BENCH_REPO/plugins/save-my-tokens/skills/save-my-tokens/scripts/auto-compact.py "$P"
grep -c "def late" $BENCH_DIR/homes-*$REP/C/.claude/plugins/cache/*/save-my-tokens/0.7.6/skills/save-my-tokens/scripts/auto-compact.py || true
BENCH_REP=c$REP python3 $W/big.py probe & A=$!; BENCH_REP=d$REP python3 $W/big.py probe; wait $A
for r in c$REP d$REP; do BENCH_REP=$r python3 -u $W/big.py run $r 25 2>&1 | sed "s/^/$r /" & done; wait
for r in c$REP d$REP; do python3 - $BENCH_DIR/homes-$r/C $r <<'PY'
import glob,json,sys
for f in glob.glob(sys.argv[1]+'/.claude/projects/*/*.jsonl'):
    last=None; prev=0; out=[]; b=0
    for l in open(f):
        d=json.loads(l)
        if d.get('subtype')=='compact_boundary': b=prev
        u=(d.get('message') or {}).get('usage') or {}
        n=sum(u.get(k) or 0 for k in('input_tokens','cache_read_input_tokens','cache_creation_input_tokens'))
        if d.get('type')=='assistant' and not d.get('isSidechain') and n:
            if b: out.append((b,n,u.get('cache_read_input_tokens'))); b=0
            prev=n
    print('LAND',sys.argv[2],f[-12:],out,'end',prev)
PY
done
