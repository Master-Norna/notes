<div align="center">

# Norna 的笔记

读开源项目时写下的笔记，原稿和复现代码都先放在这里

<a href="https://juejin.cn/user/2433681778278539"><img alt="掘金" src="https://img.shields.io/badge/%E6%8E%98%E9%87%91-1E80FF?style=flat-square&logo=juejin&logoColor=white" height="26"></a>
<a href="https://www.zhihu.com/people/50-96-91-56-89"><img alt="知乎" src="https://img.shields.io/badge/%E7%9F%A5%E4%B9%8E-0084FF?style=flat-square&logo=zhihu&logoColor=white" height="26"></a>
<a href="https://blog.csdn.net/MsterNZ"><img alt="CSDN" src="https://img.shields.io/badge/CSDN-FC5531?style=flat-square&logo=csdn&logoColor=white" height="26"></a>

</div>

我读开源项目的 bug 修复时，会把想不通的地方写下来，攒成了这里的笔记。这些补丁大多很短：一个 `+1`、删掉的五行、一层 `try/finally`。可要讲清它为什么非这样改不可，往往得绕一大圈，翻论文、写复现、找反例。我也写错过，错了就在原文后面补上更正。

## 文章

<table>
<tr>
<td width="88" align="center" valign="top"><a href="调色板查找_pypdf/pypdf_调色板查找_中文版.md"><img src="调色板查找_pypdf/assets/icon.svg" width="64"></a></td>
<td valign="top">

**[pypdf 7.2.0 的 /Indexed 图：hival 999 抛 ValueError，CMYK base 变成 12,428 B 的 TIFF](调色板查找_pypdf/pypdf_调色板查找_中文版.md)**

7.2.0 里那次把查找表限到 255 的安全修复，顺手把调色板处理搬进了新函数。搬运留下两处：认不出的 base 让 `nb` 归零，切片把查找表截成空字节串，长度检查用同一个乘积，`0 != 0` 放行，`putpalette()` 在已经转成 RGB 的图上抛 `ValueError: illegal image mode`；另一处让 CMYK base 的图从 190 字节的 PNG 变成 12,428 字节的未压缩 TIFF。两个修复在四天后先后合入，至今没发版，退到 7.1.1 可以避开。

<sub>2026-12-01 · [English](调色板查找_pypdf/pypdf_Indexed_Palette_Lookup_EN.md)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="中文路径_ralphex/ralphex_中文计划路径_中文版.md"><img src="中文路径_ralphex/assets/icon.svg" width="64"></a></td>
<td valign="top">

**[计划文件叫 `修复登录.md`，ralphex v1.7.0 在动手之前停住](中文路径_ralphex/ralphex_中文计划路径_中文版.md)**

`core.quotePath` 开着，git 把中文计划名印成一串八进制外套 C 引号，建分支门禁逐位比，没有一个位置相同——唯一的 dirty 文件是计划自己，算成「别人的改动」，运行在动手之前中止。报错开出的解药 `git stash` 也救不了它，因为计划是 untracked。同一个比较点先后修过大小写与反斜杠，引号这种形状排在最后；修法在解析边界 unquote，git 的原始输出成了 fixture。

<sub>2026-11-28 · [English](中文路径_ralphex/ralphex_Quoted_Plan_Name_EN.md)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="停读卡死_ralphex/ralphex_SSE停读卡死_中文版.md"><img src="停读卡死_ralphex/assets/icon.svg" width="64"></a></td>
<td valign="top">

**[一个停读的 SSE 客户端冻住了 ralphex 的整个 run](停读卡死_ralphex/ralphex_SSE停读卡死_中文版.md)**

合盖的笔记本、冻住的标签页：客户端停止读取时 TCP 窗口归零，两边都不报错，go-sse 的同步分发就把整个 run、仪表盘的 5 秒心跳、所有会话的状态切换一起挂在那次 `Send` 上。这个功能的本末相抵：第一版自研 Hub 会把慢客户端的事件丢掉计个数，同一个 PR 里换成 go-sse 库，换掉的两个能力正好是这次 bug 的全部成分。修复把驱逐放回来，挪到写的 deadline 上，每次写前刷新。

<sub>2026-11-28 · [English](停读卡死_ralphex/ralphex_Stalled_SSE_Subscriber_EN.md)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="间接动作_pypdf/pypdf_间接引用动作字典_中文版.md"><img src="间接动作_pypdf/assets/icon.svg" width="64"></a></td>
<td valign="top">

**[动作字典存在间接引用里，add_action 判错了类型](间接动作_pypdf/pypdf_间接引用动作字典_中文版.md)**

动作字典以间接引用存放——对象语的合法形式，多个 producer 就这么写——`add_action()` 报类型错，报的是引用自己的类型，指向物形状全对。同一个类下标自动解引用、继承来的 `get()` 不，外层两道保险内层一道没有。第一道修完露出克隆路径的第二道：`/Next` 链以 null 收尾的文件，单是 `add_page()` 就报 `AttributeError`。6.15.0 起 16 个版本逐个 tag 核过全带，7.1.0 起修好。

<sub>2026-11-28 · [English](间接动作_pypdf/pypdf_Indirect_Action_Dictionary_EN.md)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="加法交换律_pypdf/pypdf_加法交换律_中文版.md"><img src="加法交换律_pypdf/assets/icon.svg" width="64"></a></td>
<td valign="top">

**[pypdf 7.2.0 之前，两个 PageRange 相加，还要看谁写在前面](加法交换律_pypdf/pypdf_加法交换律_中文版.md)**

`PageRange("2:0") + PageRange("2:5")` 抛 `ValueError`，同一个加法换个顺序却返回 `PageRange("2:5")`。排序只比起点，起点相同时先排谁全看谁写在左边，gap 检查参照谁的终点也就随写法走；7.2.0 给比较键补上第二个维度，起点相同时终点大的排前。我把两个固定提交的完整包放进一份复现逐文件比下来，差的只有 `pagerange.py`。

