"""机械臂推小车。用计数学习，再把所有两步分支的概率加起来。

直接运行本文件即可。只用 Python 标准库，所有数据都为教学虚构。
"""

from collections import Counter
from fractions import Fraction


# 每行依次是上一格、当前格、动作、四次独立试验各自的下一格。
RECORDS = [
    (0, 0, "推", [1, 1, 1, 0]),
    (0, 0, "刹", [0, 0, 0, 0]),
    (0, 1, "推", [2, 2, 2, 2]),
    (0, 1, "刹", [1, 1, 1, 2]),
    (1, 1, "刹", [1, 1, 1, 1]),
]

# 三种方案第一拍都推。字典的键是第一拍之后的格子，值是第二拍的动作。
PLANS = [
    ("A 先推后刹", {0: "刹", 1: "刹"}),
    ("B 连推两次", {0: "推", 1: "推"}),
    ("C 看后再选", {0: "推", 1: "刹"}),
]


def learn(records):
    """积累每种历史和动作下各个结果的出现次数。"""
    counts = {}
    for previous, current, action, outcomes in records:
        key = (previous, current, action)
        if key not in counts:
            counts[key] = Counter()
        counts[key].update(outcomes)
    return counts


def predict(counts, previous, current, action):
    """用次数除以总次数。Fraction 可保留精确的分数。"""
    row = counts.get((previous, current, action))
    if not row:
        raise ValueError(f"缺少记录 {previous} -> {current}，动作{action}，无法估计")
    total = sum(row.values())
    return {position: Fraction(n, total) for position, n in row.items()}


def two_steps(counts, second_action):
    """先推。对每个可能的中间位置，再往前推演一拍。"""
    final = Counter()
    for middle, p_first in predict(counts, 0, 0, "推").items():
        action = second_action[middle]
        # 历史从 (0, 0) 更新为 (0, middle)。
        next_positions = predict(counts, 0, middle, action)
        for end, p_second in next_positions.items():
            final[end] += p_first * p_second
    return final


def show(title, counts):
    print(title)
    for name, second_action in PLANS:
        end = two_steps(counts, second_action)
        print(f"{name}    第0格 {end[0]}    第1格 {end[1]}    第2格 {end[2]}")


def main():
    model = learn(RECORDS)
    show("从原记录学到的预测", model)

    # 人为规定新地面的真实规则。每行四张等可能的签，每次都重新抽。
    # 只把“从起点推到 1”和“刚到 1 刹住”的概率都调到 1/2。
    new_floor = model.copy()
    new_floor[(0, 0, "推")] = Counter([1, 1, 0, 0])
    new_floor[(0, 1, "刹")] = Counter([1, 1, 2, 2])
    show("假设换到另一种地面，按新规则计算", new_floor)

    # 主动查一次没见过的组合，展示模型的边界。
    try:
        predict(model, 0, 2, "推")
    except ValueError as problem:
        print(problem)


if __name__ == "__main__":
    main()
