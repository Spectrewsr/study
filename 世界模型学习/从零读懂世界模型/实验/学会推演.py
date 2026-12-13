"""离线小实验：从虚构的单步位移记录拟合条件速度场，从新噪声生成下一拍。
仅需 Python 3 标准库。每个动作、每个噪声水平单独拟合一条直线。
"""

import sys
from random import Random
from statistics import fmean, pstdev


def records(n, seed):
    """造一批虚构的重复试验。所有试验都从同一位置开始，单位为厘米。"""
    rng = Random(seed)
    return {
        action: [rng.gauss(center, 0.5) for _ in range(n)]
        for action, center in [("左推", -1.5), ("右推", 1.5)]
    }


def fit_line(xs, ys):
    """用最小二乘法选择斜率和截距，预测 y = slope * x + offset。"""
    mx, my = fmean(xs), fmean(ys)
    denominator = sum((x - mx) ** 2 for x in xs)
    if denominator == 0:
        raise ValueError("这一批输入没有变化，无法确定直线的斜率。")
    slope = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / denominator
    return slope, my - slope * mx


def train(clean, steps, seed):
    """老师能看到干净结果和噪声，拟合时只交给模型混合值和速度标签。"""
    if not clean or not isinstance(steps, int) or steps <= 0:
        raise ValueError("需要训练记录和正整数步数。")
    rng = Random(seed)
    noise = [rng.gauss(0, 1) for _ in clean]
    labels = [e - x0 for x0, e in zip(clean, noise)]
    model = []
    for k in range(steps, 0, -1):
        sigma = k / steps
        mixed = [(1 - sigma) * x0 + sigma * e for x0, e in zip(clean, noise)]
        model.append(fit_line(mixed, labels))
    return model


def sample(model, initial):
    """新试验只能用学到的系数和起始噪声。把 σ 从 1 降到 0。"""
    x = initial
    for slope, offset in model:
        speed = slope * x + offset
        x = x - speed / len(model)
    return x


def report(name, values):
    middle = sum(abs(x) < 0.5 for x in values) / len(values)
    print(f"{name}  均值 {fmean(values):+.3f}  标准差 {pstdev(values):.3f}  靠近原点 {middle:5.1%}")


def main():
    # 训练、检查、生成分别使用不同的随机种子。各行复用同一批生成起点，方便对照。
    data = records(4000, 71)
    test = records(4000, 83)
    rng = Random(97)
    starts = [rng.gauss(0, 1) for _ in range(4000)]
    for action in ("左推", "右推"):
        print("\n动作", action)
        report("独立检查记录", test[action])
        for steps in (1, 4, 16, 64):
            model = train(data[action], steps, 101)
            report(f"{steps:2d} 步生成   ", [sample(model, e) for e in starts])
        print(f"同一个出发数 0.3，用 64 步生成 {sample(model, 0.3):+.3f} 厘米")

    print("\n遮掉动作，只学一套直线")
    report("混合检查记录", test["左推"] + test["右推"])
    model = train(data["左推"] + data["右推"], 64, 113)
    report("64 步生成   ", [sample(model, e) for e in starts])


def repeat():
    """改变所有种子，复算“靠近原点”比例。与单次例子一样只用 64 步。"""
    results = {"检查": [], "左推": [], "右推": [], "混合": []}
    for i in range(30):
        offset = 1000 * i
        data = records(4000, 71 + offset)
        test = records(4000, 83 + offset)
        rng = Random(97 + offset)
        starts = [rng.gauss(0, 1) for _ in range(4000)]
        data["混合"] = data["左推"] + data["右推"]
        sets = {"检查": test["左推"] + test["右推"]}
        for action, values in data.items():
            model = train(values, 64, (113 if action == "混合" else 101) + offset)
            sets[action] = [sample(model, e) for e in starts]
        for name, values in sets.items():
            results[name].append(sum(abs(x) < 0.5 for x in values) / len(values))
    for name, values in results.items():
        print(f"{name}  30 组平均 {fmean(values):.2%}  范围 {min(values):.2%} 到 {max(values):.2%}")


if __name__ == "__main__":
    if sys.argv[1:] == ["--repeat"]:
        repeat()
    else:
        main()