<sub>2026-11-27 · [English](加法交换律_pypdf/pypdf_PageRange_Addition_Order_EN.md)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="空方括号_ralphex/ralphex_空方括号_中文版.md"><img src="空方括号_ralphex/assets/icon.svg" width="64"></a></td>
<td valign="top">

**[`[]string` 写在计划里，ralphex 把这行当成做完了](空方括号_ralphex/ralphex_空方括号_中文版.md)**

`- [ ] convert []string to []T in the callers` 这一项还没勾，ralphex 第一轮就跑完，进了 code review。判据是一条正则，字符类后面多了个问号，空的 `[]` 也算格式示例；它本来是 #222 用来堵死循环的。v1.7.0 仍是最新版，`s[x]`、`mark all tasks [x]` 同样会被跳过；仓库自己的计划里数出 16 行这种任务，逐行放回未勾选跑两版，41 分钟后维护者把整块豁免删掉了。

<sub>2026-11-23 · [English](空方括号_ralphex/ralphex_Empty_Brackets_EN.md)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="格式尾随换行_jsonschema/jsonschema_尾随换行_中文版.md"><img src="格式尾随换行_jsonschema/assets/icon.svg" width="64"></a></td>
<td valign="top">

**[`http://foo.bar/\n` 过了 jsonschema 的格式校验，`urllib` 却把它当成另一个地址](格式尾随换行_jsonschema/jsonschema_尾随换行_中文版.md)**

官方测试套件在 8 月到 9 月给七个 `format` 逐个补了「尾随换行是非法值」的用例，jsonschema 4.26.0 和 main 上七条全判合法。它自己没有写这些格式的语法，三条委托链分别落在 `rfc3339-validator`、`rfc3987`、`fqdn`，收尾都是 `$`——在 Python 里，`$` 停在末尾换行之前。三个包的发布版文件收在一个零依赖工程里，发布版与加一行守卫之后的两组结果并排跑。

<sub>2026-11-21 · [English](格式尾随换行_jsonschema/jsonschema_Trailing_Newline_Format_EN.md)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="top吞投影_sqlglot/sqlglot_列名叫top投影被读成LIMIT_中文版.md"><img src="top吞投影_sqlglot/assets/icon.svg" width="64"></a></td>
<td valign="top">

**[列名叫 `top`，sqlglot 把投影读成了 LIMIT](top吞投影_sqlglot/sqlglot_列名叫top投影被读成LIMIT_中文版.md)**

`SELECT top, x FROM t` 解析完，投影空了，`x` 成了 LIMIT 的行数，snowflake、oracle、tsql、teradata、redshift 五个方言都是。我把它报成 issue，维护者五小时四十五分钟后合并了方言层的守卫；我提的 retreat 补丁与 base 层剩下的三个方言还在另一个 issue 里等。15 个形状 × 2 版摆在一起逐格对照。

<sub>2026-11-21 · [English](top吞投影_sqlglot/sqlglot_Column_Named_top_Read_as_LIMIT_EN.md)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="忽略标记_skylos/skylos_忽略标记_中文版.md"><img src="忽略标记_skylos/assets/icon.svg" width="64"></a></td>
<td valign="top">

**[引号里的 `skylos: ignore`，让一条 HIGH 告警消失了](忽略标记_skylos/skylos_忽略标记_中文版.md)**

发布命令写在 `name` 里，引号中夹一段 `skylos: ignore`，一条 HIGH 就没了。忽略标记只在锚行和它上一行里按字面量搜，真正的 YAML 注释和引号里的文字在它眼里一样——而前一笔修复把 D340 的锚上移到 `run:` 键，窗口跟着上移，`name` 正好落进来。三版、12 份 workflow 摆在一起逐格对照。

<sub>2026-11-17 · [English](忽略标记_skylos/skylos_Quoted_Ignore_Marker_EN.md)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="漏扫_skylos/skylos_漏扫_中文版.md"><img src="漏扫_skylos/assets/icon.svg" width="64"></a></td>
<td valign="top">

**[`MATCH(` 少一个空格，skylos 跳过了 8 条安全规则，其中 5 条 HIGH](漏扫_skylos/skylos_漏扫_中文版.md)**

`MATCH(` 少一个空格，整支 Python 安全扫描就不跑。预筛拿三个带空格的字面量决定要不要进规则，规则自己的正则用 `\s*` 什么都认——同一个 PR 里两处各写一份词表。我把父版、第一版 hint、合并版摆在一起，11 种拼写逐个过一遍，又在 PyPI 的 5.6.0 / 5.7.0 / 5.9.0 上各跑一遍同一对文件，顺带量了第一版在长空格串上的回溯。

<sub>2026-11-17 · [English](漏扫_skylos/skylos_Missing_Space_Skips_Scan_EN.md)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="图像缓冲_pypdf/pypdf_图像缓冲区按名字长度_中文版.md"><img src="图像缓冲_pypdf/assets/icon.svg" width="64"></a></td>
<td valign="top">

**[一张 4 MB 的 TIFF，pypdf 只当它占了 1 MB](图像缓冲_pypdf/pypdf_图像缓冲区按名字长度_中文版.md)**

pypdf 7.0.0 判断一张图要占多少内存，拿模式名的长度当每个像素的字节数。4 MB 的 32 位 TIFF 被记成 1 MB 放行，2 KB 的 16 位 PNG 被记成 4 MB 拒绝——20 个模式里 13 个对不上，8 个低 5 个高。修法不再列表，改成问 Pillow 这个模式有几个带。我把两版各 60 个文件的包放进一份复现，`--mem` 逐个模式量 Pillow 实际分配多少字节。

