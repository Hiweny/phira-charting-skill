"""Love Faces / Blinding Lights 共用的谱型工具。

从社区 10 谱体检里提炼的两条硬约束：
1. 音符落离散 lane（±368 / ±184 / 0），不做连续正弦；
2. 0.6 拍内相邻音符的横向距离必须在 184–368px（太近=撞键，太远=大跳）。
"""

LANES = [-368, -184, 0, 184, 368]


def lane(index):
    return LANES[index % len(LANES)]


def beat_of(note):
    whole, num, den = note["startTime"]
    return whole + num / den


def smooth_jumps(chart):
    for line in chart.lines:
        notes = sorted(line.notes, key=lambda n: (beat_of(n), n["positionX"]))
        kept = []
        seen = set()
        for note in notes:
            beat = beat_of(note)
            key = (round(beat, 4), note["positionX"], note["type"])
            if key in seen:
                continue
            seen.add(key)
            recent = [k for k in kept if beat - k[0] <= 0.6]
            x = note["positionX"]
            if recent and any(abs(x - k[1]) > 368 or abs(x - k[1]) < 184 for k in recent):
                allowed = [c for c in LANES if all(184 <= abs(c - k[1]) <= 368 for k in recent)]
                if allowed:
                    x = min(allowed, key=lambda c: (abs(c - x), abs(c - recent[-1][1])))
            note["positionX"] = int(x)
            kept.append((beat, note["positionX"], note))
        line.notes[:] = [k[2] for k in kept]
    return chart


def frange(start, stop, step):
    value = start
    while value < stop - 1e-9:
        yield round(value, 4)
        value += step