#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
通用无水印视频下载器（基于 yt-dlp，支持 1700+ 站点）
原理：直接拉取平台原始流，仅做无损合并，不经过第三方转码站，因此无水印。

支持的站点：YouTube、B站、抖音、微博、Vimeo、Twitter/X、Instagram、Twitch 等
（完整列表：python -m yt_dlp --list-extractors）

依赖：python -m pip install -U yt-dlp；ffmpeg（放入 PATH 或放在脚本同目录）；curl
用法：
  python yt_download.py "https://www.youtube.com/watch?v=CZlfbep2LdU"
  python yt_download.py "https://www.bilibili.com/video/BV1nx411Q7i3"
  python yt_download.py CZlfbep2LdU          # YouTube 11 位 ID
  python yt_download.py BV1nx411Q7i3         # B站 BV 号
  python yt_download.py "https://v.douyin.com/xxxx/"   # 抖音短链/长链/整段分享文案/纯数字ID
  python yt_download.py <链接> 720           # 第二参数：最高画质（可选）
  python yt_download.py <链接> --no-proxy    # 强制不走代理（国内站默认已自动跳过）
  python yt_download.py <链接> --proxy http://127.0.0.1:7890   # 手动指定代理
"""
import glob
import json
import os
import re
import subprocess
import sys
from urllib.parse import urlparse

PY = sys.executable
WORKDIR = os.path.dirname(os.path.abspath(__file__))


def _resolve_ffmpeg():
    """优先用脚本同目录下的 ffmpeg，其次用 PATH 里的 ffmpeg"""
    for name in ("ffmpeg.exe", "ffmpeg"):
        local = os.path.join(WORKDIR, name)
        if os.path.isfile(local):
            return local
    return "ffmpeg"


FFMPEG = _resolve_ffmpeg()
DY_UA = ("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
         "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1")

# 这些域名需要走海外代理；国内站点直连更快也更稳
PROXY_DOMAINS = (
    "youtube.com", "youtu.be", "google.com", "twitter.com", "x.com",
    "instagram.com", "facebook.com", "tiktok.com", "vimeo.com",
    "reddit.com", "twitch.tv", "dailymotion.com", "soundcloud.com",
    "streamable.com", "odysee.com",
)


def run(cmd, **kw):
    return subprocess.run(cmd, **kw)


def find_proxy():
    """探测本机可用的 VPN 代理端口（VPN 重启后端口会变，故动态探测）"""
    print("[1/5] 探测本机 VPN 代理端口 ...")
    schemes = ("socks5", "http")
    ports = (10808, 7890, 7897, 10809, 2080, 1080, 8888, 8118)
    for scheme in schemes:
        for port in ports:
            url = f"{scheme}://127.0.0.1:{port}"
            try:
                r = run(["curl", "-sS", "-m", "5", "-o", os.devnull,
                         "-w", "%{http_code}", "-x", url, "https://www.youtube.com"],
                        capture_output=True, text=True, timeout=8)
                if r.stdout.strip() == "200":
                    print(f"      找到可用代理: {url}")
                    return url
            except Exception:
                pass
    print("      未找到可用代理。若目标站点在国内可直连，加 --no-proxy 重试。")
    return None


def needs_proxy(url):
    """根据域名判断是否需要海外代理"""
    host = urlparse(url).netloc.lower()
    return any(host == d or host.endswith("." + d) for d in PROXY_DOMAINS)


def normalize(s):
    """把各种输入统一成 yt-dlp 能识别的形式"""
    s = s.strip()
    if s.startswith("http"):
        return s
    if re.fullmatch(r"[A-Za-z0-9_-]{11}", s):
        return "https://www.youtube.com/watch?v=" + s
    if re.fullmatch(r"BV[0-9A-Za-z]{10}", s):
        return "https://www.bilibili.com/video/" + s
    # 其它交给 yt-dlp 当作搜索词（如 ytsearch1:xxx / bilisearch1:xxx）
    return s


def fetch_info(url, proxy):
    print("[2/5] 解析视频信息 ...")
    cmd = [PY, "-m", "yt_dlp", "--socket-timeout", "25",
           "--dump-single-json", "--no-warnings"]
    if proxy:
        cmd += ["--proxy", proxy]
    cmd.append(url)
    r = run(cmd, capture_output=True, text=True, timeout=180)
    raw = r.stdout.strip()
    if r.returncode != 0 or not raw or raw == "null":
        print("      解析失败：")
        print("      " + r.stderr.strip()[-600:])
        sys.exit(1)
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        print("      解析结果不是合法 JSON")
        sys.exit(1)


def pick_formats(info, max_height):
    """兼容两种站点结构：分离流（YouTube 等）与合一流（B站/抖音等）"""
    fmts = info.get("formats", [])

    def is_m3u8(f):
        return "m3u8" in (f.get("protocol") or "")

    def is_https(f):
        return (f.get("protocol") or "").startswith("https")

    # 只选有画面、且高度在限制内的格式
    vids = [f for f in fmts
            if f.get("vcodec") not in (None, "none") and 0 < (f.get("height") or 0) <= max_height]
    auds = [f for f in fmts if f.get("vcodec") in (None, "none") and f.get("acodec") not in (None, "none")]

    v = max(vids, key=lambda f: ((f.get("height") or 0), is_m3u8(f))) if vids else None
    if not v:
        # 极端情况：没有标记高度的格式（如纯音频合集），取第一个可播放的
        v = next((f for f in fmts if f.get("vcodec") not in (None, "none")), None)
    if not v:
        return None, None

    # 关键：若选中的视频格式自带音频（progressive 合一流），无需单独音频
    if v.get("acodec") not in (None, "none"):
        return v, None

    # 分离流：音频优先 https 直链 m4a（实测 socks5 下稳定且完整）
    https_m4a = [f for f in auds if is_https(f) and f.get("ext") == "m4a"]
    a = max(https_m4a, key=lambda f: f.get("abr") or 0) if https_m4a else None
    if not a:
        a = max(auds, key=lambda f: (is_https(f), f.get("abr") or 0)) if auds else None
    return v, a


def download_stream(fmt, proxy, url, out):
    cmd = [PY, "-m", "yt_dlp", "--socket-timeout", "25",
           "--concurrent-fragments", "8", "-f", fmt["format_id"],
           "-o", out]
    if proxy:
        cmd += ["--proxy", proxy]
    cmd.append(url)
    print(f"      下载 {fmt['format_id']} ({fmt.get('format', 'stream')}) ...")
    r = run(cmd, cwd=WORKDIR)
    if r.returncode != 0:
        print("      该格式下载失败，将尝试备用格式 ...")
        return False
    return True


def safe_name(title):
    return re.sub(r'[\\/:*?"<>|]', "_", title).strip()[:120]


# ---------- 抖音专用通道 ----------
# 抖音网页 API 有 ArgusSecurity 签名校验，yt-dlp 直接解析会报 "Fresh cookies needed"。
# 但抖音分享页（iesdouyin.com/share/video/...）在 _ROUTER_DATA 里内嵌了完整视频数据，
# 其中 playwm 链接把 /playwm/ 换成 /play/ 即为官方无水印原始流，无需登录、无需 cookie。

def is_douyin_input(s):
    if re.search(r"https?://[^\s]*douyin\.com", s, re.I):
        return True
    return bool(re.fullmatch(r"\d{15,22}", s.strip()))


def curl_text(url, extra=None, timeout=25):
    cmd = ["curl", "-sS", "-L", "-m", str(timeout), "-A", DY_UA]
    if extra:
        cmd += extra
    cmd.append(url)
    r = run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=timeout + 10)
    return r.stdout


def douyin_share_page(raw):
    """把长链接 / 短链 / 整段分享文案 / 纯视频 ID 统一转为 iesdouyin 分享页"""
    m = re.search(r"https?://[A-Za-z0-9._~:/?#\[\]@!$&'()*+,;=%-]+", raw)
    s = m.group(0) if m else raw.strip()
    if re.fullmatch(r"\d{15,22}", s):
        return f"https://www.iesdouyin.com/share/video/{s}/"
    host = urlparse(s).netloc.lower()
    if "v.douyin.com" in host or "z.douyin.com" in host:
        r = run(["curl", "-sS", "-m", "20", "-A", DY_UA, "-o", os.devnull,
                 "-w", "%{redirect_url}", s], capture_output=True, text=True, timeout=30)
        loc = r.stdout.strip()
        if not loc:
            raise RuntimeError("短链未返回跳转地址")
        return loc
    if "iesdouyin.com" in host:
        return s
    if "douyin.com" in host:
        m2 = (re.search(r"/video/(\d+)", s)
              or re.search(r"modal_id=(\d+)", s)
              or re.search(r"/note/(\d+)", s))
        if m2:
            return f"https://www.iesdouyin.com/share/video/{m2.group(1)}/"
    raise RuntimeError("无法识别的抖音链接: " + s)


def find_douyin_item(obj):
    """递归查找 _ROUTER_DATA 中带 video.play_addr 的作品节点"""
    if isinstance(obj, dict):
        v = obj.get("video")
        if isinstance(v, dict) and "play_addr" in v and "desc" in obj:
            return obj
        for val in obj.values():
            r = find_douyin_item(val)
            if r:
                return r
    elif isinstance(obj, list):
        for val in obj:
            r = find_douyin_item(val)
            if r:
                return r
    return None


def download_douyin(raw, max_height):
    print("      抖音（分享页无水印通道，免登录/免 cookie）")
    try:
        share = douyin_share_page(raw)
    except RuntimeError as e:
        print("      " + str(e))
        sys.exit(1)
    print(f"      分享页: {share[:110]}")
    page = curl_text(share, ["-e", "https://www.douyin.com/"])
    i = page.find("_ROUTER_DATA = ")
    if i < 0:
        print("      解析失败：分享页未返回视频数据（可能是图文/私密/已删除作品）")
        sys.exit(1)
    try:
        data = json.JSONDecoder().raw_decode(page[i + len("_ROUTER_DATA = "):])[0]
    except Exception:
        print("      解析失败：视频数据格式异常")
        sys.exit(1)
    item = find_douyin_item(data)
    if not item:
        print("      解析失败：未找到视频流（图文作品暂不支持）")
        sys.exit(1)

    v = item["video"]
    title = safe_name((item.get("desc") or "抖音视频").split("\n")[0][:30])
    author = (item.get("author") or {}).get("nickname") or "?"
    dur = (v.get("duration") or item.get("duration") or 0) / 1000
    print(f"      标题: {title}")
    print(f"      作者: {author} | 时长: {int(dur // 60)}分{int(dur % 60)}秒")

    urls = (v.get("play_addr") or {}).get("url_list") or []
    if not urls:
        print("      解析失败：没有可用的播放地址")
        sys.exit(1)
    play = urls[0].replace("/playwm/", "/play/")
    print("[3/5] 选定分享页提供的最高档无水印原始流")

    vfile = os.path.join(WORKDIR, "_dy.mp4")
    cmd = ["curl", "-sS", "-L", "-m", "180", "-A", DY_UA,
           "-e", "https://www.iesdouyin.com/", "-o", vfile, play]
    print("      下载无水印原始流 ...")
    r = run(cmd, timeout=200)
    if r.returncode != 0 or not os.path.exists(vfile):
        print("      下载失败")
        sys.exit(1)
    with open(vfile, "rb") as f:
        if b"ftyp" not in f.read(16):
            print("      下载内容不是有效 MP4（可能被风控拦截），稍后重试")
            os.remove(vfile)
            sys.exit(1)

    final = os.path.join(WORKDIR, title + ".mp4")
    print("[4/5] 封装 MP4 ...")
    r = run([FFMPEG, "-y", "-i", vfile, "-c", "copy",
             "-movflags", "+faststart", final], capture_output=True, text=True)
    if r.returncode != 0:
        print("      封装失败：" + r.stderr[-600:])
        sys.exit(1)
    os.remove(vfile)
    size = os.path.getsize(final) / 1048576
    print(f"[5/5] 完成！文件: {final}")
    probe = run([FFMPEG, "-i", final], capture_output=True, text=True)
    res = re.search(r"(\d{3,4}x\d{3,4})", probe.stderr or "")
    print(f"      大小: {size:.1f} MB" + (f" | 分辨率: {res.group(1)}" if res else ""))


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(0)

    args = sys.argv[1:]
    max_height = 1080
    no_proxy = False
    manual_proxy = None
    positional = []
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--no-proxy":
            no_proxy = True
        elif a == "--proxy" and i + 1 < len(args):
            manual_proxy = args[i + 1]
            i += 1
        elif a.isdigit() and len(a) <= 4:   # 纯数字 ID（抖音 15~22 位）不当作画质参数
            max_height = int(a)
        else:
            positional.append(a)
        i += 1

    if not positional:
        print(__doc__)
        sys.exit(0)

    url = normalize(positional[0])
    print(f"      目标: {url[:110]}")

    if is_douyin_input(url):
        download_douyin(url, max_height)
        return

    if manual_proxy:
        proxy = manual_proxy
        print(f"      使用指定代理: {proxy}")
    elif no_proxy:
        proxy = None
        print("      按参数跳过代理")
    elif needs_proxy(url):
        proxy = find_proxy()
        if not proxy:
            print("      该站点需要代理但未找到可用代理，退出。")
            sys.exit(1)
    else:
        proxy = None
        print("      国内站点，直连下载（不走代理）")

    info = fetch_info(url, proxy)
    title = safe_name(info.get("title") or "video")
    dur = info.get("duration") or 0
    print(f"      标题: {title}")
    print(f"      时长: {dur // 60}分{dur % 60}秒 | 上传者: {info.get('uploader')}")

    v, a = pick_formats(info, max_height)
    if not v:
        print("      找不到视频流")
        sys.exit(1)
    print(f"[3/5] 选定画质: {v.get('height') or '?'}p (格式 {v['format_id']})"
          + ("，音视频合一" if a is None else "，音视频分离"))

    vfile = os.path.join(WORKDIR, "_v.mp4")
    afile = os.path.join(WORKDIR, "_a.m4a")
    for pat in ("_v.mp4.part*", "_a.m4a.part*", "_a.mp4.part*",
                "_v.mp4.ytdl", "_a.m4a.ytdl", "_a.mp4.ytdl"):
        for p in glob.glob(os.path.join(WORKDIR, pat)):
            try:
                os.remove(p)
            except OSError:
                pass
    for f in (vfile, afile):
        if os.path.exists(f):
            os.remove(f)

    if not download_stream(v, proxy, url, vfile):
        sys.exit(1)
    if a and not download_stream(a, proxy, url, afile):
        print("      音频下载失败，尝试其它音频格式 ...")
        alt = [f for f in info.get("formats", [])
               if f.get("vcodec") in (None, "none") and f.get("acodec") not in (None, "none")
               and f["format_id"] != a["format_id"]]
        for f in alt:
            if download_stream(f, proxy, url, afile):
                a = f
                break

    final = os.path.join(WORKDIR, title + ".mp4")
    print("[4/5] 合并音视频 ...")
    if a and os.path.exists(afile) and os.path.getsize(afile) > 10000:
        cmd = [FFMPEG, "-y", "-i", vfile, "-i", afile,
               "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
               "-movflags", "+faststart", "-map", "0:v:0", "-map", "1:a:0", final]
    else:
        print("      视频流自带音频或音频不可用，直接封装")
        cmd = [FFMPEG, "-y", "-i", vfile, "-c", "copy", final]

    r = run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print("      合并失败：")
        print("      " + r.stderr[-800:])
        sys.exit(1)

    for f in (vfile, afile):
        if os.path.exists(f):
            os.remove(f)

    size = os.path.getsize(final) / 1048576
    print(f"[5/5] 完成！文件: {final}")
    print(f"      大小: {size:.1f} MB")


if __name__ == "__main__":
    main()
