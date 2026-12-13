"""手设的四行小网络，追踪一个未来块。配合《一块数字的旅程.md》阅读。"""

from math import exp, log


def read(query, keys, values, visible):
    """算一行注意力。每个查询只有一个数，缩放因子为 √1。"""
    scores = [query * k for k in keys]
    amounts = [exp(s) if allowed else 0 for s, allowed in zip(scores, visible)]
    total = sum(amounts)
    weights = [a / total for a in amounts]
    output = sum(w * v for w, v in zip(weights, values))
    return weights, output


def network(x, sigma, action, hide_action=False):
    """一次调用。已知三行保持原样，只给未来块预测速度。"""
    # 三列分别是内容、动作标记、噪声系数。只有未来块需要去噪。
    rows = [
        (1, 0, 0),          # 文字
        (-2, 0, 0),         # 首帧
        (action, 1, 0),     # 动作
        (x, 0, sigma),      # 未来
    ]
    queries = [row[0] for row in rows]
    keys = [row[1] * log(2) for row in rows]
    values = [row[0] for row in rows]

    # 对照文字行和未来行。单层中，另两行的查询结果不会传给未来行。
    text_weights, text_output = read(queries[0], keys, values, [True, False, False, False])
    assert text_weights == [1, 0, 0, 0] and text_output == 1
    visible = [True, True, not hide_action, True]
    weights, output = read(queries[3], keys, values, visible)

    # 注意力输出只加回第一列。末端用系数 (-1, 0, 2) 和偏置 -1。
    residual = x + output
    speed = -residual + 2 * sigma - 1
    return weights, output, residual, speed


def rollout(action, hide_action=False):
    """复用同一套参数，欧拉法从 1 走到 0。"""
    x = 1.0
    print(f"\n动作编码 {action:+d}，未来块{'看不到' if hide_action else '能看到'}动作")
    for sigma, next_sigma in [(1.0, 0.5), (0.5, 0.0)]:
        weights, output, residual, speed = network(x, sigma, action, hide_action)
        new_x = x + (next_sigma - sigma) * speed
        print(f"  σ={sigma:g}  输入={x:g}  权重（文字、首帧、动作、未来）",
              " ".join(f"{w:.4f}" for w in weights))
        print(f"  读回={output:g}  加回后={residual:g}  速度={speed:g}  新草稿={new_x:g}")
        x = new_x
    return x


if __name__ == "__main__":
    for hidden in (False, True):
        for code in (5, -5):
            rollout(code, hidden)
