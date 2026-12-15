"""把本目录的教材编译为可独立打开的 HTML。运行方法见《编写与验证记录》。
只在编译时依赖第三方解析器。浏览时只需支持 MathML 的现代浏览器。
"""
import argparse
import base64
import html
import json
from pathlib import Path
import re
import subprocess
from functools import lru_cache
from urllib.parse import unquote
import xml.etree.ElementTree as ET

from bs4 import BeautifulSoup
from markdown_it import MarkdownIt
from mdit_py_plugins.dollarmath import dollarmath_plugin


ROOT = Path(__file__).resolve().parent.parent
SCORE_DIR = ROOT.parent / "得分函数（Score Function）"
SCORE_SLIDES = (
    SCORE_DIR / "assets/mit-6s184-conditional-path.png",
    SCORE_DIR / "assets/mit-6s184-gaussian-score.png",
    SCORE_DIR / "assets/mit-6s184-conditional-overview.png",
    SCORE_DIR / "assets/mit-6s184-conditional-coefficients.png",
    SCORE_DIR / "assets/mit-6s184-marginal-path.png",
    SCORE_DIR / "assets/mit-6s184-score-matching.png",
    SCORE_DIR / "assets/mit-6s184-algorithm-5-training.png",
    SCORE_DIR / "assets/mit-6s184-algorithm-3-training.png",
    SCORE_DIR / "assets/mit-6s184-algorithm-1-euler.png",
    SCORE_DIR / "assets/mit-6s184-sde-sampling.png",
    SCORE_DIR / "assets/mit-6s184-fokker-planck.png",
)
BOOK = ROOT / "离线阅读.html"
TEMPLATE = ROOT / "工具/阅读模板.html.in"
MARKDOWN = (MarkdownIt("commonmark", {"html": True})
            .enable(["table", "strikethrough"])
            .use(dollarmath_plugin, allow_space=False))

# 标识还用在离线书签里，改标题时保留已有标识。
LESSONS = [
    ("入门", "从生活开始", ["先猜下一步", "模型怎样学", "从小车到视频", "怎样检验预测"]),
    ("数学", "用数字说话", ["数字与变化", "概率与空间", "比较分布"]),
    ("生成", "从噪声到画面", ["得分与加噪", "流匹配", "采样", "生成方法对照"]),
    ("实战", "读懂真实模型", ["视频压缩", "注意力", "Cosmos3", "硬件"]),
]
LABS = [
    ("cart", "小车"), ("arrows", "两支箭头"), ("train", "学会推演"),
    ("mac", "算子账本"), ("peaks", "两个峰的挑战"), ("block", "一块数字的旅程"),
]


def catalog():
    """依次列出章节编号、目录分组、短标题、相对路径。"""
    yield "start", "导读", "从这里开始", "README.md"
    yield "recap", "导读", "一页重读", "复习/一页重读.md"
    yield "quiz", "导读", "随课练习", "复习/随课练习.md"
    yield "terms", "导读", "名词与符号", "复习/词典.md"
    n = 0
    for folder, group, names in LESSONS:
        for i, label in enumerate(names, 1):
            n += 1
            yield f"c{n:02}", group, label, f"{folder}/{i:02}-{label}.md"
    yield "wheel", "补充阅读", "车轮卡住了吗", "入门/车轮卡住了吗.md"
    yield "pca", "补充阅读", "降维小课", "数学/04-降维小课.md"
    yield "loss", "补充阅读", "读懂训练式", "生成/读懂训练式.md"
    yield "worlds", "补充阅读", "不同的世界模型", "复习/不同的世界模型.md"
    yield "labs", "纸笔与程序", "实验指南", "实验/README.md"
    for key, lab in LABS:
        yield key, "纸笔与程序", lab, f"实验/{lab}.md"
    yield "try-cart", "动手演示", "推一次，再看一眼", "实验/推一次再看.html"
    yield "try-score", "动手演示", "固定点看箭头", "../得分函数（Score Function）/Score与采样方向.html"
    yield "try-point", "动手演示", "跟着一个点走", "实验/跟着一个点走.html"
    yield "try-count", "动手演示", "分清层、步和帧", "实验/三种计数.html"
    for key, name in [("test", "闭卷挑战"), ("key", "逐题拆解"), ("weeks", "八周安排"),
                      ("mit", "MIT实验导读"), ("code", "源码核对"), ("refs", "资料索引")]:
        yield key, "复习与查证", name, f"复习/{name}.md"
    yield "plan", "原始笔记", "世界模型学习路线", "../00-世界模型学习路线.md"
    yield "ot", "原始笔记", "从两条平行线理解最优传输", "../最优传输（Optimal Transport）/01-从两条平行线理解最优传输.md"
    yield "gauss", "原始笔记", "得分函数与流匹配", "../得分函数（Score Function）/README.md"
    yield "log", "原始笔记", "编写与验证记录", "编写与验证记录.md"
    for key, lab in LABS:
        yield "py-" + key, "实验源码", lab + ".py", f"实验/{lab}.py"


