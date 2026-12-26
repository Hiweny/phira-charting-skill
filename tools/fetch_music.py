#!/usr/bin/env python3
"""网易云取歌（Meting 兼容接口），给制谱找音源用。

来源：本机 `rain` 仓库（`src/lib/meting.ts`）里那套接口，原始出处
<https://github.com/shshouse/StudyWithMiku>。特点：**VIP 歌也能拿到完整音频**，
`br=2000` 返回无损 FLAC（直连网易 CDN 的地址通常只给 30~60 秒试听）。

用法：
  # 只看候选（不下）
  python tools/fetch_music.py --search "Love Faces Trey Songz"

  # 按歌名+歌手自动挑一条并下载（推荐）
  python tools/fetch_music.py "Love Faces" --artist "Trey Songz" --out ../assets/songs

  # 已经知道网易云 id，直接下
  python tools/fetch_music.py --id 19293355 --out ../assets/songs --br 2000

  # 换音质（br 是码率上限 kbps：320 / 740 / 2000）
  python tools/fetch_music.py --id 19293355 --br 740 --out ../assets/songs

只依赖标准库，Windows / Linux / macOS 都能跑。
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)

SEARCH_API = "https://music.163.com/api/search/get/web?s={kw}&type=1&limit={limit}&offset=0"
DETAIL_API = "https://music.163.com/api/song/detail?ids=[{id}]"

# Meting 兼容后端，按顺序故障转移（任一能用即可）
PROVIDERS = [
    ("qijie", "https://api.qijieya.cn/meting/"),
    ("injahow", "https://api.injahow.cn/meting/"),
    ("xiaoguan", "https://met.api.xiaoguan.fit/api"),
    ("i-meto", "https://api.i-meto.com/meting/api"),
]

BAD_WORDS = (
    "karaoke", "tribute", "cover", "instrumental", "remix", "ringtone",
    "8-bit", "8bit", "sped up", "slowed", "reverb", "nightcore", "伴奏", "翻唱", "铃声",
)


def fetch(url: str, timeout: int = 30, referer: str = "https://music.163.com/"):
    request = urllib.request.Request(
        url,
        headers={"User-Agent": UA, "Referer": referer, "Accept": "*/*"},
    )
    return urllib.request.urlopen(request, timeout=timeout)


def norm(text: str) -> str:
    return re.sub(r"[^0-9a-z\u4e00-\u9fff]+", "", (text or "").lower())


def search(keywords: str, limit: int = 30) -> list[dict]:
    url = SEARCH_API.format(kw=urllib.parse.quote(keywords), limit=limit)
    with fetch(url) as response:
        payload = json.loads(response.read().decode("utf-8", "replace"))
    if payload.get("code") != 200:
        raise SystemExit(f"× 搜索接口返回 code={payload.get('code')}（可能是临时限流，稍后重试）")
    songs = (payload.get("result") or {}).get("songs") or []
    return [
        {
            "id": str(song.get("id")),
            "name": song.get("name") or "",
            "artist": " / ".join(a.get("name", "") for a in (song.get("artists") or [])),
            "album": (song.get("album") or {}).get("name") or "",
            "seconds": round((song.get("duration") or 0) / 1000, 1),
        }
        for song in songs
    ]


def detail(song_id: str) -> dict:
    """已知 id 时补元信息，用来给文件起名。"""
    with fetch(DETAIL_API.format(id=song_id)) as response:
        payload = json.loads(response.read().decode("utf-8", "replace"))
    songs = payload.get("songs") or []
    if not songs:
        return {"id": song_id, "name": f"netease-{song_id}", "artist": "", "album": "", "seconds": 0}
    song = songs[0]
    return {
        "id": song_id,
        "name": song.get("name") or f"netease-{song_id}",
        "artist": " / ".join(a.get("name", "") for a in (song.get("artists") or [])),
        "album": (song.get("album") or {}).get("name") or "",
        "seconds": round((song.get("duration") or 0) / 1000, 1),
    }


def score(song: dict, title: str, artist: str) -> int:
    total = 0
    if title:
        want, got = norm(title), norm(song["name"])
        if want == got:
            total += 100
        elif want and (want in got or got in want):
            total += 60
    if artist:
        want, got = norm(artist), norm(song["artist"])
        if want and want == got:
            total += 80
        elif want and want in got:
            total += 50
    haystack = norm(f"{song['name']} {song['album']} {song['artist']}")
    total -= sum(120 for word in BAD_WORDS if norm(word) in haystack)
    if song["seconds"] < 90:  # 试听片段/铃声
        total -= 200
    return total


def resolve(song_id: str, br: str) -> tuple[str, str]:
    """返回 (最终音频直链, 命中的后端名)。"""
    errors = []
    for name, base in PROVIDERS:
        url = f"{base}?server=netease&type=url&id={song_id}&br={br}"
        try:
            with fetch(url) as response:
                final = response.geturl()
                if final.startswith("http") and "music.126.net" not in url:
                    return final, name
        except Exception as error:  # noqa: BLE001
            errors.append(f"{name}: {error}")
    raise SystemExit("× 所有 Meting 后端都拿不到直链：\n  " + "\n  ".join(errors))


def extension_from(path: str, first: bytes) -> str:
    if first[:4] == b"fLaC":
        return "flac"
    if first[:4] == b"OggS":
        return "ogg"
    if first[:4] == b"RIFF":
        return "wav"
    if first[:3] == b"ID3":
        return "mp3"
    if first[:2] in (b"\xff\xfb", b"\xff\xf3", b"\xff\xf2"):
        return "mp3"
    match = re.search(r"\.(flac|mp3|ogg|m4a|wav)(?:\?|$)", path, re.I)
    return match.group(1).lower() if match else "bin"


def human(size: float) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024:
            return f"{size:.1f}{unit}"
        size /= 1024
    return f"{size:.1f}TB"


def download(url: str, out_dir: str, name: str) -> str:
    os.makedirs(out_dir, exist_ok=True)
    with fetch(url, timeout=60) as response:
        total = int(response.headers.get("Content-Length") or 0)
        chunk = response.read(65536)
        ext = extension_from(url, chunk)
        safe = re.sub(r'[\\/:*?"<>|]+', "_", name).strip() or "track"
        dest = os.path.join(out_dir, f"{safe}.{ext}")
        if os.path.exists(dest):
            raise SystemExit(f"× 已存在，先删掉再下：{dest}")
        done = 0
        started = time.time()
        with open(dest, "wb") as handle:
            handle.write(chunk)
            done += len(chunk)
            while True:
                block = response.read(262144)
                if not block:
                    break
                handle.write(block)
                done += len(block)
                if total:
                    percent = done * 100 / total
                    print(f"\r  {percent:5.1f}%  {human(done)} / {human(total)}", end="", flush=True)
        print()
    if total and done != total:
        raise SystemExit(f"× 下载不完整：{done} / {total} 字节")
    seconds = max(time.time() - started, 0.1)
    print(f"✓ 已保存 {dest}  ({human(done)}，{human(done / seconds)}/s)")
    return dest


def main() -> int:
    parser = argparse.ArgumentParser(description="网易云无损取歌（Meting 兼容接口）")
    parser.add_argument("title", nargs="?", default="", help="歌名")
    parser.add_argument("--artist", default="", help="歌手（用来把翻唱/伴奏筛掉）")
    parser.add_argument("--id", help="已知网易云歌曲 id，跳过搜索")
    parser.add_argument("--search", help="只列候选，不下载")
    parser.add_argument("--br", default="2000", help="码率上限 kbps：320 / 740 / 2000（默认无损）")
    parser.add_argument("--out", default=".", help="保存目录")
    parser.add_argument("--pick", type=int, default=0, help="手动指定候选序号（从 1 开始）")
    args = parser.parse_args()

    if args.id:
        url, provider = resolve(args.id, args.br)
        print(f"后端 {provider} 解析成功")
        meta = detail(args.id)
        name = args.title or meta["name"]
        artist = args.artist or meta["artist"]
        print(f"曲目：{name} — {artist}（{meta['seconds']}s）")
        download(url, args.out, f"{artist} - {name}" if artist else name)
        return 0

    keywords = args.search or " ".join(x for x in (args.title, args.artist) if x).strip()
    if not keywords:
        parser.error("至少给一个歌名，或 --search / --id")

    songs = search(keywords)
    if not songs:
        print("× 没搜到，换个写法（去掉 feat. / 括号内容）再试")
        return 1

    ranked = sorted(songs, key=lambda s: score(s, args.title, args.artist), reverse=True)
    print(f"候选（按匹配度排序，共 {len(songs)} 条）：")
    for index, song in enumerate(ranked[:8], start=1):
        flag = " ★" if index == 1 and not args.pick else ""
        print(f"  {index:>2}. {song['id']:>12}  {song['name']} — {song['artist']}"
              f"   [{song['album']}]  {song['seconds']}s{flag}")

    if args.search:
        return 0

    chosen = ranked[(args.pick or 1) - 1]
    if score(chosen, args.title, args.artist) < 40:
        print("! 最佳匹配得分偏低，先人工确认上面候选，再用 --id 指定")
    print(f"选中：{chosen['name']} — {chosen['artist']}（id={chosen['id']}，{chosen['seconds']}s）")

    url, provider = resolve(chosen["id"], args.br)
    print(f"后端 {provider} 解析成功，直链域名 {urllib.parse.urlparse(url).netloc}")
    download(url, args.out, f"{chosen['artist']} - {chosen['name']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())