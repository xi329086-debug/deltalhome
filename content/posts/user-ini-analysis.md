+++
title = '浅析.user.ini的利用'
date = 2026-12-22T10:05:00+08:00
draft = false
categories = ['学习笔记']
summary = '.user.ini 是 PHP 自 5.3.0 起支持的目录级配置文件：仅在 CGI / FastCGI（含 PHP-FPM）下生效，不限于 Apache，Nginx 启用 FastCGI 同样适用；常用的 auto_prepend_file / auto_append_file 相当于一次文件包含，但要求同目录下存在 .php 文件。'
showToc = true
+++

`.user.ini` 是 PHP 自 5.3.0 起支持的目录级配置文件。这里把它生效的环境、常用的配置项以及实际利用时的局限整理一下。

## 生效环境

仅 CGI / FastCGI（含 PHP-FPM）SAPI 会处理 `.user.ini`。

它的使用范围很广，不仅限于 Apache 服务器，同样适用于 Nginx 服务器——只要服务器启用了 FastCGI 模式即可（通常非线程安全模式使用的就是 FastCGI 模式）。

## 应用实例

PHP 配置项中有两个配置可以起到作用：

```ini
auto_prepend_file = <file_name>     // 包含在文件头
auto_append_file = <file_name>      // 包含在文件尾
```

这两个配置项的作用相当于一次文件包含：`auto_prepend_file` 在文件头包含指定文件，`auto_append_file` 在文件尾包含指定文件。

## 局限

在 `.user.ini` 中使用这条配置，指的是在同目录下的其他 `.php` 文件中包含配置所指定的文件，也就是说需要该目录下存在 `.php` 文件。

通常在文件上传中，一般是专门有一个目录用来存放图片，可能小概率会存在 `.php` 文件——这正是利用 `.user.ini` 时需要注意的前提。
