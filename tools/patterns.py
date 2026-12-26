"""可复用的键型母题：把段落写成乐句，而不是全曲同一个 lane(i)。

坐标使用五条离散 lane：[-368, -184, 0, 184, 368]。
每个母题接收"局部拍序号 + 段落拍位置"，返回一个或多个 x。
"""

LANES = [-368, -184, 0, 184, 368]

MOTIFS = {
    # 单手楼梯：上行后下行，适合清晰的歌词句
    "stair": [0, 1, 2, 3, 4, 3, 2, 1],
    # 双手拉锯：左右交替，中间只作过渡
    "pingpong": [0, 4, 1, 3, 0, 4, 2, 4],
    # 折线：中-侧-中-反侧，视觉轨迹明确
    "zigzag": [2, 0, 1, 4, 2, 3, 1, 0],
    # 锚点：同一侧重复后跳到另一侧，形成节奏重音
    "anchor": [0, 0, 1, 0, 4, 4, 3, 4],
    # 向内收拢 / 向外展开
    "breathe": [0, 4, 1, 3, 2, 2, 3, 1],
    # 小幅摆动，适合高密度连打，避免全屏乱跳
    "stream": [1, 2, 3, 2, 1, 0, 1, 2],
}


def motif_x(name, step_index, phrase=0, mirror=False):
    seq = MOTIFS.get(name, MOTIFS["stair"])
    index = seq[(step_index + phrase * 2) % len(seq)]
    if mirror:
        index = 4 - index
    return LANES[index]


def section_motif(section_index, energy="mid"):
    if energy == "high":
        return ["stream", "pingpong", "anchor", "zigzag"][section_index % 4]
    if energy == "low":
        return ["anchor", "breathe", "stair"][section_index % 3]
    return ["stair", "zigzag", "breathe", "anchor"][section_index % 4]


def dedupe_and_limit_jumps(chart, max_fast_jump=368, fast_beats=0.5):
    """只修不可玩的大跳，不强迫每个音符都换 lane。

    旧的 smooth_jumps 会把同 lane 连打也强行挪走，破坏锚点与交互母题。
    这里保留重复键、允许 184px 小跳，只限制短时间内的 >368px 大跳。
    """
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
            if kept:
                prev_beat, prev_x = kept[-1]
                dt = beat - prev_beat
                dx = note["positionX"] - prev_x
                if 0 < dt < fast_beats and abs(dx) > max_fast_jump:
                    candidates = [x for x in LANES if abs(x - prev_x) <= max_fast_jump]
                    same_time = [n["positionX"] for n in line.notes if abs(beat_of(n) - beat) < 1e-5]
                    candidates = [x for x in candidates if x not in same_time] or candidates
                    note["positionX"] = min(candidates, key=lambda x: abs(x - note["positionX"]))
            kept.append((beat, note["positionX"]))
        line.notes[:] = notes


def beat_of(note):
    whole, num, den = note["startTime"]
    return whole + num / den
