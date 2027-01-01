# 口袋笔记 · Pocket Notes Search

用同一组关键词查找分散在多个笔记库中的内容。结果保留原文、日期、标签和所在的库。同一篇笔记被两个库收录时，只显示一次。

## 打开演示

在 GitHub 选择 **Code → Download ZIP**。解压后双击 **demo.html**，就可以离线搜索。页面内置三个虚构笔记库，无需安装软件、开通账号或联网。

| 试着搜索 | 结果 | 可以观察到什么 |
| --- | ---: | --- |
| 薄荷 | 3 篇 | 《薄荷与柠檬的气味卡》同时收录在阳台花园和厨房实验 |
| 薄荷 柠檬 | 2 篇 | 两个词都在同一篇笔记里出现 |
| 玻璃瓶 | 4 篇 | 三个库都有结果。把笔记库限制为手作室，只剩《玻璃瓶里的纸月亮》 |

点击「重置筛选」浏览全部 12 篇。还可以点击笔记下方的标签、选择日期范围或改为最早在前。

## 使用自己的笔记

参考 [sample.json](sample.json)，把笔记保存为 UTF-8 JSON 数组。每条笔记使用以下六个字段。

```json
[
  {
    "id": "paper-01",
    "library": "手作室",
    "title": "纸风车",
    "body": "把四个纸角折到中心，窗边多了一朵会转的花。",
    "tags": ["折纸", "风车"],
    "date": "2099-09-01"
  }
]
```

- 在网页点「打开本地 JSON」，一次选择一个或多个文件。导入成功后，它们会替换当前笔记集。点「清除并返回样例」即可切回虚构笔记。
- 用稳定且跨库唯一的字符串作为 `id`。编号相同且除库名之外的所有字段完全相同，才合并来源。如果同一编号的内容、日期或标签顺序不同，程序会提示先核对版本。不同编号的笔记分别保留。
- 多个关键词用空格隔开，可分布在同一篇笔记的标题、正文和标签中。笔记库和标签筛选使用完整名称，日期包含起止当天。匹配时统一 Unicode 兼容字符、大小写与空白，展示时保留原文。简体和繁体请分别搜索。

### 隐私

网页只在当前页面处理手动选择的文件，不向服务器发请求，也不写入浏览器存储。Python 工具只读取指定文件，未传文件时只读样例。检索索引在内存中构建。两种方式都不会改写笔记。

建议将自己的笔记放在项目目录外。请保留原样例文件，避免把笔记或检索结果提交到公共仓库。命令行查询可能出现在终端历史中。

## 命令行

使用 Python 3.9 或更高版本，仅依赖标准库。在解压后的项目文件夹中运行以下命令。

```sh
python3 search.py 薄荷 柠檬
python3 search.py 玻璃瓶 --library 手作室
python3 search.py --tag 记录 --since 2099-10-01 --until 2099-11-30 --oldest
python3 search.py 薄荷 --limit 2 --json
python3 -B -m unittest -v
```

多文件查询可重复指定 `--file`。将文件名换成自己的路径即可。

```sh
python3 search.py 折纸 --file ../notes-a.json --file ../notes-b.json
```

带空格的短语可用引号包住。不输入关键词时列出所有符合筛选条件的笔记。默认按日期从新到旧排列，同日按编号升序。JSON 结果的 `libraries` 数组列出该笔记的所有出处。

对三个字符以上的关键词，Python 版会尝试使用 SQLite FTS5 的 trigram 分词器预筛候选笔记，再按字面复核每个词。短词或不支持该分词器的环境会直接逐条匹配。工具会把输入读入内存，适合个人笔记集。

## English

Search multiple note collections offline by keyword, tag, library, or date. Open **demo.html** for the standalone interface, or run **python3 search.py** for the command line. The bundled notes are fictional. Identical copies share one result with their source libraries preserved.
