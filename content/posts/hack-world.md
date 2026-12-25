+++
title = '[CISCN2019 华北赛区 Day2 Web1]Hack World 布尔盲注'
date = 2026-12-25T22:20:00+08:00
draft = false
categories = ['CTFwriteup']
summary = 'CISCN2019 华北赛区的一道 SQL 注入题：输入框只收一个 id，or、and、union、空格、分号全被 WAF 拦成 SQL Injection Checked；但异或 ^、括号和 select/substr/ascii 都还能用。用 1^0 和 1^1 确认真假回显后，用 0^(条件) 把任意条件映射成 Hello 或 Error，再写 Python 脚本二分 ASCII 码逐位盲注出 flag。'
showToc = true
+++

这是一道很经典的 SQL 盲注题：输入框只让你填一个 id，但 WAF 把常用的注入关键字都拦了，最后靠异或 `^` 做布尔盲注，写脚本逐位把 flag 猜出来。

## 题目页面只收一个 id

打开题目，页面提示很直白：

![题目首页：All You Want Is In Table 'flag' and the column is 'flag'，下面只有一个输入框](/images/posts/hack-world/01-challenge-page.png)

`All You Want Is In Table 'flag' and the column is 'flag'`——flag 就在 `flag` 表的 `flag` 列里；`Now, just give the id of passage`——要我们给出 passage 的 id。

## 试几个 id 看回显

先按提示依次试 0、1、2、3、4：

- `0` → `Error Occured When Fetch Result.`
- `1` → `Hello, glzjin wants a girlfriend.`
- `2` → `Do you want to be my girlfriend?`
- `3` 和 `4` → `Error Occured When Fetch Result.`

只有 1 和 2 有正常回显，其余都是 Error。先不管它俩对应什么，至少页面对不同输入有明显不同的回显，这就给后面的布尔盲注留了口子。

## 判断注入类型

要求输入的是 id，推测是数字型，再验证一下：

- 输入 `1'` → 回显 `bool(false)`，引号把 SQL 语句搞坏了；
- 输入 `2/2` → 回显的是 1 的结果，说明输入被当成表达式算出了 1。

基本可以确定是数字型注入，不需要单引号闭合。

## 探黑名单

接下来试探哪些东西被过滤了：

- 带 `or`、`union`、`and`、空格、`;` 的输入，一律返回 `SQL Injection Checked`；
- `^`、`()`、`select`、`substr`、`ascii`、`if` 则返回 `bool(false)` 或者正常回显，说明没有被拦。

联合注入、堆叠注入、报错注入都被 WAF 堵死了，但异或 `^` 没被拦，括号和几个常用函数也还在，于是锁定**布尔盲注**。空格被过滤，就用括号代替空格，比如 `select(flag)from(flag)`；`and`、`or` 被过滤，就用 `^` 代替。

## 真假探针：用异或区分 Hello 和 Error

分别输入 `1^0` 和 `1^1`：

![输入 1^0，页面回显 Hello, glzjin wants a girlfriend.](/images/posts/hack-world/02-xor-1-0-hello.png)

![输入 1^1，页面回显 Error Occured When Fetch Result.](/images/posts/hack-world/03-xor-1-1-error.png)

`1^0 = 1` 回显 Hello，`1^1 = 0` 回显 Error，两种结果在页面上区别非常清晰。于是把常量换成任意 SQL 条件：`0^(条件)`——条件为真时 `0^1 = 1` 回显 Hello，条件为假时 `0^0 = 0` 回显 Error。这样一来，任何一个 SQL 问题都能被换成 Hello / Error 的二选一。

## 构造盲注 payload

比如：

```text
0^(ascii(substr((select(flag)from(flag)),1,1))>0)
```

它判断的是 flag 第 1 个字符的 ASCII 码是否大于 0，恒为真，页面回显 Hello。整句没有空格：`select(flag)from(flag)` 用括号隔开关键字，`^` 代替 `and`/`or`。手工逐个字符试太慢，接下来交给 Python 脚本，按 ASCII 码逐位判断。

## Python 逐位盲注脚本

脚本的思路很简单：

1. 用 `requests.Session()` 复用连接，每次 POST `id=<payload>`；
2. `ask(condition)` 发送 `0^(condition)`，页面里包含 `Hello` 就当作真，否则为假；
3. 每一位字符在 ASCII 32~126 之间二分，最多 7 次请求就能确定一个字符；
4. `substr` 超出长度时返回 NULL，条件恒假，区间会收敛到 32（空格），读到空格或 `}` 就结束；
5. 遇到 429 限流或网络异常时按递增间隔重试，避免把失败误判成假。

核心部分就是这几行：

```python
def ask(condition):
    """用 ^ 把布尔条件映射为 id=1(真) 或 id=0(假)。"""
    return is_true(f"0^({condition})")

cond = f"ascii(substr((select(flag)from(flag)),{pos},1))>{mid}"
if ask(cond):
    lo = mid + 1
else:
    hi = mid
```

用法：先 `pip install requests`，把脚本顶部的 `URL` 改成自己的靶机地址，然后 `python hack_world_exp.py`，终端会逐位打印字符直到读出完整 flag。

## 脚本下载

<div class="essay-callout">
<p>Python 脚本下载：<a href="/files/hack_world_exp.py" download><strong>hack_world_exp.py</strong></a>（右键「链接另存为」也可以）</p>
<p class="essay-callout-note">依赖 requests，仅用于授权 CTF 靶场环境；运行前记得把 <code>URL</code> 换成自己的靶机地址。</p>
</div>

## 小结

- 数字型注入可以用 `1'` 看报错、用 `2/2` 看是否被当作表达式，两个小测试就能确认；
- `or`、`and`、空格、`;` 被拦时别急着放弃：`^` 异或、括号以及 `select`/`substr`/`ascii` 往往还活着；
- `0^(条件)` 把任意条件映射成 1（Hello）/ 0（Error），回显清晰，很适合脚本化二分盲注；
- 空格过滤可以用括号绕过，比如 `(select(flag)from(flag))`。
