<div align="center">

# Norna 的笔记

读开源的 bug 笔记、一份人工智能入门笔记、一个自己写的 Agent，和 Windows 上撞过的坑

<a href="https://juejin.cn/user/2433681778278539"><img alt="掘金" src="https://img.shields.io/badge/%E6%8E%98%E9%87%91-1E80FF?style=flat-square&logo=juejin&logoColor=white" height="26"></a>
<a href="https://www.zhihu.com/people/50-96-91-56-89"><img alt="知乎" src="https://img.shields.io/badge/%E7%9F%A5%E4%B9%8E-0084FF?style=flat-square&logo=zhihu&logoColor=white" height="26"></a>
<a href="https://blog.csdn.net/MsterNZ"><img alt="CSDN" src="https://img.shields.io/badge/CSDN-FC5531?style=flat-square&logo=csdn&logoColor=white" height="26"></a>

</div>

读开源项目的 bug 修复、读别人的 PR 时，我会把想不通的地方写下来。这些补丁大多很短：一个 `+1`、删掉的五行、一层 `try/finally`。可要讲清它为什么非这样改不可，往往得绕一大圈，翻论文、写复现、找反例。我也写错过，错了就在原文后面补上更正。

另外几类东西也放在这里：一份从定义讲到本机部署的人工智能笔记，最近几个月做的一个桌面 Agent——「言」，还有 Windows 上撞过的环境问题——终端、解释器、编码、行尾与命令别名。

## 专栏

<table width="100%">
<tr>
<td width="88" align="center" valign="middle"><a href="专栏/开源项目.md"><img src="assets/collections/trace.svg" width="56"></a></td>
<td valign="middle">

**[开源项目 bug 追踪与复现](专栏/开源项目.md)** · 47 篇<br>
<sub>8 个主题：从 PDF 对象语到 SQL 投影，每篇中英双语，多数配一个能跑的复现工程</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="middle"><a href="专栏/人工智能学习笔记.md"><img src="assets/collections/ai.svg" width="56"></a></td>
<td valign="middle">

**[人工智能学习笔记](专栏/人工智能学习笔记.md)** · 9 篇<br>
<sub>从 AI 是什么到在本机跑起一个模型：六章一条线，另附术语表；2026-11-07 起在 CSDN 连载</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="middle"><a href="专栏/言.md"><img src="assets/collections/yan.svg" width="56"></a></td>
<td valign="middle">

**[言](专栏/言.md)** · 12 篇<br>
<sub>一个人写的桌面 Agent：对照、介绍、自举、内联可视化、记忆并发、一张图与本地部署调参；6 篇发于 CSDN</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="middle"><a href="专栏/Windows环境.md"><img src="assets/collections/env.svg" width="56"></a></td>
<td valign="middle">

**[Windows 环境](专栏/Windows环境.md)** · 18 篇<br>
<sub>Windows 上的读脚本与写文件编码、解释器、终端、行尾、命令别名、执行策略、下载进度、环境变量、码页、备份退出码、zip 文件名编码与条目分隔符、路径长度上限、路径通配符、JSON 序列化深度与数字类型、CSV 空行：每次都是先撞上，再回头把机制查清，附能跑的自查脚本</sub>

</td>
</tr>
</table>

CSDN 专栏：[开源项目 bug 追踪与复现](https://blog.csdn.net/MsterNZ/category_13222799.html) · [人工智能学习笔记](https://blog.csdn.net/MsterNZ/category_13223745.html) · [言——轻量化智能体](https://blog.csdn.net/MsterNZ/category_13227034.html) · [Windows环境](https://blog.csdn.net/MsterNZ/category_13231626.html) · [部署调参](https://blog.csdn.net/MsterNZ/category_13231627.html)

## 复现代码

每个专题文件夹里都有一个能跑的小工程：两版源码并排、同一份输入喂进去，看修前修后差在哪。共 39 个，怎么跑写在各自的 README 里。

[全部工程与它们跑出来的东西 →](复现代码.md)
