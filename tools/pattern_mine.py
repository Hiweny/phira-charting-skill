"""从谱面反推"手感"：键型母题、跳位、同键连打、双押与左右手负载。

用法：python3 tools/pattern_mine.py <谱面目录或chart.json> [...]
只读分析，输出 Markdown 到 stdout。可用来比较社区谱与自制谱，而不是只看 NPS。
"""
import json, os, sys, collections, math

def beat(v): return v[0]+v[1]/v[2]

def load(path):
    if os.path.isdir(path):
        path=os.path.join(path,'chart.json') if os.path.exists(os.path.join(path,'chart.json')) else os.path.join(path,next(f for f in os.listdir(path) if f.endswith('.json') and f not in ('extra.json','analysis.json')))
    return json.load(open(path,encoding='utf-8'))

def analyze(path):
    c=load(path); rows=[]
    for li,l in enumerate(c.get('judgeLineList',[])):
        if not isinstance(l,dict): continue
        notes=sorted((n for n in l.get('notes',[]) if not n.get('isFake')),key=lambda n:beat(n['startTime']))
        for n in notes: rows.append((beat(n['startTime']),float(n.get('positionX',0)),int(n.get('type',1)),li,n))
    rows.sort(key=lambda r:(r[0],r[3],r[1]))
    types=collections.Counter(r[2] for r in rows)
    times=collections.Counter(round(r[0],4) for r in rows)
    chords=collections.Counter(times.values())
    jumps=collections.Counter(); same=0; pairs=0; left=right=center=0; altern=0
    xs=[]
    byline=collections.defaultdict(list)
    for r in rows: byline[r[3]].append(r)
    for li,seq in byline.items():
        for a,b in zip(seq,seq[1:]):
            dt=b[0]-a[0]; dx=abs(b[1]-a[1])
            if dt<=1e-5: continue
            pairs+=1
            bucket='fast' if dt<=0.25+1e-5 else ('mid' if dt<=0.5+1e-5 else 'slow')
            if dx<1: same+=1
            elif dx<=184: jumps[bucket+':small']+=1
            elif dx<=368: jumps[bucket+':medium']+=1
            else: jumps[bucket+':large']+=1
            if a[1]*b[1]<0: altern+=1
    for r in rows:
        if r[1]<-50: left+=1
        elif r[1]>50: right+=1
        else: center+=1
    # 只看主音符线的 8 连键序列，找重复母题
    motifs=collections.Counter()
    for li,seq in byline.items():
        if len(seq)<40: continue
        lanes=[int(round(r[1]/184)) for r in seq]
        for i in range(len(lanes)-7): motifs[tuple(lanes[i:i+8])]+=1
    duration=max((r[0] for r in rows),default=0)
    return {
      'path':path,'notes':len(rows),'lines_with_notes':len(byline),'types':types,
      'chords':chords,'jumps':jumps,'same_lane':same,'transitions':pairs,
      'hand':(left,center,right),'cross_side':altern,'motifs':motifs.most_common(5),
      'nps':round(len(rows)/max(1,float(c.get('META',{}).get('duration') or duration*0.5)),2),
    }

def fmt(a):
    pct=lambda n:round(100*n/max(1,a['transitions']),1)
    l,c,r=a['hand']; total=max(1,a['notes'])
    out=[f"### {a['path']}",f"- notes {a['notes']}；有音符线 {a['lines_with_notes']}；类型 {dict(a['types'])}",
         f"- 同刻音符数分布 {dict(a['chords'])}；同键续打 {a['same_lane']} ({pct(a['same_lane'])}%)",
         f"- 跳位 {dict(a['jumps'])}；跨左右侧 {a['cross_side']} ({pct(a['cross_side'])}%)",
         f"- 左/中/右负载 {l}/{c}/{r} = {round(l/total*100,1)}%/{round(c/total*100,1)}%/{round(r/total*100,1)}%",
         "- 高频 8 连键母题："+('; '.join(f"{list(m)}×{n}" for m,n in a['motifs'][:3]) or '无')]
    return '\n'.join(out)

if __name__=='__main__':
    for p in sys.argv[1:]: print(fmt(analyze(p)),'\n')