<sub>2026-11-15 · [English](图像缓冲_pypdf/pypdf_Image_Buffer_Bytes_per_Pixel_EN.md)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="空裁剪框_pypdf/pypdf_空裁剪框_中文版.md"><img src="空裁剪框_pypdf/assets/icon.svg" width="64"></a></td>
<td valign="top">

**[裁剪框写着 null，为什么另外三个框也读不出来](空裁剪框_pypdf/pypdf_空裁剪框_中文版.md)**

一个只写了 `/CropBox null` 的页面，读 `/TrimBox` 会抛 `got NullObject`；先读一次 `page.cropbox`，这一句又过去了。空值让回退链停在 `/CropBox` 这一格，而读取会把结果写回页面字典——绕过不是修好了，是 null 被数组盖住了。我把八个用例各开一个进程，让每一行都从「文件里写着 null」开始。

<sub>2026-11-13 · [English](空裁剪框_pypdf/pypdf_Null_CropBox_Fallback_EN.md)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="缓存没落盘_skylos/skylos_缓存没落盘_中文版.md"><img src="缓存没落盘_skylos/assets/icon.svg" width="64"></a></td>
<td valign="top">

**[缓存文件从没写出来：一个 `.json` 被当成目录用了](缓存没落盘_skylos/skylos_缓存没落盘_中文版.md)**

同一个依赖连跑两次扫描，`cache_hits` 一直是 0，盘上也找不到缓存文件。数据文件名被交给了按目录处理的锁，锁把它 `mkdir` 成目录；保存函数看见同名路径是个目录，返回 `False`，调用方没看。复现用记账的假传输层连跑两遍，看请求数在哪一版才降下来。

<sub>2026-11-13 · [English](缓存没落盘_skylos/skylos_Npm_Cache_Never_Saved_EN.md)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="替换失败_pixeltable/pixeltable_替换失败_中文版.md"><img src="替换失败_pixeltable/assets/icon.svg" width="64"></a></td>
<td valign="top">

**[替换失败之后，旧表和新表都没了](替换失败_pixeltable/pixeltable_替换失败_中文版.md)**

`if_exists='replace'` 交换失败时，`finally` 把唯一一份完整导出也删掉，写进去的三行一行读不回来。修复只加了两个布尔量：临时表是不是这次建的、还需不需要留作恢复。五个注入场景两版各跑一遍，父版有三个以命名空间为空收尾。

<sub>2026-11-13 · [English](替换失败_pixeltable/pixeltable_Failed_Replace_Loses_Both_EN.md)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="Git路径_skylos/skylos_Git路径_中文版.md"><img src="Git路径_skylos/assets/icon.svg" width="64"></a></td>
<td valign="top">

**[Git 给路径加了引号，这个文件就从 review 里消失了](Git路径_skylos/skylos_Git路径_中文版.md)**

一个删掉 `@login_required` 的改动能从 skylos 的 PR 审查里整条走过去：文件在改动列表里，安全回归那一栏是空的。同一个 `git diff`，`get_changed_line_ranges` 走的是认引号、TAB 和 `/dev/null` 的解析器，`_get_per_file_diffs` 直接 `line[6:]`；引号、空格、hunk 里的假文件头、源码里的裸 CR、非 UTF-8 字节，五种形状各让后一个读错一次。5.4.0 里两处都还这么读，5.5.0 起才合回一个解析器；自查命令与版本分界在文末。

<sub>2026-11-10 · 2026-11-19 改版 · [English](Git路径_skylos/skylos_Quoted_Diff_Path_EN.md)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="跨进程结果_skylos/skylos_跨进程结果_中文版.md"><img src="跨进程结果_skylos/assets/icon.svg" width="64"></a></td>
<td valign="top">

**[20 个文件，17 个在父进程里又算了一遍](跨进程结果_skylos/skylos_跨进程结果_中文版.md)**

并行静态扫描的日志里每个文件都跟着一条 `Can't get local object '_CallableIndex.flow.<locals>.outer'`，退出码却是 0。worker 的结果里带着 `Definition` 的 `parent` 指针，一路把挂过索引的 module 拖进 pickle，而索引的 flow 缓存里有个闭包。兜底把结果救回来了，代价是每个文件两遍。

<sub>2026-11-10 · 2026-11-20 改版 · [English](跨进程结果_skylos/skylos_Pickle_Worker_Result_EN.md)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="直播双发_ralphex/ralphex_直播双发_中文版.md"><img src="直播双发_ralphex/assets/icon.svg" width="64"></a></td>
<td valign="top">

**[同一行日志，dashboard 收到了两次](直播双发_ralphex/ralphex_直播双发_中文版.md)**

`--serve` 带 watch 目录时，每行进度从 `BroadcastLogger` 和 `progress-*.txt` 各来一次；run 结束以后整个文件还会重放。修复先给 session 打个 live 标记，再让它在收尾的同一锁区里标成 loaded——`lastOffset` 故意留在 0，因为同一秒重跑会截断重写这个文件。

<sub>2026-11-10 · [English](直播双发_ralphex/ralphex_Duplicate_Live_Output_EN.md)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="pylock本地工件_pdm/pdm_pylock本地工件_中文版.md"><img src="pylock本地工件_pdm/assets/icon.svg" width="64"></a></td>
<td valign="top">

**[pylock 里写了本地 wheel，PDM 2.29.5 还是去查 DNS：离线安装直接失败](pylock本地工件_pdm/pdm_pylock本地工件_中文版.md)**

`pylock.toml` 把位置、文件名、哈希都写全了，修前的 PDM 还是去查 DNS——`path` 在读取函数里根本没人读。补上位置之后又冒出第二层：unearth 只认链接的最后一段，物理名是内容摘要时，包名和版本都推不出来。两版源码各跑一遍，四组输入摆在一起看。

<sub>2026-11-06 · [English](pylock本地工件_pdm/PDM_Pylock_Local_Artifact_EN.md)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="空值_benedict/benedict_空值丢键_中文版.md"><img src="空值_benedict/assets/icon.svg" width="64"></a></td>
<td valign="top">

