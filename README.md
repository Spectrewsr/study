# 世界模型学习

第一次接触世界模型，先读 [从零读懂世界模型](世界模型学习/从零读懂世界模型/README.md)。从一辆载着方块的小车开始，试着预测一次动作的后果，最后读懂 Cosmos3-Edge 怎样生成未来视频。

| 如果你想…… | 从这里开始 |
| --- | --- |
| 在一个文件里读书、做题和看演示 | [本地生成离线阅读版](#本地生成离线阅读版) |
| 不看公式，先把事情讲明白 | [第一课，为什么同一张照片有两个未来？](世界模型学习/从零读懂世界模型/入门/01-先猜下一步.md) |
| 亲眼看一次动作怎样改变结果 | [六个离线小实验](世界模型学习/从零读懂世界模型/实验/README.md) |
| 找出哪一步没听懂 | [15 道随课练习，每个选项都有解释](世界模型学习/从零读懂世界模型/复习/随课练习.md) |
| 短时间重读 | [一页六问](世界模型学习/从零读懂世界模型/复习/一页重读.md) |
| 试试能否用到新问题上 | [闭卷挑战](世界模型学习/从零读懂世界模型/复习/闭卷挑战.md) |
| 按原计划系统学 | [八周安排](世界模型学习/从零读懂世界模型/复习/八周安排.md) · [11 个主题与 7 篇论文](世界模型学习/从零读懂世界模型/复习/资料索引.md) |

已有数学基础，可以直接查阅 [原八周学习路线](世界模型学习/00-世界模型学习路线.md)、[最优传输](世界模型学习/最优传输（Optimal%20Transport）/01-从两条平行线理解最优传输.md) 和 [得分函数](世界模型学习/得分函数（Score%20Function）/01-从高斯分布推导得分函数.md)。

## 本地生成离线阅读版

在 GitHub 上可以直接阅读 Markdown。仓库保留教材原稿、[生成脚本](世界模型学习/从零读懂世界模型/工具/生成阅读版.py) 和[阅读模板](世界模型学习/从零读懂世界模型/工具/阅读模板.html.in)。单文件阅读版在本地生成，不随 Git 同步。生成后用浏览器打开 `世界模型学习/从零读懂世界模型/离线阅读.html`。

<details><summary>展开查看生成步骤</summary>

在仓库根目录运行。下面用 Windows PowerShell 示范。在一个单独的构建环境中准备 Python 3.10 或更高版本、Node.js 和 npm。本次验证使用 Python 3.12、Node.js 24 和 KaTeX 0.16.22。六个教学实验只用 Python 标准库，不需要这里的构建依赖。

```powershell
$build = Join-Path $env:TEMP 'world-model-reader-build'
$script = '.\世界模型学习\从零读懂世界模型\工具\生成阅读版.py'
python -m venv $build
$python = Join-Path $build 'Scripts\python.exe'
& $python -m pip install 'markdown-it-py==4.3.0' 'mdit-py-plugins==0.7.0' 'beautifulsoup4==4.12.3'
npm install --prefix $build --no-save --ignore-scripts katex@0.16.22
$katex = Join-Path $build 'node_modules\katex\dist\katex.min.js'
& $python -X utf8 $script --katex $katex
& $python -X utf8 $script --katex $katex --check
```

首次安装依赖需要联网。若已备好 KaTeX，可直接向 `--katex` 传入 `katex.min.js` 的绝对路径。最后一行只做比对，不会改写文件。重建后用浏览器打开离线版，检查目录跳转、随课题和四个演示。详细核查范围见[编写与验证记录](世界模型学习/从零读懂世界模型/编写与验证记录.md)。

维护时请先改 Markdown、SVG 或实验源文件。若新增篇目，同时更新脚本的 `catalog()`。十五道随课题以 `复习/随课练习.md` 为唯一题源。

</details>