# 主文档不运行 Markdown 中的脚本。只接受用到的结构标签和属性。
TAGS = set("h1 h2 h3 h4 h5 h6 a img em strong s del br hr blockquote pre code p ol ul li "
           "table thead tbody tr th td details summary span div".split())
ATTRS = set("href src alt title start class style".split())
MATH_JS = r"""
const katex = require(process.argv[1]);
const jobs = JSON.parse(require('fs').readFileSync(0, 'utf8'));
const rendered = jobs.map(([tex, displayMode]) => {
    const s = katex.renderToString(tex, {
        displayMode, throwOnError:true, output:'mathml', trust:false, strict:'warn'
    });
    return s.slice(s.indexOf('<math'), s.indexOf('</math>') + 7)
        .replace(/<annotation\b[\s\S]*?<\/annotation>/g, '');
});
process.stdout.write(JSON.stringify(rendered));
"""


def read(path):
    return path.read_text(encoding="utf-8-sig")


def encode_svg(path):
    content = read(path).encode("utf-8")
    for el in ET.fromstring(content).iter():
        if el.tag.split("}")[-1].lower() in {"script", "foreignobject", "image"}:
            raise ValueError(f"插图须为静态矢量图 {path}")
        for name, value in el.attrib.items():
            attr = name.split("}")[-1].lower()
            if attr.startswith("on") or (attr == "href" and not value.startswith("#")):
                raise ValueError(f"插图不能引用外部内容 {path}")
    return "data:image/svg+xml;base64," + base64.b64encode(content).decode("ascii")


@lru_cache(maxsize=None)
def section_ids(path):
    """将 Markdown 的纯文字标题映射到阅读模板使用的章节编号。"""
    doc = BeautifulSoup(MARKDOWN.render(read(path)), "html.parser")
    return {h.get_text().strip(): f"sec{n}"
            for n, h in enumerate(doc.select("h2, h3, h4"), 1)}


def page_link(origin, target, index):
    if target.startswith(("https://", "http://")):
        return target
    filename, _, fragment = target.partition("#")
    local = (origin.parent / unquote(filename)).resolve() if filename else origin
    if local in SCORE_SLIDES:
        return "#fig/" + local.stem
    if local in (BOOK, ROOT.parents[1] / "README.md"):
        return "#start"
    if local.suffix == ".svg" and local.parent == ROOT / "图" and local.is_file():
        return "#fig/" + local.stem
    if local not in index:
        raise ValueError(f"未知链接 {origin.name} → {unquote(target)}")
    if fragment:
        section = section_ids(local).get(unquote(fragment))
        if not section:
            raise ValueError(f"未知章节 {origin.name} → {unquote(target)}")
        return f"#{index[local]}/{section}"
    return "#" + index[local]


def parse_page(path, index, jobs):
    doc = BeautifulSoup(MARKDOWN.render(read(path)), "html.parser")
    for tag in doc.find_all(True):
        if tag.name not in TAGS or not set(tag.attrs) <= ATTRS:
            raise ValueError(f"{path.name} 含未识别的标签 {str(tag)[:90]}")
        if tag.has_attr("style") and not re.fullmatch(r"text-align:\s*(left|right|center);?", tag["style"]):
            raise ValueError(f"{path.name} 仅允许表格对齐样式")
    for a in doc.find_all("a"):
        dest = a["href"] = page_link(path, a["href"], index)
        if not dest.startswith("#"):
            a["target"] = "_blank"
            a["rel"] = "noopener noreferrer"
    for image in doc.find_all("img"):
        target = page_link(path, image["src"], index)
        if not target.startswith("#fig/"):
            raise ValueError("只内嵌本地插图")
        del image["src"]
        image["data-fig"] = target[5:]
    for el in doc.select(".math"):
        item = (el.get_text().strip(), "block" in el["class"])
        ident = jobs.setdefault(item, len(jobs))
        el.string = f"%%FORMULA_{ident}%%"
    for table in doc.select("table"):
        table.wrap(doc.new_tag("div", attrs={"class": "scroll-table", "tabindex": "0"}))
    for n, title in enumerate(doc.select("h2, h3, h4"), 1):
        title["id"] = f"sec{n}"
    if len(doc.select("h1")) != 1:
        raise ValueError(f"{path.name} 应有一个一级标题")
    return doc


