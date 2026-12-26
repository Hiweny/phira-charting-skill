"""修复旧版 chart_builder 生成的 Tap/Flick 零拍 endTime。

用法：python3 tools/fix_note_endtime.py <工程目录或 chart.json> [--write]
默认只报告；--write 才修改 chart.json。不会改社区样本，除非你显式传入其路径。
"""
import argparse, json, os

def bt(v): return v[0]+v[1]/max(1,v[2])

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('path'); ap.add_argument('--write',action='store_true'); args=ap.parse_args()
    path=args.path
    if os.path.isdir(path): path=os.path.join(path,'chart.json')
    chart=json.load(open(path,encoding='utf-8')); fixed=0
    for line in chart.get('judgeLineList',[]):
        if not isinstance(line,dict): continue
        for note in line.get('notes',[]):
            if note.get('type') in (1,3) and bt(note.get('endTime',[0,0,1]))==0 and bt(note.get('startTime',[0,0,1]))>0:
                fixed+=1
                if args.write: note['endTime']=list(note['startTime'])
    print(f'{path}: {fixed} 个 Tap/Flick '+('已修复' if args.write else '待修复（加 --write 执行）'))
    if args.write and fixed:
        json.dump(chart,open(path,'w',encoding='utf-8'),ensure_ascii=False)
if __name__=='__main__': main()
