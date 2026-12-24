+++
title = '[网鼎杯 2020 朱雀组]Nmap'
date = 2026-12-24T21:00:00+08:00
draft = false
categories = ['CTFwriteup']
summary = '网鼎杯 2020 朱雀组的一道命令注入题：页面是个在线 nmap 扫描器，输入 127.0.0.1 能正常扫出 80 端口；试 127.0.0.1;ls 只回显 Host maybe down，而在分号前加一个空格后，主机名里出现了反斜杠（127.0.0.1 \;），说明后端把 escapeshellarg() 和 escapeshellcmd() 叠在一起用。利用两层转义拆掉引号边界，构造 -iL /flag -oN flag.txt 的注入参数，让 nmap 把 /flag 当目标列表读取，解析失败的报错写进 Web 目录的 flag.txt，访问 /flag.txt 拿到 flag。'
showToc = true
+++

这是一道拿 nmap 当跳板的命令注入题：页面本身只提供了一个「输入主机 / IP → 扫描」的表单，真正的突破口在于后端把用户输入拼进 nmap 命令之前，叠加使用了 `escapeshellarg()` 和 `escapeshellcmd()` 两个转义函数。

## 页面是在线 nmap

打开题目，页面标题是 Nmap，一个输入框加一个 Scan 按钮，下面还有一个「View existing results」：

![题目页面：输入主机或 IP 地址的扫描表单](/images/posts/wdctf2020-nmap/01-scan-page.png)

输入 `127.0.0.1` 点 Scan，页面返回了扫描结果：Hostname 是 `localhost (PTR)`，80 端口 open：

![输入 127.0.0.1 的扫描结果：本地主机，80 端口开放](/images/posts/wdctf2020-nmap/02-scan-127-result.png)

能正常扫描，说明页面确实把输入当成扫描目标交给了 nmap。

## 直接拼命令：`127.0.0.1;ls` 行不通

先按最普通的命令注入试一下，在主机名后面用分号接一条 `ls`：

```text
127.0.0.1;ls
```

页面只回了一句：

![输入 127.0.0.1;ls 后页面只回显 Host maybe down](/images/posts/wdctf2020-nmap/03-semicolon-host-down.png)

`Host maybe down` 是 nmap 的提示：整个 `127.0.0.1;ls` 被当作一个主机名去解析了，分号没有起到命令分隔的作用——说明后端对输入做了转义，`;` 没能逃出去。

## 分号前加空格：主机名里露出了 `\;`

换个写法，在分号前面加一个空格：

```text
127.0.0.1 ;
```

![输入 127.0.0.1 空格分号 后的扫描结果，Hostname 一栏多出 127.0.0.1 \; (user)](/images/posts/wdctf2020-nmap/04-space-semicolon-backslash.png)

结果页的 Hostname 一栏多了一条：

```text
Hostname: 127.0.0.1 \; (user)
```

分号前面多了一个反斜杠 `\`。这个反斜杠不是我们输入的，而是后端转义留下的痕迹。

结合常见的写法，可以猜测后端大概是：

```php
$host = escapeshellcmd(escapeshellarg($host));
```

`escapeshellarg()` 负责把输入包成一个参数，`escapeshellcmd()` 负责转义整条命令里的元字符；两者叠加时，`escapeshellarg()` 为单引号留下的 `\` 和落单引号会被 `escapeshellcmd()` 再转义一次，引号边界就被拆开了（原理见 [escapeshellarg() + escapeshellcmd() 之殇](/posts/escapeshellarg-escapeshellcmd/)）。后端真正执行的命令大致是：

```bash
nmap -Pn -T4 -F --host-timeout 1000ms -oX xml/xxxxx <转义后的输入>
```

也就是说，只要构造合适的输入，就能在这条命令后面「接」上自己的 nmap 参数。

## 构造 payload：让 nmap 自己读出 flag

思路是让注入的内容变成 nmap 的独立参数。按照前一篇的结论，在 payload 的首尾各放一个单引号，并在单引号和内容之间各加一个空格：

```text
' -iL /flag -oN flag.txt '
```

经过两层转义后：

```text
' -iL /flag -oN flag.txt '

    ↓ escapeshellarg()
''\'' -iL /flag -oN flag.txt '\'''

    ↓ escapeshellcmd()
''\\'' -iL /flag -oN flag.txt '\\'''
```

交给 shell 之后，真正拆出来的参数依次是：

```text
\   -iL   /flag   -oN   flag.txt   \\
```

首尾多出来的 `\` 和 `\\` 被空格隔开，只是两个无关紧要的参数；中间几个才是重点：

- `-iL /flag`：把 `/flag` 的内容当作「待扫描目标列表」，nmap 逐个解析里面的内容。flag 那串 `flag{...}` 显然不是合法主机名，nmap 解析失败，会把原文直接打进报错：`Failed to resolve "flag{...}"`；
- `-oN flag.txt`：把这次扫描的结果写到 `flag.txt`。nmap 的工作目录通常就是 Web 根目录（例如 `/var/www/html/`），所以这个文件可以直接通过浏览器访问到。

把 payload 交给页面的输入框，然后访问：

```text
http://<靶场地址>/flag.txt
```

报错信息里的 `flag{...}` 就是答案。

## 小结

- 页面能正常扫描、回显里又能看到输入被转义后的「残影」（`127.0.0.1 \;`）时，多半是 `escapeshellarg()` / `escapeshellcmd()` 在起作用；
- 两个函数叠在同一份输入上时，`escapeshellarg()` 为单引号引入的 `\` 与落单引号会被 `escapeshellcmd()` 二次转义，引号边界被拆开，参数逃逸；
- 构造 payload 时用「单引号 + 空格」开头、「空格 + 单引号」结尾，让残留的反斜杠被空格隔成独立参数，中间的内容就会成为 nmap 的有效参数；
- nmap 的 `-iL` 可以把文件内容当目标列表读取，`-oN` 可以把结果写到文件；读 `/flag` 让报错带出 flag，写 `flag.txt` 到 Web 目录，再用浏览器访问就能拿到。
