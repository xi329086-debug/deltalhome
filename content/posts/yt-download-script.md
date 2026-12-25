+++
title = '通用无水印视频下载器：基于 yt-dlp 的 Python 脚本'
date = 2026-12-25T21:20:00+08:00
draft = false
categories = ['技术分享']
summary = '一个基于 yt-dlp 的命令行 Python 脚本：直接拉取平台原始流，只做无损合并，不经过第三方转码站，因此输出不带水印。支持 YouTube、B 站、抖音、微博、Vimeo、Twitter/X、Instagram、Twitch 等站点，内置海外代理自动探测与抖音分享页无水印通道。本文提供脚本下载与使用说明，仅供学习交流。'
showToc = true
+++

有时会想把一条视频保存到本地慢慢看，但不少在线下载站要么限速、要么二次压缩、要么带水印。与其把链接交给第三方，不如用 `yt-dlp` 直接向平台取流——这个脚本就是把它包了一层更顺手的命令行入口：自动选流、自动合并、自动判断要不要走代理。

## 下载脚本

<div class="essay-callout">
<p>脚本下载：<a href="/files/yt_download.py" download><strong>yt_download.py</strong></a>（右键「链接另存为」也可以，约 15 KB）</p>
<p class="essay-callout-note">纯 Python 脚本，没有任何二进制封装；下载即源码，使用前可以自行审阅。</p>
</div>

## 它是什么

脚本基于 `yt-dlp` 编写，支持它能够解析的大量站点，常用平台包括：

- **海外**：YouTube、Vimeo、Twitter/X、Instagram、Twitch、Reddit、SoundCloud 等
- **国内**：B 站、抖音、微博等（抖音走专门的分享页通道，详见下文）

核心思路只有一句话：**直接拉取平台分发的原始音视频流，用 `ffmpeg` 做无损合并（`-c copy`），不经过任何第三方转码站，因此输出不带水印，画质也是平台提供的原始档位。**

## 运行前准备

1. **Python 3.8+**（Windows 建议在安装时勾选 `Add python.exe to PATH`）
2. **yt-dlp**：`python -m pip install -U yt-dlp`
3. **ffmpeg**：放进 `PATH`，或者把 `ffmpeg.exe` 放在脚本同目录下（脚本会优先找同目录，其次找 `PATH`）
4. **curl**：Windows 10/11 已自带，Linux/macOS 一般也自带（用于代理探测与抖音通道）

## 快速上手

把脚本下载到任意目录，打开终端进入该目录即可运行：

```bash
# YouTube：完整链接或 11 位视频 ID
python yt_download.py "https://www.youtube.com/watch?v=CZlfbep2LdU"
python yt_download.py CZlfbep2LdU

# B 站：完整链接或 BV 号
python yt_download.py "https://www.bilibili.com/video/BV1nx411Q7i3"
python yt_download.py BV1nx411Q7i3

# 抖音：短链、长链、整段分享文案、纯数字视频 ID 都可以
python yt_download.py "https://v.douyin.com/xxxx/"
python yt_download.py "7.92 复制打开抖音，看看…… https://v.douyin.com/xxxx/ ……"
```

下载完成后，视频以「视频标题.mp4」保存在**脚本所在目录**，终端会打印文件大小和分辨率。

## 常用参数

| 写法 | 作用 |
| --- | --- |
| `python yt_download.py <链接> 720` | 限制最高画质为 720p（默认 1080，直接写在链接后面即可） |
| `--no-proxy` | 强制直连，不走代理 |
| `--proxy http://127.0.0.1:7890` | 手动指定代理地址（支持 `http://`、`socks5://`） |

例如想把一条视频压到 480p 再保存：`python yt_download.py "https://www.bilibili.com/video/BVxxxx" 480`。

## 脚本都做了什么

运行时你会看到 `[1/5]` 到 `[5/5]` 的进度提示，对应下面的流程：

1. **探测代理**：只有 YouTube、Twitter/X、Instagram、Vimeo、Twitch 等海外域名才会尝试走代理；B 站、抖音、微博等国内站点直接直连。脚本会依次探测本机常见代理端口（`10808`、`7890`、`7897`、`10809`、`2080`、`1080`、`8888`、`8118` 等），找到能访问 YouTube 的那个就用它，省得每次手工填端口。
2. **解析视频信息**：调用 `yt-dlp --dump-single-json` 拿到标题、时长、上传者以及全部可用格式。
3. **选定画质**：在高度不超过上限的视频流里挑最高的一档，并区分两种站点结构：
   - **合一流**（B 站、抖音等）：视频流本身自带音频，直接下载、直接封装；
   - **分离流**（YouTube 等）：视频、音频分开，视频挑最高画质，音频挑码率最高的 HTTPS `m4a`，再由 `ffmpeg` 合并。
4. **合并封装**：视频流直接拷贝不重新编码，音频统一转成 AAC 192k，并加上 `-movflags +faststart`，生成的 MP4 可以边下边播。合并完成后会自动清理 `_v.mp4`、`_a.m4a` 等临时文件。
5. **输出结果**：打印最终文件路径与大小。

## 抖音的专用通道

直接用 `yt-dlp` 解析抖音网页接口时，往往会撞上 `ArgusSecurity` 签名校验，报 `Fresh cookies needed`。脚本换了一条路：

- 先把短链、长链或整段分享文案统一转换成 `iesdouyin.com` 的分享页；
- 从页面内嵌的 `_ROUTER_DATA` 里找到视频节点，取 `play_addr` 播放地址；
- 把地址里的 `/playwm/` 换成 `/play/`，得到的就是官方无水印原始流，**不需要登录、也不需要 cookie**；
- 最后用 `ffmpeg` 无损封装成 MP4 并加上 `faststart`。

需要注意：这条通道只支持视频作品，图文作品暂不支持；如果页面没有返回视频数据，脚本会提示解析失败。

## 常见问题

**解析失败，提示 `Fresh cookies needed` 或连接超时**
海外站点先确认本机代理可用；如果脚本探测不到代理，用 `--proxy` 手动指定。国内站点一般不需要代理，可以加 `--no-proxy` 明确直连。

**之前能用，某天突然解析失败**
平台接口更新后 `yt-dlp` 往往需要同步更新，先执行 `python -m pip install -U yt-dlp` 再试。

**合并时提示找不到 ffmpeg**
把 `ffmpeg.exe` 放进 `PATH`，或者直接放到脚本同目录即可。

**下载下来的文件名很奇怪**
脚本会把标题里的 `\ / : * ? " < > |` 等非法字符替换成下划线，并截断到 120 个字符以内，属于正常处理。

## 最后说两句

这个脚本只是把 `yt-dlp` 和 `ffmpeg` 串起来的命令行外壳，**仅供学习交流与个人备份使用**。请遵守各平台的服务条款和当地法律法规，尊重原作者的版权，不要用于商业用途或二次分发。平台风控与接口随时可能变化，脚本也可能随之失效，请以实际运行为准。
