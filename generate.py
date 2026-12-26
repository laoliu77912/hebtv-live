# -*- coding: utf-8 -*-
"""直播源总表自动续签脚本
1. 读取 static.m3u（静态长期有效的频道，央视/卫视等）
2. 从河北网络广播电视台接口取 7 个河北广电频道，按官方签名规则生成限时地址
3. 合并输出 live.m3u（河北台每次自动换新票，静态部分原样保留）
"""
import hashlib
import json
import os
import time
import urllib.request

API = "https://api.cmc.hebrts.cn/cmsback/api/com/article/getArticleList?catalogId=32557&siteId=1"
STATIC_FILE = "static.m3u"
OUT = "live.m3u"


def fetch_channels():
    req = urllib.request.Request(
        API,
        data=b"{}",
        headers={
            "Content-Type": "application/json",
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    items = data["returnData"]["news"]
    channels = []
    for it in items:
        live = it.get("liveVideo") or []
        if not live:
            continue
        formats = live[0].get("formats") or []
        if not formats:
            continue
        base_url = formats[0].get("url")
        movie = (it.get("appCustomParams") or {}).get("movie") or {}
        live_uri = movie.get("liveUri")
        live_key = movie.get("liveKey")
        title = (it.get("title") or "").strip()
        if base_url and live_uri and live_key and title:
            channels.append({"title": title, "url": base_url, "uri": live_uri, "key": live_key})
    return channels


def sign(channel):
    t = int(time.time()) + 7200
    k = hashlib.md5(f"{channel['uri']}{channel['key']}{t}".encode()).hexdigest()
    sep = "&" if "?" in channel["url"] else "?"
    return f"{channel['url']}{sep}t={t}&k={k}"


def load_static():
    """读取静态频道，去掉其中的河北卫视（由官方签名版替代，避免重复）"""
    if not os.path.exists(STATIC_FILE):
        return []
    lines = open(STATIC_FILE, encoding="utf-8").read().splitlines()
    blocks, cur = [], None
    for line in lines:
        if line.startswith("#EXTINF"):
            cur = [line]
        elif cur is not None and line.strip():
            cur.append(line)
            blocks.append(cur)
            cur = None
    kept = []
    for block in blocks:
        if "河北卫视" in block[0]:
            continue
        kept.extend(block)
    return kept


def main():
    channels = fetch_channels()
    if not channels:
        raise SystemExit("未取到任何频道，接口可能变更")
    out = ["#EXTM3U"]
    out.extend(load_static())
    for ch in channels:
        out.append(f'#EXTINF:-1 tvg-name="{ch["title"]}" group-title="河北广电",{ch["title"]}')
        out.append(sign(ch))
    with open(OUT, "w", encoding="utf-8") as f:
        f.write("\n".join(out) + "\n")
    static_count = sum(1 for l in out if l.startswith("#EXTINF")) - len(channels)
    print(f"已生成 {OUT}：静态频道 {static_count} 个 + 河北广电 {len(channels)} 个（签名有效期约 2 小时）")


if __name__ == "__main__":
    main()
