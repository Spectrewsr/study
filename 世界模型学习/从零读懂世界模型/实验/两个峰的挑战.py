"""两个峰的挑战。Python 3.8+ 标准库，运行后只向屏幕打印数值。"""

import argparse
from math import floor
from random import Random
from statistics import fmean

N = 4000       # 每种动作各有多少条记录
WIDTH = 1 / 8  # 相邻格点的间距，两种动作共用


def records(center, seed):
    """模拟器知道两堆的中心和宽度。拟合函数看不到这些参数。"""
    rng = Random(seed)
    left = [rng.gauss(-center, 0.5) for _ in range(N)]
    right = [rng.gauss(center, 0.5) for _ in range(N)]
    return left, right


def fit(xs, labels):
    """先拟合直线，再按最近格点统计各处的平均残差。"""
    mx, my = fmean(xs), fmean(labels)
    slope = sum((x - mx) * (y - my) for x, y in zip(xs, labels))
    slope /= sum((x - mx) ** 2 for x in xs)
    offset = my - slope * mx

    groups = {}
    for x, y in zip(xs, labels):
        j = floor(x / WIDTH + 0.5)  # 正好一半时归到右边
        residual = y - (slope * x + offset)
        groups.setdefault(j, []).append(residual)
    corrections = {j: fmean(group) for j, group in groups.items()}
    return slope, offset, corrections


def train(clean, noise, steps):
    """每个噪声水平单独出题。训练完只保留直线系数和格点修正量。"""
    labels = [e - x0 for x0, e in zip(clean, noise)]
    model = []
    for k in range(steps, 0, -1):
        sigma = k / steps
        xs = [(1 - sigma) * x0 + sigma * e for x0, e in zip(clean, noise)]
        model.append(fit(xs, labels))
    return model


def correction(x, table):
    """在左右格点间做线性插值。没有记录的格点取零修正。"""
    q = x / WIDTH
    j = floor(q)
    u = q - j
    return (1 - u) * table.get(j, 0.0) + u * table.get(j + 1, 0.0)


def sample(starts, model, use_curve):
    """直线组关掉修正，折线组打开修正。各组都从同一批新噪声出发。"""
    xs = starts
    for slope, offset, table in model:
        updated = []
        for x in xs:
            speed = slope * x + offset
            if use_curve:
                speed += correction(x, table)
            updated.append(x - speed / len(model))
        xs = updated
    return xs


def distance(a, b):
    """两组等长的一维样本，排序后逐对算距离，再取平均。"""
    assert len(a) == len(b)
    return fmean(abs(x - y) for x, y in zip(sorted(a), sorted(b)))


def metrics(pair, test):
    left, right = pair
    all_values = left + right
    windows = [fmean(abs(x - c) < 0.5 for x in all_values) for c in (-1.5, 0, 1.5)]
    positive = [fmean(x > 0 for x in group) for group in pair]
    pooled = distance(all_values, test[0] + test[1])
    separate = (distance(left, test[0]) + distance(right, test[1])) / 2
    return windows + positive + [pooled, separate]


def show_examples(hidden, known_left, known_right):
    if len(hidden) >= 2:
        slope, offset, table = hidden[len(hidden) // 2]  # 当前网格上的 σ = 0.5
        print("动作遮住、σ = 0.5 时，两种模型各自报什么速度？")
        for x in (-2, -0.5, 0, 0.5, 2):
            v = slope * x + offset
            print(f"x = {x:+4.1f}  直线 {v:+.3f}  折线 {v + correction(x, table):+.3f}")
    print("同从 0.3 出发，折线模型的终点（厘米）")
    for label, model in [("遮住动作", hidden), ("给出左推", known_left), ("给出右推", known_right)]:
        print(f"{label}  {sample([0.3], model, True)[0]:+.3f}")
    print()


def experiment(offset, center, steps, show=False):
    left, right = records(center, 71 + offset)
    test = records(center, 83 + offset)
    rng = Random(97 + offset)
    starts = [rng.gauss(0, 1) for _ in range(N)]
    rng = Random(113 + offset)
    noise = [rng.gauss(0, 1) for _ in range(2 * N)]

    # 先给每条记录配好噪声，然后才决定是否让模型看见分组。
    hidden = train(left + right, noise, steps)
    known_left = train(left, noise[:N], steps)
    known_right = train(right, noise[N:], steps)

    if show:
        show_examples(hidden, known_left, known_right)

    results = {"检查记录": metrics(test, test)}
    for use_curve, name in [(False, "直线"), (True, "折线")]:
        common = sample(starts, hidden, use_curve)
        a = sample(starts, known_left, use_curve)
        b = sample(starts, known_right, use_curve)
        results["遮住" + name] = metrics((common, common), test)
        results["给出" + name] = metrics((a, b), test)
        if use_curve:
            results["对调折线"] = metrics((b, a), test)
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repeat", action="store_true", help="改用额外十组种子，分别重训")
    parser.add_argument("--near", action="store_true", help="两种动作的中心改成 ±0.1 厘米")
    parser.add_argument("--steps", type=int, choices=(1, 4, 16, 64), default=64,
                        help="每个模型使用几步欧拉法，默认 64")
    args = parser.parse_args()
    center = 0.1 if args.near else 1.5
    runs = range(1, 11) if args.repeat else [0]
    print(f"中心 ±{center} 厘米，{args.steps} 步，{len(runs)} 组。多组时显示各组平均。")
    results = [experiment(1000 * i, center, args.steps, show=not args.repeat) for i in runs]
    print("模型        左窗    中窗    右窗  左推为正  右推为正  总体距离  分组距离")
    for name in ("检查记录", "遮住直线", "遮住折线", "给出直线", "给出折线", "对调折线"):
        rows = [result[name] for result in results]
        a, b, c, d, e, pooled, separate = map(fmean, zip(*rows))
        line = f"{name}  {a:6.2%}  {b:6.2%}  {c:6.2%}   {d:6.2%}    {e:6.2%}"
        if name != "检查记录":
            line += f"    {pooled:6.3f}    {separate:6.3f}"
        print(line)
        if args.repeat:
            middle = [row[1] for row in rows]
            print(f"          中窗范围 {min(middle):.2%} 至 {max(middle):.2%}")


if __name__ == "__main__":
    main()
