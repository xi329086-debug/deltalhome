+++
title = 'Hugo 博客使用指南：写作、预览与发布'
date = 2026-12-16T20:00:00+08:00
draft = false
tags = ['Hugo', '教程']
categories = ['教程']
summary = '如何新建文章、本地预览、调整配置，以及把静态站点部署上线。'
showToc = true
+++

这篇文章介绍这个博客的日常用法：怎么写作、怎么本地预览、怎么改配置，以及最后怎么发布到公网。

## 目录结构

```text
blog/
├── hugo.toml          # 站点配置（标题、菜单、主题参数）
├── content/
│   ├── posts/         # 文章目录，所有文章都放这里
│   ├── archives.md    # 归档页
│   └── search.md      # 搜索页
├── themes/PaperMod/   # 主题文件
├── static/            # 静态资源（图片等，原样复制到站点根目录）
└── public/            # 构建产物（自动生成，不要手动改）
```

## 新建文章

在站点根目录（`blog/`）下执行，或者直接双击项目根目录的 `新建文章.bat`：

```bash
../tools/hugo/hugo.exe new content posts/my-second-post.md
```

也可以使用带标题的 PowerShell 脚本：

```powershell
./scripts/new-post.ps1 -Title "我的第二篇文章" -Slug "second-post"
```

文章开头是 Front Matter（元信息），常用字段如下：

| 字段 | 说明 |
| --- | --- |
| `title` | 文章标题 |
| `date` | 发布日期，格式 `2026-12-17T20:00:00+08:00` |
| `draft` | `true` 为草稿，默认不发布；本地预览时可加 `-D` 显示 |
| `tags` | 标签列表 |
| `categories` | 分类列表 |
| `summary` | 列表页显示的摘要 |
| `showToc` | 是否在本篇显示目录 |

## 本地预览

在项目根目录双击 `启动博客.bat`，或在 `blog/` 下执行：

```bash
../tools/hugo/hugo.exe server -D
```

浏览器打开 <http://localhost:1313/> 即可预览。保存文件后页面会自动刷新，修改配置也会实时生效。预览时按 `Ctrl + C` 停止服务。

## 写 Markdown 的小提示

- 标题用 `##`，Hugo 会自动把它收进文章目录。
- 图片放到 `static/images/` 下，文章中用 `![描述](/images/xxx.png)` 引用。
- 插入代码用三个反引号并标注语言，例如 ```` ```python ````，会有语法高亮和复制按钮。
- 支持直接写少量 HTML，例如用 `<mark>` 高亮文字。

## 生成静态文件

```bash
../tools/hugo/hugo.exe --gc --minify
```

生成的站点在 `blog/public/` 目录中，里面全是 HTML、CSS 和 JS，可以直接扔到任何静态托管上。

## 部署上线

1. 把 `hugo.toml` 里的 `baseURL` 改成你的真实域名。
2. 任选一种托管方式：
   - **GitHub Pages**：把仓库推到 GitHub，用 Actions 自动构建（Hugo 官方有现成工作流）。
   - **Cloudflare Pages / Vercel / Netlify**：关联仓库，构建命令填 `hugo --minify`，输出目录填 `public`，并设置环境变量 `HUGO_VERSION`。
   - **自己的服务器**：把 `public/` 上传到 Nginx 的站点目录即可。

祝折腾顺利！
