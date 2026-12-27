#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
chart_builder.py — Phira / RPE 谱面构建库

设计目标：
    让调用者永远不需要手写 JSON 字段，从而绕开 90% 的格式错误。

核心保证：
    * beat 三元组永远是整数（自动 Fraction 转换）
    * 每个 note 都带 endTime / positionX 等 11 个白名单字段
    * eventLayers 每层都是完整的 5 事件数组
    * control 字段永远是数组

用法：
    from chart_builder import Chart, bt

    c = Chart(bpm=128, song="song.mp3", name="曲名", charter="谱师")
    line = c.add_line("Main", group=0)
    line.add_note(1, bt(4), x=0)
    line.add_note(2, bt(4.5), bt(6), x=-200)
    line.movex([(bt(0), 0), (bt(4), 120)])
    line.speed([(bt(0), 10.0)])
    c.save("chart.json")
    c.save_info("info.yml")
    c.save_extra("extra.json")
"""

from __future__ import annotations

import json
import math
import os
from fractions import Fraction
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence, Tuple

__all__ = [
    "bt",
    "note",
    "event",
    "anim",
    "Line",
    "Chart",
    "oscillation_events",
    "damped_shake_events",
    "bake_curve",
    "parse_bt",
]

MAX_DEN = 64  # 最大细分分母（1/64 拍）
# 常用音乐网格：吸附到这个集合，避免出现 53/57 这种"算得准但没法看"的分母
MUSICAL_DENS = (1, 2, 3, 4, 6, 8, 12, 16, 24, 32, 48, 64)


# --------------------------------------------------------------------------
# 时间系统
# --------------------------------------------------------------------------
def bt(*args: Any) -> List[int]:
    """把拍值转成 RPE 的 beat 三元组 [whole, numerator, denominator]。

    支持两种调用：
        bt(3.5)          -> [3, 1, 2]
        bt(4)            -> [4, 0, 1]
        bt(3, 1, 2)      -> [3, 1, 2]

    全部输出整数；小数用 Fraction 精确转换，绝不产生浮点。
    """
    if len(args) == 1:
        return _bt_from_number(args[0])
    if len(args) == 2:
        whole, num = args
        den = 1
    elif len(args) == 3:
        whole, num, den = args
    else:
        raise TypeError("bt() 接受 1~3 个参数")

    whole, num, den = int(whole), int(num), int(den)
    if den == 0:
        raise ValueError(
            "分母必须 ≥ 1：整数拍请写 bt(4)（得到 [4,0,1]），不能写 [4,0,0]"
        )
    # 规范化：[3, 2, 2] -> [4, 0, 1]
    f = Fraction(whole * den + num, den)
    w = int(f)
    n = f.numerator - w * f.denominator
    d = f.denominator
    return [w, n if n else 0, d]


def _bt_from_number(value: Any) -> List[int]:
    if isinstance(value, (list, tuple)):
        return bt(*value)
    f = Fraction(value if isinstance(value, (int, Fraction)) else float(value))
    # 先尝试精确/有界表示，再吸附到常用音乐网格（1/2 1/3 1/4 ... 1/64）
    # 注意：不在网格上的分母（如 57、61）一律不采用——那只是"算得准"，并不好读
    approx = f.limit_denominator(MAX_DEN)
    if approx.denominator in MUSICAL_DENS:
        f = approx
    else:
        best, best_err = None, None
        for d in MUSICAL_DENS:
            cand = Fraction(round(f * d), d)
            err = abs(f - cand)
            if best is None or err < best_err - 1e-12:
                best, best_err = cand, err
        f = best
    w = int(f)
    n = f.numerator - w * f.denominator
    d = f.denominator
    return [w, n if n else 0, d]


def parse_bt(triplet: Sequence[int]) -> float:
    """三元组 -> 拍值（float），仅用于计算/校验。"""
    if len(triplet) != 3:
        raise ValueError(f"beat 三元组必须 3 个元素，得到 {triplet}")
    w, n, d = (int(x) for x in triplet)
    if d == 0:
        raise ValueError(
            f"非法三元组 {triplet}：分母为 0（整数拍应写 [bar, 0, 1]）"
        )
    return w + n / d


def beat_to_seconds(beat: float, bpm_list: Sequence[Tuple[float, float]]) -> float:
    """按 BPM 分段累加，把拍值转秒。bpm_list = [(start_beat, bpm), ...]"""
    bpm_list = sorted(bpm_list)
    total = 0.0
    for i, (start, bpm) in enumerate(bpm_list):
        nxt = bpm_list[i + 1][0] if i + 1 < len(bpm_list) else float("inf")
        if beat <= start:
            break
        span = min(beat, nxt) - start
        total += span * 60.0 / bpm
        if beat <= nxt:
            return total
    return total


# --------------------------------------------------------------------------
# 音符
# --------------------------------------------------------------------------
_TYPE_NAMES = {1: "Tap", 2: "Hold", 3: "Flick", 4: "Drag"}


def note(
    note_type: int,
    start: Any,
    end: Any = None,
    x: Any = 0,
    speed: float = 1.0,
    above: int = 1,
    is_fake: int = 0,
    alpha: int = 255,
    size: float = 1.0,
    visible_time: float = 999999.0,
    y_offset: Any = 0,
) -> Dict[str, Any]:
    """构造一个 Phira note。

    note_type: 1=Tap 2=Hold 3=Flick 4=Drag
    未传 end 时，endTime 与 startTime 相同。Tap/Flick 也必须有真实 endTime；
    写成 [0,0,1] 会导致编辑器自动播放计数但音符贴图不渲染。
    """
    if note_type not in _TYPE_NAMES:
        raise ValueError(f"note type 必须是 1~4，得到 {note_type}")

    n = {
        "type": int(note_type),
        "startTime": bt(start),
        "endTime": bt(end) if end is not None else bt(start),
        "positionX": _as_int(x),
        "speed": float(speed),
        "above": int(above),
        "isFake": int(is_fake),
        "alpha": max(0, min(255, int(alpha))),
        "size": float(size),
        "visibleTime": float(visible_time),
        "yOffset": _as_number(y_offset),
    }
    if note_type in (2, 4) and parse_bt(n["endTime"]) < parse_bt(n["startTime"]):
        raise ValueError(f"Hold/Drag 的 endTime 早于 startTime: {n}")
    return n


def _as_int(v: Any) -> int:
    if isinstance(v, (list, tuple)):
        raise TypeError("这里需要数字，不是三元组")
    return int(round(float(v)))


def _as_number(v: Any):
    f = float(v)
    return int(f) if f.is_integer() else f


# --------------------------------------------------------------------------
# 事件
# --------------------------------------------------------------------------
def event(start: Any, end: Any, start_value: float, end_value: float,
          easing: int = 1, linkgroup: int = 0) -> Dict[str, Any]:
    """构造一个标准事件（10 字段全齐）。"""
    return {
        "startTime": bt(start),
        "endTime": bt(end),
        "start": _event_value(start_value),
        "end": _event_value(end_value),
        "easingType": int(easing),
        "easingLeft": 0.0,
        "easingRight": 1.0,
        "bezier": 0,
        "bezierPoints": [0.0, 0.0, 0.0, 0.0],
        "linkgroup": int(linkgroup),
    }


def _event_value(v: Any):
    if isinstance(v, (list, tuple)):
        return [float(x) for x in v]
    f = float(v)
    return int(f) if f.is_integer() else f


def anim(start: Any, end: Any, start_value: float, end_value: float,
         easing: int = 1) -> Dict[str, Any]:
    """extra.json 的动画变量（无 linkgroup / bezier 字段）。"""
    return {
        "startTime": bt(start),
        "endTime": bt(end),
        "start": _event_value(start_value),
        "end": _event_value(end_value),
        "easingType": int(easing),
    }


# --------------------------------------------------------------------------
# 编舞工具
# --------------------------------------------------------------------------
def oscillation_events(start: float, end: float, period: float = 2.0,
                       amp: float = 10.0, step: float = 0.125) -> List[Tuple[Any, float]]:
    """正弦振荡关键帧：返回 [(bt, value), ...]，配合 line.movex() 使用。

    step=0.125 即 1/8 拍。
    """
    out: List[Tuple[Any, float]] = []
    b = start
    while b < end:
        v = amp * math.sin(2 * math.pi * (b - start) / period)
        out.append((bt(b), v))
        b += step
    return out


def damped_shake_events(start: float, amp: float = 5.0, k: float = 0.35,
                        step: float = 0.125, min_amp: float = 0.02):
    """阻尼振荡：模拟"被敲击后抖动 → 静止"。返回 [(bt, value), ...]"""
    out = []
    b, i = start, 0
    while amp * math.exp(-k * i) > min_amp:
        a = amp * math.exp(-k * i)
        out.append((bt(b), a))
        out.append((bt(b + step / 2), -a))
        b += step
        i += 1
    out.append((bt(b), 0.0))
    return out


def bake_curve(fn: Callable[[float], float], start: float, end: float,
               bpm: float = 120.0, fps: float = 16.0) -> List[Tuple[Any, float]]:
    """把函数式动画烘焙成关键帧：返回 [(bt, value), ...]。

    用途：花瓣飘落、粒子流、流光扫过——这些"看起来连续"的运动没必要手 K，
    按 16 fps 采样后观感已经连贯，成本却低一个数量级。

        petals = bake_curve(lambda b: 40 * math.sin(b * 0.8), 0, 64, bpm=95, fps=16)
        line.movex(petals)
    """
    if fps <= 0:
        raise ValueError("fps 必须大于 0")
    step = bpm / 60.0 / fps          # 每帧占多少拍
    out: List[Tuple[Any, float]] = []
    b = start
    n = int(math.floor((end - start) / step)) + 1
    for i in range(n):
        b = start + i * step
        out.append((bt(b), fn(b)))
    return out


def _points_to_events(points: Iterable[Any], easing: int) -> List[Dict[str, Any]]:
    """[(bt, value), ...] -> 一串首尾相接的线性事件。"""
    pts = list(points)
    evs = []
    for i in range(len(pts) - 1):
        t0, v0 = pts[i]
        t1, v1 = pts[i + 1]
        if parse_bt(t0) == parse_bt(t1):
            continue
        evs.append(event(t0, t1, v0, v1, easing=easing))
    return evs


# --------------------------------------------------------------------------
# 判定线
# --------------------------------------------------------------------------
class Line:
    """一条判定线。"""

    def __init__(self, name: str, group: int = 0, father: int = -1,
                 texture: str = "line.png", z_order: int = 0,
                 anchor: Tuple[float, float] = (0.5, 0.5),
                 bpm_factor: float = 1.0):
        self.name = name
        self.group = int(group)
        self.father = int(father)
        self.texture = texture
        self.z_order = int(z_order)
        self.anchor = [float(anchor[0]), float(anchor[1])]
        self.bpm_factor = float(bpm_factor)
        self.notes: List[Dict[str, Any]] = []
        self.extended: Dict[str, Any] = {}
        self.extra_layers: List[Dict[str, Any]] = []  # 第 2..n 个 eventLayer（原样透传）
        self.extra_events: Dict[str, Any] = {}  # 主层里除五大事件外的其它事件（文字/光圈/GIF…）
        self.extra_line_fields: Dict[str, Any] = {}  # 复现时透传控制曲线/原始 numOfNotes 等元数据
        self.omit_line_fields: set = set()  # 原谱缺省字段在复现时也保持缺省
        self.is_gif = False
        self.is_cover = 0
        self.default_end: Any = 3600  # 单点事件的默认结束时间（拍）

        self._alpha: List[Dict[str, Any]] = []
        self._movex: List[Dict[str, Any]] = []
        self._movey: List[Dict[str, Any]] = []
        self._rotate: List[Dict[str, Any]] = []
        self._speed: List[Dict[str, Any]] = []

    # ---- note ----
    def add_note(self, note_type: int, start: Any, end: Any = None, x: Any = 0,
                 **kw) -> Dict[str, Any]:
        n = note(note_type, start, end, x, **kw)
        self.notes.append(n)
        return n

    def tap(self, start, x=0, **kw):
        return self.add_note(1, start, None, x, **kw)

    def hold(self, start, end, x=0, **kw):
        return self.add_note(2, start, end, x, **kw)

    def flick(self, start, x=0, **kw):
        return self.add_note(3, start, None, x, **kw)

    def drag(self, start, end, x=0, **kw):
        return self.add_note(4, start, end, x, **kw)

    # ---- 事件 ----
    def _append(self, bucket: List[Dict[str, Any]], events: Iterable) -> None:
        bucket.extend(events)

    def alpha(self, events: Iterable) -> "Line":
        self._alpha.extend(_normalize_events(events, alpha=True, default_end=self.default_end))
        return self

    def movex(self, events: Iterable) -> "Line":
        self._movex.extend(_normalize_events(events, default_end=self.default_end))
        return self

    def movey(self, events: Iterable) -> "Line":
        self._movey.extend(_normalize_events(events, default_end=self.default_end))
        return self

    def rotate(self, events: Iterable) -> "Line":
        self._rotate.extend(_normalize_events(events, default_end=self.default_end))
        return self

    def speed(self, events: Iterable) -> "Line":
        self._speed.extend(_normalize_events(events, default_end=self.default_end))
        return self

    # ---- 扩展 ----
    @staticmethod
    def _text_event(start, end, from_text: str, to_text: str, easing: int) -> Dict[str, Any]:
        return {
            "startTime": bt(start),
            "endTime": bt(end),
            "start": str(from_text),
            "end": str(to_text),
            "easingType": int(easing),
            "easingLeft": 0.0,
            "easingRight": 1.0,
            "bezier": 0,
            "bezierPoints": [0.0, 0.0, 0.0, 0.0],
            "linkgroup": 0,
        }

    def add_text(self, start, end, text: str, from_text: str = "",
                 easing: int = 1) -> "Line":
        """文字事件。`from_text` 留空 = 打字机（逐字显现）。

        注意两条硬规则（见 docs/01-format/06-line-kinds-and-effects.md）：
        1. 只有 `Texture` 为 `line.png`（或其它非贴图占位）时文字才渲染；
           任何真实贴图都会让 textEvents 失效。
        2. 同一条线若同时有 `paintEvents`，paint 优先，文字被吞掉。
        """
        self.extended.setdefault("textEvents", []).append(
            self._text_event(start, end, from_text, text, easing))
        return self

    def typewriter(self, start, end, text: str, easing: int = 1) -> "Line":
        """打字机：从空串渐变到 text（逐字显现）。"""
        return self.add_text(start, end, text, from_text="", easing=easing)

    def add_paint(self, start, end, radius_from: float,
                  radius_to: Optional[float] = None, easing: int = 1) -> "Line":
        """光圈事件（Paint 线专用）：像素半径，`<=0` 表示关闭。

        `radius_to` 留空则恒定；给出 `0 → 1200` 就是一次 iris 开屏。
        线与 `line.png` + paintEvents 组合时，整屏被一个圆形填满/收束，
        是零贴图做 iris 转场的方式。
        """
        r1 = radius_from if radius_to is None else radius_to
        self.extended.setdefault("paintEvents", []).append({
            "startTime": bt(start),
            "endTime": bt(end),
            "start": float(radius_from),
            "end": float(r1),
            "easingType": int(easing),
            "easingLeft": 0.0,
            "easingRight": 1.0,
            "bezier": 0,
            "bezierPoints": [0.0, 0.0, 0.0, 0.0],
            "linkgroup": 0,
        })
        return self

    def add_gif(self, start, end, progress_from: float, progress_to: float,
                easing: int = 1) -> "Line":
        """GIF 播放进度事件（0~1，按帧序列定位，不是播放速度）。"""
        self.is_gif = True
        self.extended.setdefault("gifEvents", []).append({
            "startTime": bt(start),
            "endTime": bt(end),
            "start": float(progress_from),
            "end": float(progress_to),
            "easingType": int(easing),
            "linkgroup": 0,
        })
        return self

    def scale(self, x: float = 1.0, y: float = 1.0, start=0, end=None) -> "Line":
        """固定纹理缩放（整首歌恒定的 scaleX/scaleY）。

        注意：startTime 与 endTime 相同的事件会被渲染器忽略，
        线会退回默认长度（4000 宽，贯穿整屏）。社区谱的 scaleX 事件都是
        有时间跨度的，这里默认铺到全曲。
        """
        if end is None:
            end = max(float(self.default_end if isinstance(self.default_end, (int, float)) else 0), start + 1.0)
        self.extended.setdefault("scaleXEvents", []).append(event(start, end, x, x))
        self.extended.setdefault("scaleYEvents", []).append(event(start, end, y, y))
        return self

    # ---- 输出 ----
    def to_dict(self) -> Dict[str, Any]:
        # 兜底：线上一旦有真音符却没有 speedEvents，prpr 会按 speed≈1.0 解析，
        # 音符几乎不落、全黏在判定线上（真机表现为「整首歌看不到 note」）。
        speed_events = self._speed
        if not speed_events and any(not n.get("isFake") for n in self.notes):
            speed_events = [{
                "startTime": [0, 0, 1], "endTime": [0, 0, 1],
                "start": 10.0, "end": 10.0, "easingType": 1,
                "easingLeft": 0.0, "easingRight": 1.0,
                "bezier": 0, "bezierPoints": [0.0, 0.0, 0.0, 0.0], "linkgroup": 0,
            }]
            print("[WARN] 线 %r 有真音符但没有 speedEvents，已自动补 speed=10" % self.name)
        def _sorted(events):
            # 生成器经常先写 0 拍的初始化帧，再补 t0 之后的烘焙帧；RPE 要求事件按时间升序。
            return sorted(events, key=lambda e: (parse_bt(e["startTime"]), parse_bt(e["endTime"])))

        result = {
            "Group": self.group,
            "Name": self.name,
            "Texture": self.texture,
            "anchor": self.anchor,
            "bpmfactor": self.bpm_factor,
            "eventLayers": [{
                "alphaEvents": _sorted(self._alpha),
                "moveXEvents": _sorted(self._movex),
                "moveYEvents": _sorted(self._movey),
                "rotateEvents": _sorted(self._rotate),
                "speedEvents": _sorted(speed_events),
                **{k: (_sorted(v) if isinstance(v, list) and v and isinstance(v[0], dict)
                       and "startTime" in v[0] else v) for k, v in self.extra_events.items()},
            }, *self.extra_layers],
            "extended": self.extended,
            "father": self.father,
            "isCover": self.is_cover,
            "isGif": bool(self.is_gif),
            "notes": self.notes,
            "numOfNotes": len(self.notes),
            # 控制曲线不能留空数组：渲染器按曲线求值，空数组会得到 0，
            # 于是线宽/音符尺寸归零——表现就是"判定线在、note 永远看不见"。
            # 原版 RPE 与社区谱都写这两个端点，此处照抄。
            "posControl": _control("pos", 1.0),
            "sizeControl": _control("size", 1.0),
            "skewControl": _control("skew", 0.0),
            "yControl": _control("y", 1.0),
            "alphaControl": _control("alpha", 1.0),
            "zOrder": self.z_order,
        }
        result.update(self.extra_line_fields)
        for key in self.omit_line_fields:
            result.pop(key, None)
        return result


def _control(key, value):
    """RPE 控制曲线的标准两端点（0 → 9999999，常量值）。"""
    return [{"easing": 1, key: float(value), "x": 0.0},
            {"easing": 1, key: float(value), "x": 9999999.0}]


def _normalize_events(events: Iterable, alpha: bool = False,
                      default_end: Optional[Any] = None) -> List[Dict[str, Any]]:
    """接受多种写法：
        [(t0, v0), (t1, v1), ...]                 自动首尾相接
        [(t0, t1, v0, v1), ...]
        [{...完整事件...}, ...]
    """
    evs: List[Dict[str, Any]] = []
    items = list(events)
    if not items:
        return evs
    if isinstance(items[0], dict):
        evs = list(items)
        if alpha:
            for e in evs:
                e["start"] = int(round(float(e["start"])))
                e["end"] = int(round(float(e["end"])))
        return evs

    first = items[0]
    if isinstance(first, (list, tuple)) and len(first) == 2:
        pts = list(items)
        if len(pts) == 1:
            # 单点 = 从该时刻起保持恒定值（持续到 default_end）
            t0, v0 = pts[0]
            evs.append(event(t0, default_end if default_end is not None else t0, v0, v0))
        for i in range(len(pts) - 1):
            t0, v0 = pts[i]
            t1, v1 = pts[i + 1]
            if parse_bt(bt(t0)) == parse_bt(bt(t1)):
                continue
            evs.append(event(t0, t1, v0, v1))
    else:
        for it in items:
            if len(it) == 3:
                t0, t1, v = it
                evs.append(event(t0, t1, v, v))
            elif len(it) == 4:
                t0, t1, v0, v1 = it
                evs.append(event(t0, t1, v0, v1))
            elif len(it) == 5:
                t0, t1, v0, v1, e = it
                evs.append(event(t0, t1, v0, v1, easing=e))
            else:
                raise ValueError(f"无法解析事件元组: {it}")
    if alpha:
        for e in evs:
            e["start"] = int(round(float(e["start"])))
            e["end"] = int(round(float(e["end"])))
    return evs


# --------------------------------------------------------------------------
# 谱面
# --------------------------------------------------------------------------
class Chart:
    def __init__(self, bpm: float, song: str, name: str, charter: str,
                 level: str = "IN 13", difficulty: float = 13.0,
                 composer: str = "Unknown", illustrator: str = "Unknown",
                 duration: float = 120.0, offset_ms: int = 0,
                 rpe_version: int = 170, chart_id: str = "chart"):
        self.lines: List[Line] = []
        self.groups: List[str] = ["Default"]
        self.effects: List[Dict[str, Any]] = []
        self.extra_chart_fields: Dict[str, Any] = {}
        self.omit_chart_fields: set = set()
        self.bpm_list: List[Dict[str, Any]] = [{"bpm": float(bpm), "startTime": bt(0)}]
        self.meta = {
            "RPEVersion": int(rpe_version),
            "background": "illustration.png",
            "charter": charter,
            "composer": composer,
            "duration": float(duration),
            "id": str(chart_id),
            "level": level,
            "name": name,
            "offset": int(offset_ms),
            "song": song,
            "illustration": "illustration.png",
        }
        self.duration = float(duration)
        self.name = name
        self.charter = charter
        self.level = level
        self.difficulty = float(difficulty)
        self.song = song
        self.composer = composer
        self.illustrator = illustrator
        self.offset_s = offset_ms / 1000.0
        self._extra_bpm = self.bpm_list

    # ---- 构建 ----
    def add_group(self, name: str) -> int:
        if name not in self.groups:
            self.groups.append(name)
        return self.groups.index(name)

    def add_line(self, name: str, group: Any = 0, father: int = -1,
                 texture: str = "line.png", z_order: int = 0, **kw) -> Line:
        if isinstance(group, str):
            group = self.add_group(group)
        real_father = (len(self.lines) - 1) if father == "auto" else int(father)
        ln = Line(name, group=group, father=real_father,
                  texture=texture, z_order=z_order, **kw)
        base_bpm = float(self.bpm_list[0]["bpm"])
        ln.default_end = max(3600.0, self.duration * base_bpm / 60.0)
        self.lines.append(ln)
        return ln

    def add_bpm_change(self, beat: Any, bpm: float) -> None:
        self.bpm_list.append({"bpm": float(bpm), "startTime": bt(beat)})

    def add_effect(self, shader: str, start: Any, end: Any,
                   vars: Optional[Dict[str, Any]] = None,
                   global_: bool = False, line: int = 0,
                   order: int = 0, clone: bool = False) -> Dict[str, Any]:
        """挂一个 shader 特效。

        `shader` 可以是 `.glsl` 文件（如 `"/rain_pr.glsl"`）或内置名
        （`"grayscale"`）。`line` 是它作用的判定线序号（0 = 全屏层）。
        `vars` 的每个键都要是"事件数组"：`{"density": [event(...)]}`。
        """
        eff = {
            "shader": shader,
            "start": bt(start),
            "end": bt(end),
            "global": bool(global_),
            "line": int(line),
            "order": int(order),
            "clone": bool(clone),
        }
        if vars:
            eff["vars"] = vars
        self.effects.append(eff)
        return eff

    # ---- 统计 ----
    def stats(self) -> Dict[str, Any]:
        types = {1: 0, 2: 0, 3: 0, 4: 0}
        xs = []
        for ln in self.lines:
            for n in ln.notes:
                types[n["type"]] += 1
                xs.append(n["positionX"])
        total = sum(types.values())
        return {
            "lines": len(self.lines),
            "notes": total,
            "types": types,
            "x_min": min(xs) if xs else 0,
            "x_max": max(xs) if xs else 0,
            "duration": self.duration,
            "avg_nps": round(total / self.duration, 2) if self.duration else 0,
        }

    # ---- 输出 ----
    def to_dict(self) -> Dict[str, Any]:
        d = {
            "BPMList": sorted(self.bpm_list, key=lambda x: parse_bt(x["startTime"])),
            "META": dict(self.meta),
            "chartTime": float(self.duration),
            "judgeLineGroup": list(self.groups),
            "judgeLineList": [ln.to_dict() for ln in self.lines],
            "multiLineString": "",
            "multiScale": 1.0,
        }
        # RPE 1.7 把 effects 同时写进 chart.json 顶层；prpr 只读 extra.json。
        # 两边都写，保证编辑器与播放器都能看到。
        if self.effects:
            d["effects"] = [dict(e) for e in self.effects]
        d.update(self.extra_chart_fields)
        for key in self.omit_chart_fields:
            d.pop(key, None)
        return d

    def save(self, path: str = "chart.json") -> str:
        _write_json(path, self.to_dict())
        return path

    def save_extra(self, path: str = "extra.json") -> Optional[str]:
        if not self.effects:
            return None
        _write_json(path, {
            "bpm": [{"time": e["startTime"], "bpm": e["bpm"]} for e in self.bpm_list],
            "effects": self.effects,
        })
        return path

    def save_info(self, path: str = "info.yml", **overrides) -> str:
        data = {
            "id": overrides.get("id", 88001),
            "uploader": overrides.get("uploader", 1233),
            "name": self.name,
            "difficulty": self.difficulty,
            "level": self.level,
            "charter": self.charter,
            "composer": self.composer,
            "illustrator": self.illustrator,
            "chart": overrides.get("chart", "chart.json"),
            "format": None,
            "music": self.song,
            "illustration": overrides.get("illustration", "illustration.png"),
            "unlockVideo": None,
            "previewStart": overrides.get("previewStart", 0.0),
            "previewEnd": None,
            "aspectRatio": overrides.get("aspectRatio", 1.0),
            "backgroundDim": overrides.get("backgroundDim", 0.6),
            "lineLength": overrides.get("lineLength", 6.0),
            "offset": self.offset_s,
            "tip": overrides.get("tip", ""),
            "tags": overrides.get("tags", ["Phira"]),
            "intro": overrides.get("intro", ""),
            "holdPartialCover": False,
            "noteUniformScale": False,
            "forceAspectRatio": False,
            "useRpe170Speed": None,
            "useAttachUiFix": True,
        }
        _write_yaml(path, data)
        return path


def _write_json(path: str, data: Any) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))


def _write_yaml(path: str, data: Dict[str, Any]) -> None:
    try:
        import yaml
        with open(path, "w", encoding="utf-8") as f:
            yaml.safe_dump(data, f, allow_unicode=True, sort_keys=False,
                           default_flow_style=False)
    except ImportError:
        with open(path, "w", encoding="utf-8") as f:
            for k, v in data.items():
                f.write(f"{k}: {_yaml_scalar(v)}\n")


def _yaml_scalar(v: Any) -> str:
    if v is None:
        return "null"
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return str(v)
    s = str(v)
    if s == "" or any(c in s for c in ":#{}[]&*!|>'\"%@`") or s.strip() != s:
        return "'" + s.replace("'", "''") + "'"
    return s