**[`a=` 读回来变成没有这个键：python-benedict 0.38.0 丢掉了空串参数](空值_benedict/benedict_空值丢键_中文版.md)**

`benedict({"a": ""}).to_query_string()` 写出 `a=`，`from_query_string("a=")` 读回来却是 `{}`。四个发行版各跑一遍，这毛病从 0.37.0 起就在。正则那一侧允许 `=` 后面为空，`parse_qs` 那一侧按默认值把空值丢了；修复只给后者加了 `keep_blank_values=True`。八组输入里最意外的是同一个键出现两次：`a=&a=1` 修前得 `{'a': '1'}`，修后得 `{'a': ''}`。

<sub>2026-11-06 · [English](空值_benedict/benedict_Empty_Query_Value_EN.md)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="依赖关系_skylos/skylos_SPDX多出一条依赖边_中文版.md"><img src="依赖关系_skylos/assets/icon.svg" width="64"></a></td>
<td valign="top">

**[SPDX 里多出一条根依赖：skylos 5.4.0 把「够得着」当成了「直接声明」](依赖关系_skylos/skylos_SPDX多出一条依赖边_中文版.md)**

Yarn 工作区导出 SPDX 2.3，根包多出一条指向 `child` 的 `DEPENDS_ON`——`child` 只是 `parent` 的可选依赖，工作区从没声明过它。删掉 `_is_direct` 里 `bool(dependency_roots)` 那一项就够了：`roots` 记的是「从哪个 workspace 够得着」，`kind` 记的才是「谁声明的」。

<sub>2026-11-06 · [English](依赖关系_skylos/skylos_SPDX_Extra_Dependency_Edge_EN.md)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="覆盖输入_skylos/skylos_退出码0锁文件没了_中文版.md"><img src="覆盖输入_skylos/assets/icon.svg" width="64"></a></td>
<td valign="top">

**[skylos sbom -o Cargo.lock 退出码 0，锁文件变成了一份 SBOM](覆盖输入_skylos/skylos_退出码0锁文件没了_中文版.md)**

`skylos sbom . -o Cargo.lock` 退出 0，把 7 个包的锁文件写成了一份 CycloneDX JSON。守卫认识 11 个依赖文件名，收集器认识 24 个；差的 13 个里有 6 个是手写清单，丢了没有命令能重建。

<sub>2026-11-05 · 2026-11-21 改版 · [English](覆盖输入_skylos/skylos_Exit_Code_0_Lockfile_Gone_EN.md)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="百分号解码_epub_start/epub_中文封面404_中文版.md"><img src="百分号解码_epub_start/assets/icon.svg" width="64"></a></td>
<td valign="top">

**[中文封面为什么 404](百分号解码_epub_start/epub_中文封面404_中文版.md)**

`OEBPS/图片/封面.png` 在 ZIP 里是 23 个字节，浏览器发来的请求路径是 47 个 ASCII 字符；处理器拿这串字符去按字面找，找不到。解码要放在入口、要走在路径校验前面，而且只能做一次——`save_book_image` 那一层收到的，已经是解好的名字。

<sub>2026-11-03 · [English](百分号解码_epub_start/epub_Why_the_Chinese_Cover_404s_EN.md)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="零阈值_scrapling/scrapling_零阈值仍过滤_中文版.md"><img src="零阈值_scrapling/assets/icon.svg" width="64"></a></td>
<td valign="top">

**[阈值写 0，Scrapling 还是丢掉了同层的元素](零阈值_scrapling/scrapling_零阈值仍过滤_中文版.md)**

参考链接没有属性、候选多一个 `class`，`checks` 停在 0；旧代码把「没有可比的属性」当成「不相似」，直接返回。0.5 及更早会因此丢掉同一层的元素，v0.5.1 把这一步交回给阈值，14 行对照里只有两行变了。

<sub>2026-11-03 · [English](零阈值_scrapling/scrapling_Zero_Threshold_Still_Filters_EN.md)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="第366天_dateutil/dateutil_第366天_中文版.md"><img src="第366天_dateutil/assets/icon.svg" width="64"></a></td>
<td valign="top">

**[dateutil 4.0.0 之前，闰年的第 366 天落回 12 月 30 日](第366天_dateutil/dateutil_第366天_中文版.md)**

从 2000 年 1 月 1 日取第 366 天，dateutil 返回的还是 12 月 30 日，和第 365 天同一个日期。`yearday` 先被换算成 12 月 32 日，clamp 把它压回月末，闰年的补偿又减了一天；2000–2399 逐日枚举，97 个闰年全错在这一天。4.0.0 修好了这一格。

<sub>2026-11-03 · [English](第366天_dateutil/dateutil_Day_366_Lands_on_Dec_30_EN.md)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="负指针_pypdf/pypdf_负指针_中文版.md"><img src="负指针_pypdf/assets/icon.svg" width="64"></a></td>
<td valign="top">

**[报错是 −257，文件里写的是 −256](负指针_pypdf/pypdf_负指针_中文版.md)**

把 PDF 末尾的 `startxref` 改成 `-256`，pypdf 报的是 `negative seek value -257`。差的那 1 来自 `seek(startxref - 1)`；我顺着这个值看它流向的三个去处，2025 年那道守卫只装在其中一处，而且只认 0。

<sub>2026-11-01 · 2026-11-04 扩写 · [English](负指针_pypdf/pypdf_Negative_Startxref_EN.md)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="旋转丢元素_pottery/pottery_旋转丢元素_中文版.md"><img src="旋转丢元素_pottery/assets/icon.svg" width="64"></a></td>
<td valign="top">

**[转四步，少了一个元素](旋转丢元素_pottery/pottery_旋转丢元素_中文版.md)**