def quiz_from(doc):
    """题目、答案和解析只在 Markdown 里写一次。"""
    questions = {}
    for n, title in enumerate(doc.find_all("h2"), 1):
        lesson = f"c{n:02}"
        prompt = title.find_next_sibling("p")
        options = prompt.find_next_sibling("ul")
        solution = options.find_next_sibling("details")
        correct = solution.strong.get_text().split()[-1]
        if title.get_text()[:2] != lesson[1:] or solution.a["href"] != "#" + lesson:
            raise ValueError(f"题号或课程链接不符 {lesson}")
        if correct not in ("A", "B", "C"):
            raise ValueError(f"未知答案 {correct}")
        def items(container):
            lines = [li.decode_contents().strip() for li in container.find_all("li")]
            if [v[:2] for v in lines] != ["A　", "B　", "C　"]:
                raise ValueError(f"{lesson} 应按 A、B、C 排列")
            return [v[2:] for v in lines]
        questions[lesson] = dict(title=title.get_text(), prompt=prompt.decode_contents(),
                                 choices=items(options), answer="ABC".index(correct),
                                 topic=solution.a.parent.get_text().split("「", 1)[1].split("」")[0],
                                 why=items(solution.ul))
        # 汇总页仍保留普通 Markdown 的折叠解析，附加随课作答入口。
        prompt.insert_after(BeautifulSoup(
            f'<a class="quiz-entry" href="#{lesson}/check">试答第 {n} 题 →</a>', "html.parser"))
    if len(questions) != 15:
        raise ValueError("随课练习应与 15 节主课一一对应")
    return questions


BRIDGE = r"""
<script>
(() => {
    const tell = obj => parent.postMessage(obj,"*");
    const resize = () => tell({height: Math.ceil(Math.max(
        document.body.scrollHeight, document.body.getBoundingClientRect().height
    )) + 2});
    new ResizeObserver(resize).observe(document.body);
    addEventListener("load",resize);
    addEventListener("click",event=>{
        const a = event.target.closest("a[href]");
        if (a) {
            event.preventDefault();
            tell({go:a.getAttribute("href")});
        }
        if (event.target.closest("#compareRows button")) tell({top:true});
    });
    resize();
})();
</script>
"""


def demo(path, index):
    """只打包本仓库指定的四个实验，演示副本在隔离框架内运行。"""
    src = read(path)
    if path.name == "Score与采样方向.html":
        # 旧页是套了一层 iframe 的独立导出。复用内层，去掉可选联网图标。
        src = BeautifulSoup(src, "html.parser").iframe["data-srcdoc"]
        src = src.replace("__CODEX_VISUALIZATION_WIDGET_STATE__", "{}")
        src = src.replace("position-visibility: anchors-visible;", "position-visibility: anchor-visible;")
        src = re.sub(r'<script id="codex-visualization-lucide"[^>]*></script>', "", src)
    def rewrite(match):
        href = html.unescape(match[1])
        new = page_link(path, href, index)
        if not new.startswith("#"):
            raise ValueError(f"演示含外部导航 {href}")
        return 'href="' + new + '"'
    src = re.sub(r'href="([^"]+)"', rewrite, src)
    if re.search(r'<(?:script|img|iframe)[^>]*\bsrc\s*=', src, flags=re.I):
        raise ValueError(f"演示含外部资源 {path}")
    if src.count("</body>") != 1:
        raise ValueError(f"检查演示正文 {path}")
    return src.replace("</body>", BRIDGE + "</body>")


