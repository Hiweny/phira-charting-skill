#!/usr/bin/env python3
"""把谱面工程目录打成「能直接拖进 Phira 导入」的 zip。

格式依据（实测 + 源码）：
  - 包内文件必须平铺在 zip 根目录，不能再套一层文件夹。
  - 必须有 info.yml，其中 chart / music / illustration 指向包内真实文件名。
  - Phira v0.8.3 桌面端「谱面库 → +」直接选这个 zip 即可出现在「本地」列表（已实测通过）。

用法：
  python tools/pack_phira.py charts/曲名
  python tools/pack_phira.py charts/曲名 --out D:/nothing/phira制谱项目/exports/曲名.zip

退出码：0 成功；1 缺文件或校验失败。
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import zipfile
from pathlib import Path

SKIP_SUFFIX = (".zip", ".bak", ".backup", ".rpenlarge")


def read_info(path: Path) -> dict:
    """极简 YAML 读取：只认 `key: value` 顶格行，够 info.yml 用。"""
    data = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.lstrip().startswith("#") or line.startswith((" ", "\t")):
            continue
        if ":" not in line:
            continue
        key, _, value = line.partition(":")
        value = value.strip()
        if value in ("", "null", "~"):
            data[key.strip()] = None
        elif value.startswith('"') and value.endswith('"') and len(value) >= 2:
            data[key.strip()] = value[1:-1].replace('\\"', '"').replace("\\\\", "\\")
        else:
            data[key.strip()] = value
    return data


def render_info(info: dict, text: str) -> str:
    """只重写 music / illustration 两行，其余原样保留。"""
    lines = []
    seen = set()
    for line in text.splitlines():
        key = line.split(":", 1)[0].strip() if ":" in line else None
        if key in ("music", "illustration"):
            lines.append(f'{key}: "{info.get(key) or ""}"')
            seen.add(key)
        else:
            lines.append(line)
    for key in ("music", "illustration"):
        if key not in seen:
            lines.append(f'{key}: "{info.get(key) or ""}"')
    return "\n".join(lines).rstrip() + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description="打包 Phira 可导入的谱面 zip")
    ap.add_argument("dir", help="谱面工程目录（含 info.yml 与 chart.json）")
    ap.add_argument("--out", help="输出 zip 路径，默认 exports/<目录名>.zip")
    ap.add_argument("--song", help="补一份音频进工程目录（会把 info.yml 的 music 改成它的文件名）")
    ap.add_argument("--illustration", help="补一份曲绘进工程目录（会把 info.yml 的 illustration 改成它的文件名）")
    ap.add_argument("--allow-missing", action="store_true", help="素材缺失也照打（仅调试用）")
    args = ap.parse_args()

    root = Path(args.dir).expanduser().resolve()
    if not root.is_dir():
        print(f"× 目录不存在: {root}")
        return 1

    info_path = root / "info.yml"
    if not info_path.is_file():
        print(f"× 缺少 info.yml: {info_path}")
        return 1
    info = read_info(info_path)

    # 可选：把音频/曲绘补进工程目录，并同步 info.yml 的文件名
    patched = False
    for flag, key in ((args.song, "music"), (args.illustration, "illustration")):
        if not flag:
            continue
        src = Path(flag).expanduser().resolve()
        if not src.is_file():
            print(f"× {key} 指定的文件不存在: {src}")
            return 1
        target = root / src.name
        if src != target:
            shutil.copy2(src, target)
        if info.get(key) != src.name:
            info[key] = src.name
            patched = True
    if patched:
        info_path.write_text(render_info(info, info_path.read_text(encoding="utf-8")), encoding="utf-8")
        print(f"! 已同步 info.yml 的文件名: music={info.get('music')} illustration={info.get('illustration')}")

    chart_name = info.get("chart") or "chart.json"
    chart_path = root / chart_name
    if not chart_path.is_file():
        print(f"× info.yml 里 chart: {chart_name}，但目录里没有这个文件")
        return 1

    # chart.json 至少要能被解析，且判定线不为空
    try:
        chart = json.loads(chart_path.read_text(encoding="utf-8"))
    except Exception as error:  # noqa: BLE001
        print(f"× {chart_name} 不是合法 JSON: {error}")
        return 1
    lines = chart.get("judgeLineList") or []
    notes = sum(len(line.get("notes") or []) for line in lines)
    if not lines:
        print("× 谱面里没有任何判定线，Phira 打开会空屏")
        return 1

    music = info.get("music")
    illustration = info.get("illustration")
    problems = []
    if not music or not (root / music).is_file():
        problems.append(f"音乐缺失（info.yml music: {music}）")
    if not illustration or not (root / illustration).is_file():
        problems.append(f"曲绘缺失（info.yml illustration: {illustration}）")
    if problems:
        for item in problems:
            print(f"! {item}")
        if not args.allow_missing:
            print("× 已中止。补上素材，或用 --allow-missing 强打（Phira 可能导入失败/黑屏）")
            return 1

    if info.get("format") != "rpe":
        print(f"! info.yml 的 format 是 {info.get('format')!r}，本脚本按 RPE JSON 打包，建议写成 rpe")

    out = Path(args.out).expanduser() if args.out else root.parent / f"{root.name}.zip"
    out = out.resolve()
    out.parent.mkdir(parents=True, exist_ok=True)

    # 平铺：只打 info、chart 和实际被引用的资源；研究报告/分析JSON/双手台账不进游戏包。
    available = {p.name: p for p in root.iterdir() if p.is_file() and not p.name.startswith(".")}
    selected = {info_path.name, chart_name}
    for name in (music, illustration):
        if name in available:
            selected.add(name)

    extra_path = root / "extra.json"
    documents = [info, chart]
    if extra_path.is_file():
        try:
            documents.append(json.loads(extra_path.read_text(encoding="utf-8")))
            selected.add("extra.json")
        except Exception:
            # 校验脚本会报告 extra 的问题；打包器仍保留它，避免静默丢特效。
            selected.add("extra.json")

    def collect_refs(value):
        if isinstance(value, dict):
            for child in value.values():
                collect_refs(child)
        elif isinstance(value, list):
            for child in value:
                collect_refs(child)
        elif isinstance(value, str) and value in available:
            selected.add(value)

    collect_refs(documents)
    extras = [available[name] for name in sorted(selected) if name != "info.yml"]
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.write(info_path, "info.yml")
        for path in extras:
            zf.write(path, path.name)

    size_mb = out.stat().st_size / 1024 / 1024
    print(f"✓ 已打包: {out}  ({size_mb:.2f} MB)")
    print(f"  谱面: {info.get('name')} / {info.get('level')}  判定线 {len(lines)} 条，音符 {notes} 个")
    print(f"  包内: {['info.yml'] + [p.name for p in extras]}")
    print("  导入: Phira → 谱面库 → 右上角 + → 选这个 zip")
    return 0


if __name__ == "__main__":
    sys.exit(main())