`[1, 2, 3]` 转 −4 步，标准库给 `[2, 3, 1]`，`RedisDeque` 给 `[2, 3]`；转 −6 步直接清空。切片会夹住越界的端点，裁切却按原步数算。我把长度 0–8、步数 −20–20 的 369 格逐格跑完，红格正好落在 `|n| > len`。

<sub>2026-11-01 · [English](旋转丢元素_pottery/Pottery_Rotate_Long_Steps_EN.md)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="本地时间_tomlkit/tomlkit_本地时间没有时区_中文版.md"><img src="本地时间_tomlkit/assets/icon.svg" width="64"></a></td>
<td valign="top">

**[tomlkit 写出的 07:32:00+02:00，为什么自己读不回来](本地时间_tomlkit/tomlkit_本地时间没有时区_中文版.md)**

`item(time(7, 32, tzinfo=+02:00))` 写出 `07:32:00+02:00`，交给它自己的 `parse()` 却抛 `InvalidTimeError`。TOML 的 Local Time 没有那六个字符的位置；修复只动了写出端，解析器照旧拒绝偏移。

<sub>2026-11-01 · 2026-11-04 扩写 · 2026-11-05 改写 · [English](本地时间_tomlkit/TOML_tomlkit_Local_Time_No_Offset_EN.md)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="对数定义域_nushell_math_log/nushell_math_log_中文版.md"><img src="对数定义域_nushell_math_log/assets/icon.svg" width="64"></a></td>
<td valign="top">

**[math log 底数取 1 返回 inf：Nushell 0.116.1 放过了 1、∞ 和 NaN](对数定义域_nushell_math_log/nushell_math_log_中文版.md)**

`2 | math log 1` 返回 `inf`，`2 | math log inf` 返回 `0.0`，两条都不报错。我的首稿补上了 1 和 NaN，review 却指出同一个判据还漏着正无穷；输入那一侧的 NaN 漏法相同，只是守卫的方向反了。我把三版提取出来跑完 144 对。

<sub>2026-10-31 · [English](对数定义域_nushell_math_log/Nushell_Math_Log_Domain_EN.md)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="字节删除_nushell_bytes/nushell_bytes_remove_中文版.md"><img src="字节删除_nushell_bytes/assets/icon.svg" width="64"></a></td>
<td valign="top">

**[bytes remove --end 没找到模式，nushell 删掉了开头的一段字节](字节删除_nushell_bytes/nushell_bytes_remove_中文版.md)**

`0x[10 11 12 13] | bytes remove --end 0x[AA BB]` 没找到模式，返回的却是 `0x[11 12 13]`：第一个字节没了。两年前那次修复只挡住了 panic，没有把扫描跳过的前缀补回来。我的首稿把结果修对了，review 却要求把那条已经出过两次问题的游标整个换掉。

<sub>2026-10-31 · [English](字节删除_nushell_bytes/Nushell_Bytes_Remove_Prefix_Loss_EN.md)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="子目录定位_pdm/pdm_锁文件叫child打开却是parent_中文版.md"><img src="子目录定位_pdm/assets/icon.svg" width="64"></a></td>
<td valign="top">

**[锁文件里叫 child，打开却是 parent](子目录定位_pdm/pdm_锁文件叫child打开却是parent_中文版.md)**

锁文件里的名字还是 `child`，归档哈希也没变；把它重新读进来，元数据却来自同一个 ZIP 根目录的 `parent`。十月最后一周，这条导出路线上补了三处——入口、读入端的哈希、写出端的目录。我按它们发生的顺序把真实 PDM 跑了一遍，看那两行补丁接回的是哪一段。

<sub>2026-10-31 · [English](子目录定位_pdm/PDM_Lockfile_Subdirectory_EN.md)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="PDF注释_pypdf/pypdf_注释不再压垮栈_中文版.md"><img src="PDF注释_pypdf/assets/icon.svg" width="64"></a></td>
<td valign="top">

**[注释不再压垮栈，为什么普通对象又多绕了一次？](PDF注释_pypdf/pypdf_注释不再压垮栈_中文版.md)**

前面多放一些注释，pypdf 连后面的 42 都读不到。我的初稿用循环修好了递归，按 review 抽出公共工具后，却碰到了另一份优化留下的调用预算。我把三版放在一起，追到函数入口和流指针，看两份改动怎样把各自的理由都留在代码里。

<sub>2026-10-31 · [English](PDF注释_pypdf/pypdf_注释不再压垮栈_EN.md)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="后端参数_pathspec/pathspec_装了加速库规则却不认了_中文版.md"><img src="后端参数_pathspec/assets/icon.svg" width="64"></a></td>
<td valign="top">

**[装了加速库，同一条规则却不认了](后端参数_pathspec/pathspec_装了加速库规则却不认了_中文版.md)**

同一条忽略大小写的正则，装上原生加速库后，匹配反而从 True 变成 False。我的初稿靠退回 Python 修好了答案，维护者却要求让能表达的参数继续走原生后端；改版期间，另一份补丁又先合入了重叠的加固。我把三版放在一起，不只看答案，也看它究竟选了哪个引擎。

<sub>2026-10-31 · [English](后端参数_pathspec/pathspec_装了加速库规则却不认了_EN.md)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="日期差_nushell_datetime/nushell_负天数消失以后_中文版.md"><img src="日期差_nushell_datetime/assets/icon.svg" width="64"></a></td>
<td valign="top">

**[负天数消失以后，review 又找到了一个问题](日期差_nushell_datetime/nushell_负天数消失以后_中文版.md)**

1 月 31 日到 3 月 1 日，Nushell 算出「1 个月 −2 天」。我的初稿消掉了负号，review 却发现它把原来正确的「28 天」换成了「1 个月」。我把修复前、送审版和最终版一起留下，看一个补丁如何既修正错误，又不改掉原来的约定。