def compile_book(katex, check=False):
    rows = list(catalog())
    index = {(ROOT / name).resolve(): key for key, _, _, name in rows}
    if len(index) != len(rows) or len(set(index.values())) != len(rows):
        raise ValueError("目录编号和路径均需唯一")
    missing = set(ROOT.rglob("*.md")) - set(index)
    if missing:
        raise ValueError(f"请把新增页面加入目录 {missing}")
    pages, jobs, questions = {}, {}, {}
    for key, group, label, name in rows:
        path = (ROOT / name).resolve()
        kind = path.suffix[1:]
        record = dict(group=group, label=label, kind=kind)
        if kind == "md":
            doc = parse_page(path, index, jobs)
            if key == "quiz":
                questions = quiz_from(doc)
            record.update(title=doc.h1.get_text(), body=str(doc))
        elif kind == "html":
            record.update(title=label, body=demo(path, index))
        else:
            record.update(title=label, body=read(path))
        pages[key] = record
    for key, q in questions.items():
        lesson_doc = BeautifulSoup(pages[key]["body"], "html.parser")
        titles = [h for h in lesson_doc.select("h2, h3") if q["topic"] in h.get_text()]
        if len(titles) != 1:
            raise ValueError(f"找不到对应的复习小节 {key} {q['topic']}")
        q["ref"] = "#" + key + "/" + titles[0]["id"]
        pages["quiz"]["body"] = pages["quiz"]["body"].replace(
            f'href="#{key}"', f'href="{q["ref"]}"')
    illustrations = {p.stem: encode_svg(p) for p in sorted((ROOT / "图").glob("*.svg"))}
    for slide in SCORE_SLIDES:
        illustrations[slide.stem] = "data:image/png;base64," + base64.b64encode(
            slide.read_bytes()).decode("ascii")
    rendered = subprocess.run(
        ["node", "-e", MATH_JS, katex], input=json.dumps(list(jobs)),
        encoding="utf-8", stdout=subprocess.PIPE, check=True
    )
    formulas = json.loads(rendered.stdout)
    if len(formulas) != len(jobs):
        raise ValueError("公式数量不符")

    # 部分浏览器只支持 mathvariant="normal"，为教材使用的花体、双线体保留字形。
    glyphs = {"double-struck": {"E": "𝔼", "R": "ℝ"}, "script": {"N": "𝒩", "M": "ℳ", "L": "ℒ"}}
    def style_symbol(match):
        char = glyphs[match[1]].get(match[2])
        return f'<mi mathvariant="normal">{char}</mi>' if char else match[0]

    formulas = [re.sub(r'<mi mathvariant="(double-struck|script)">([A-Z])</mi>', style_symbol, s)
                for s in formulas]

    def mathml(content):
        return re.sub(r"%%FORMULA_(\d+)%%", lambda m: formulas[int(m[1])], content)
    for page in pages.values():
        if page["kind"] == "md":
            page["body"] = mathml(page["body"])
    for q in questions.values():
        q["prompt"] = mathml(q["prompt"])
        for field in ("choices", "why"):
            q[field] = list(map(mathml, q[field]))
    # 兼容合并前收藏的资料页书签。
    aliases = {"score-refs": page_link(SCORE_DIR / "README.md", "#学习资料", index)[1:]}
    data = json.dumps(dict(pages=pages, figures=illustrations, questions=questions, aliases=aliases),
                      ensure_ascii=False, separators=(",", ":"))
    template = read(TEMPLATE)
    if template.count("%%BOOK_JSON%%") != 1:
        raise ValueError("阅读模板需要一处数据占位符")
    output = template.replace("%%BOOK_JSON%%", data.replace("<", r"\u003c"))
    if check:
        if not BOOK.exists() or read(BOOK) != output:
            raise SystemExit("阅读版与源文件不一致，请去掉 --check 重新生成。")
        print("阅读版与源文件一致。")
        return

    # 等全部内容编译通过再替换成品，失败时旧阅读版仍可用。
    tmp = BOOK.with_suffix(".html.new")
    tmp.write_text(output, encoding="utf-8", newline="\n")
    tmp.replace(BOOK)
    print(f"写入 {BOOK.name} · {len(pages)} 页 · {len(illustrations)} 幅图 · "
          f"{len(jobs)} 道不同公式 · {len(questions)} 题")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--katex", default="katex", help="KaTeX 模块名，或本地 katex.min.js 的绝对路径")
    parser.add_argument("--check", action="store_true", help="仅检查阅读版是否与源文件同步")
    args = parser.parse_args()
    compile_book(args.katex, args.check)