<sub>2026-10-30 · [English](日期差_nushell_datetime/nushell_负天数消失以后_EN.md)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="转义往返_tomlkit/tomlkit_自己写的TOML读不回_中文版.md"><img src="转义往返_tomlkit/assets/icon.svg" width="64"></a></td>
<td valign="top">

**[追加一个引号，自己写出的 TOML 自己读不回](转义往返_tomlkit/tomlkit_自己写的TOML读不回_中文版.md)**

tomlkit 为保真给每个字符串存两份：逻辑值和源文本。给值追加一个引号，值是对的，序列化出来却成了它自己的解析器都读不回的 TOML。2022 年那行拼接保住了左半边，右半边这一洞开了四年，直到 #612 把普通文本也领过转义那道刷子。

<sub>2026-10-29 · [English](转义往返_tomlkit/TOML_tomlkit_Cannot_Read_Back_EN.md)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="导入排序语义_isort/isort_noqa去哪了_中文版.md"><img src="导入排序语义_isort/assets/icon.svg" width="64"></a></td>
<td valign="top">

**[isort 格式化一遍，两条 F401 回来了](导入排序语义_isort/isort_noqa去哪了_中文版.md)**

一行挂着 `# noqa: F401` 的导入，过一遍 isort 注释就没了，flake8 当场报出两条 F401。我沿着注释在 isort 内部走的路找到了那个出口：十来种折行模式里，只有 grid 的注释全靠折行分支接住，语句不超宽就没人管它。

<sub>2026-10-29 · [English](导入排序语义_isort/Isort_Two_F401s_Are_Back_EN.md)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="锁文件哈希_pdm/pdm_锁文件里的哈希去哪了_中文版.md"><img src="锁文件哈希_pdm/assets/icon.svg" width="64"></a></td>
<td valign="top">

**[锁文件里明明有哈希，PDM 为什么说没有？](锁文件哈希_pdm/pdm_锁文件里的哈希去哪了_中文版.md)**

`pylock.toml` 里有哈希，导出 requirements 却说没有；换成导出 pylock，命令成功了，哈希却丢了。我沿着“写出 → 读入 → 再导出”跑了一遍，发现两种结果都从同一个空列表开始。七行修复补在读入处，而不是两个出口。

<sub>2026-10-29 · [English](锁文件哈希_pdm/PDM_Archive_Hashes_Roundtrip_EN.md)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="取消与背压_anyio/anyio_取消接收与背压_中文版.md"><img src="取消与背压_anyio/assets/icon.svg" width="64"></a></td>
<td valign="top">

**[receive 取消了，TCP 为什么还在读？](取消与背压_anyio/anyio_取消接收与背压_中文版.md)**

给 `receive()` 套一个超时，超时后把连接留着下回再用，这是很常见的写法。可在修复前的 AnyIO 里，超时退出的只是这一次等待，底层 transport 还在读，对端发来的数据一直往 Python 的队列里堆。我用真实的 TCP 连接把修复前后两版各跑了一遍，看那 4 MiB 数据分别去了哪里。

<sub>2026-10-28 · [English](取消与背压_anyio/AnyIO_Cancelled_Receive_Backpressure_EN.md)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="拥塞控制_cubic/cubic_持久拥塞_ssthresh_二次削减_中文版.md"><img src="拥塞控制_cubic/assets/icon.svg" width="64"></a></td>
<td valign="top">

**[CUBIC：同一个窗口，乘了两遍 0.7](拥塞控制_cubic/cubic_持久拥塞_ssthresh_二次削减_中文版.md)**

quinn 遇到持久拥塞时，把已经乘过 0.7 的窗口又乘了一遍，`ssthresh` 成了原窗口的 0.49 倍（没碰到最小窗口下限时）。修复删掉了五行代码。要讲清这五行为什么该删，得先分清 `cwnd` 和 `flight_size`。

<sub>2026-10-27 · [English](拥塞控制_cubic/Cubic_Persistent_Congestion_Second_Cut_EN.md)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="方差稳定性_nushell_variance/nushell_math_variance_中文版.md"><img src="方差稳定性_nushell_variance/assets/icon.svg" width="64"></a></td>
<td valign="top">

**[方差怎么会是 −32？](方差稳定性_nushell_variance/nushell_math_variance_中文版.md)**

`506250000` 和 `506250001` 的总体方差是 `0.25`，Nushell 的旧实现给出的却是 `−32`。换成教科书上的两遍法，这组数算对了，换一组又不对。于是我把六种算法放在同样的输入上挨个跑，看误差是从哪一步冒出来的。

<sub>2026-10-23 · [English](方差稳定性_nushell_variance/Nushell_Math_Variance_EN.md)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="时间轮_timing_wheel/时间轮_论文对照_tokio_中文版.md"><img src="时间轮_timing_wheel/assets/icon.svg" width="64"></a></td>
<td valign="top">

**[时间轮里那行凭空出现的 `+1`](时间轮_timing_wheel/时间轮_论文对照_tokio_中文版.md)**

PostgreSQL 代理 pgdog 连续跑了 12 天以后，定时任务全都不再触发了，既不报错，也不 panic。问题出在 tokio-util 的时间轮里，修复只是把扫描起点往后挪了一格。为了弄懂这一格，我回头读了 1987 年那篇时间轮论文。

<sub>2026-09-29 · [English](时间轮_timing_wheel/Timing_Wheels_From_SOSP_1987_to_tokio_EN.md)</sub>

</td>
</tr>
<tr>
<td width="88" align="center" valign="top"><a href="时间轮_timing_wheel/时间轮_续篇_只在顶层加一_中文版.md"><img src="时间轮_timing_wheel/assets/icon.svg" width="64"></a></td>
<td valign="top">

**[后来，`+1` 为什么只留在顶层？](时间轮_timing_wheel/时间轮_续篇_只在顶层加一_中文版.md)**

上一篇写完后，review 里又冒出两组反例：`64 / 65ms` 和 `4096 / 4160ms`。它们暴露了初稿漏看的级联写入路径，最终合并的修复也因此变了样。上一篇文末已补上更正，两篇最好连着读。

<sub>2026-10-24 · [English](时间轮_timing_wheel/Timing_Wheel_Followup_Top_Level_Only_EN.md)</sub>

</td>
</tr>
</table>

## 复现代码

能跑的小工程放在各自的专题文件夹里，怎么跑写在它们的 README 里。

| 工程 | 跑出来的是什么 |
| --- | --- |
| [plan_path_demo](中文路径_ralphex/plan_path_demo/) | 两版 `extractPathFromPorcelain` 逐字取出（去 receiver）配调用方的循环；e2e 建真实临时仓库、只留未跟踪的计划文件，把 `git status --porcelain -uall` 的原始输出喂两个门禁；六个场景两列对照，后四个手定行中三行修前修后逐字不变 |
| [sse_freeze_demo](停读卡死_ralphex/sse_freeze_demo/) | 真 socket 跑四相约 20 秒：PLAIN 相的 `Publish` 不返回、堆栈停在 `Joe.start`，ONESHOT 相证明 deadline 不刷新会误杀健康客户端，AFTER 相停读 1 秒内被摘、其后 10×32 KiB 约 2 ms 发完，REPLAY 相带 `Last-Event-Id` 重连从 id 2 起补发 |
| [action_indirect_demo](间接动作_pypdf/action_indirect_demo/) | 父提交/合并提交两版 pypdf 各 60 文件 vendor，四个用例各在隔离子进程里跑并断言 `pypdf.__file__` 落在 vendor；修前列 ParseError/TypeError/AttributeError 消息逐字，修后列引用存留、null 尾重读仍是 null |
| [pagerange_demo](加法交换律_pypdf/pagerange_demo/) | 两个固定提交的完整 pypdf 包各 60 文件原样 vendor，10 页文档上把两种写法与一组真 gap 各跑一遍合并与 `writer.append`，看修前哪一顺序抛、修后两顺序页数是否一致；两份包逐文件差分只有 `pagerange.py` |
| [plan_bracket_demo](空方括号_ralphex/plan_bracket_demo/) | 两版 `pkg/plan/parse.go` 原样放进 `before/` 与 `after/`，同一份计划交给两版；13 个合成用例加仓库 `docs/plans/` 里 16 行真实任务逐行放回未勾选，看完成门在哪一版放行、`[` 与 `]` 之间只有一个 tab 时又怎么判 |
| [trailing_newline_demo](格式尾随换行_jsonschema/trailing_newline_demo/) | 三个包（rfc3339-validator 0.1.4、rfc3987 1.3.8、fqdn 1.6.0）的发布版文件原样 vendor，七个 `format` 的裸值与「裸值 + 换行」共 14 条并排跑，看发布版怎么全部放行、每次委托前加一句 `endswith` 之后怎么全部拒绝 |
| [top_demo](top吞投影_sqlglot/top_demo/) | 两版 sqlglot 源码原样 vendor（`provenance.txt` 记 372 个文件的 SHA-256），15 个 SQL 形状在 PyPI 30.33.0 与合并提交 `dc4afaf5` 上各跑一遍，逐条断言输出与投影列表 |
| [cicd_ignore_demo](忽略标记_skylos/cicd_ignore_demo/) | 三版 `github_actions.py` 各裁到导入链最小集（51/52/52 个文件），12 份 workflow 各起一个子进程扫一遍；只看 D340 与 D327，看引号里的标记、真注释、被别处命令文本拉走的锚各在哪一版报出、报在第几行 |
| [prefilter_demo](漏扫_skylos/prefilter_demo/) | 两版 `python_security_gaps.py` 各 3 个文件原样 vendor，两版 `danger.py` 的预筛条件逐字抄出来；看 11 种 `MATCH` 拼写各在哪一版被挡、`re.match (` 这类形似调用两边各怎么判，`--measure` 在任意 Python 源码树上数三种匹配各命中多少文件 |
| [image_buffer_demo](图像缓冲_pypdf/image_buffer_demo/) | 两版 pypdf 完整包各 60 文件，靠 `sys.path` 决定导入哪一版；看 20 个模式的判定与记下的字节数、三张真实文件压低上限后哪张被放行，`--mem` 另起进程逐模式量 Pillow 实际分了多少字节每像素 |
| [null_box_demo](空裁剪框_pypdf/null_box_demo/) | 两版 pypdf 原样 vendor，8 个用例各在隔离子进程里读同一份 `/CropBox null` 的页面，看回退停在哪一格、写回把哪个键换成了数组、`scale_by(0.5)` 先撞上哪个框 |
| [npm_cache_demo](缓存没落盘_skylos/npm_cache_demo/) | 两版缓存写入对同一个依赖连跑两次 `verify_npm_mirrors()`，看请求数与命中数、锁收到的参数，以及跑完之后缓存路径上是文件、是目录、还是什么都没有 |
| [iceberg_swap_demo](替换失败_pixeltable/iceberg_swap_demo/) | 两版 `iceberg.py` 在本机 SQLite catalog 上跑五个注入场景，看交换失败之后目标名与临时名各剩下什么、错误信息点名了谁 |
| [git_diff_paths_demo](Git路径_skylos/git_diff_paths_demo/) | 两版 `review.py` 的四个函数在真实 Git 仓库里跑五种 diff 形状，看路径在哪一版被认错、`-@login_required` 有没有送进安全回归那一栏 |
| [danger_pickle_demo](跨进程结果_skylos/danger_pickle_demo/) | 两版 `callable_bindings.py` 各 pickle 同一个索引对象，看父版卡在哪条引用链、合并版反序列化后重建出几个 flow，另跑 2 文件与 20 文件的真进程池对照重试次数 |
| [live_double_tail_demo](直播双发_ralphex/live_double_tail_demo/) | 两版 ralphex 的判定顺序抽成小模型，看一行 live 输出到达 SSE 几次、run 结束后重放几行 |
| [pylock_artifact_demo](pylock本地工件_pdm/pylock_artifact_demo/) | 两版 PDM 读同一份 pylock，看 `path` 与 `name` 各在哪一步被丢掉、按逻辑名复制之后候选认不认得出 wheel，另留一组物理名叫 `wrong.tar.bz2` 的 sdist |
| [query_blank_demo](空值_benedict/query_blank_demo/) | 两版 benedict 解码八组查询串，看空值怎么在正则和 `parse_qs` 之间被丢掉，嵌套键、重复键与尾部 `&` 各剩什么 |
| [spdx_demo](依赖关系_skylos/spdx_demo/) | 两版 skylos 对同一份 Yarn 工作区导出 SPDX，看根包多出的那条 `DEPENDS_ON`、真声明时的对照，以及图不完整时它换成哪条关系 |
| [overwrite_demo](覆盖输入_skylos/overwrite_demo/) | 两版输出守卫对 24 个依赖输入名逐个跑一遍，看修前哪 13 个被安静覆盖、修后是否全部拒绝，另比对大小写、子目录、`.csproj` 与 `pins.txt` 的字节 |
| [percent_decode_demo](百分号解码_epub_start/percent_decode_demo/) | 两版协议处理器读同一份含中文、空格、`#`、`?`、`%` 条目名的 EPUB，9 个请求在哪一版是 404，解码与路径校验的先后如何把一次穿越从 404 变成 403 |
| [threshold_demo](零阈值_scrapling/threshold_demo/) | 两版 `parser.py` 跑 7 个页面 × 2 个阈值，看 0 阈值下「参考无属性、候选有属性」那一格修前修后差在哪里 |
| [yearday_demo](第366天_dateutil/yearday_demo/) | 两份固定源码快照对照 `yearday=366` 的返回日期与 `relativedelta` 字段，并逐日枚举 2000–2399 的 146,097 个日期 |
| [negative_startxref_demo](负指针_pypdf/negative_startxref_demo/) | 两份完整 pypdf 源码读同一份把 `startxref` 改成负数的 PDF，看修前在哪一处 `seek` 抛 `ValueError`、合并版如何归一化后重建 xref；`--emit` 存下四份样例，`scan_startxref.py` 只读末尾 1 KiB 报两个指针的落点 |
| [rotate_demo](旋转丢元素_pottery/rotate_demo/) | 两版 pottery 在 fakeredis 上跑 369 组旋转，对照最终列表和实际发出的 `LPUSH`/`RPUSH`/`LTRIM` 参数 |
| [local_time_demo](本地时间_tomlkit/local_time_demo/) | 两版 tomlkit 序列化同一个带时区的 `time`，看写出的文本、自己的解析器能否读回，以及不带时区时是否逐字节不变；`--emit` 写出两版样例，`scan_local_times.py` 扫目录里带偏移的 Local Time |
| [math_log_demo](对数定义域_nushell_math_log/math_log_demo/) | 从三个固定提交里提取 `math log` 的底数检查与输入判断，看 1、NaN 与 ∞ 各在哪一版被拦下，域内算术是否逐位不变 |
| [bytes_demo](字节删除_nushell_bytes/bytes_demo/) | 从五个固定提交里提取 `remove_impl`，看未命中时丢了哪几个字节、panic 在哪一版消失，以及首稿与最终版在 882 组输入上是否逐字相同 |
| [subdirectory_demo](子目录定位_pdm/subdirectory_demo/) | 同一份含三个项目的 ZIP 交给两版 PDM 走完导入、导出、重新读入，看子目录在哪一版没写进 archive 表，新 candidate 的元数据来自哪个目录 |
| [comments_demo](PDF注释_pypdf/comments_demo/) | 真实三版 pypdf 解析同一组对象字节，对照连续注释边界、流位置和无注释数组的函数调用预算 |
| [flags_demo](后端参数_pathspec/flags_demo/) | 三份固定源码交给真实 RE2 / Hyperscan，对照编译参数丢失、初稿回退和最终映射，同时检查匹配结果与实际后端 |
| [datetime_demo](日期差_nushell_datetime/datetime_demo/) | 三份固定源码交给同一个真实 Nu 执行，对照负天数、初稿的语义变化与最终兼容拆分，并独立检查闰日输入解析 |
| [hash_demo](锁文件哈希_pdm/hash_demo/) | 同一份归档哈希经过两版 PDM 读入函数，再导出 requirements / pylock，看它在哪一步丢失或保留 |
| [backpressure_demo](取消与背压_anyio/backpressure_demo/) | 修复前后两版 AnyIO 各连一条真实的 TCP，看取消之后数据有没有继续堆进队列，连接还能不能接着用 |
| [cubic_demo](拥塞控制_cubic/cubic_demo/) | 同一次持久拥塞，修复前后的 `ssthresh`，以及之后每个 RTT 的窗口变化 |
| [variance_demo](方差稳定性_nushell_variance/variance_demo/) | 六种方差算法在同一批输入上的误差，包括反例和数量级扫描 |
| [wheel_demo](时间轮_timing_wheel/wheel_demo/) | 原实现、首篇引用的初稿、最终修复，三版放在一起跑，也包括那两组级联反例 |
| [isort_demo](导入排序语义_isort/isort_demo/) | 同一份带 noqa 的导入交给修复前后两版 isort 快照，看注释在哪一版丢失、flake8 如何当场翻脸，折行与无注释场景两版逐字一致 |
| [tomlkit_demo](转义往返_tomlkit/tomlkit_demo/) | 同一组追加操作喂给修复前后两版 tomlkit 快照，看引号与反斜杠在哪一版把源文本拼坏、文档级往返哪一版当场翻车，String 拼 String 与追加普通文本两版逐字一致 |
