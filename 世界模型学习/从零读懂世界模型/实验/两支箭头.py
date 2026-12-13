"""复算《两支箭头》里的表格。只需 Python 标准库，所有输入固定。"""

from math import sqrt


def labels(clean, noise, sigma):
    """训练时知道一对端点，可以算出中间点、单条速度标签和条件得分。"""
    if not 0 < sigma <= 1:
        raise ValueError("计算条件得分需要 0 < σ ≤ 1")
    x0, y0 = clean
    e1, e2 = noise
    point = ((1 - sigma) * x0 + sigma * e1, (1 - sigma) * y0 + sigma * e2)
    velocity = (e1 - x0, e2 - y0)
    score = (-e1 / sigma, -e2 / sigma)
    return point, velocity, score


def average(a, b):
    return ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)


def fields(point, sigma):
    """横轴高斯例子的精确公式。只给当前位置和噪声水平。"""
    if not 0 < sigma <= 1:
        raise ValueError("二维场只在 0 < σ ≤ 1 时计算")
    x, y = point
    a = (1 - sigma) ** 2 + sigma ** 2
    score = (-x / a, -y / sigma ** 2)
    velocity = ((2 * sigma - 1) * x / a, y / sigma)
    return score, velocity


def step(point, sigma, next_sigma):
    """降噪的欧拉步。用正向速度乘以负的步长。"""
    if not 0 <= next_sigma < sigma <= 1:
        raise ValueError("请从较高的噪声水平走向较低的噪声水平，最低为 0")
    x, y = point
    _, (vx, vy) = fields(point, sigma)
    change = next_sigma - sigma
    return (x + change * vx, y + change * vy)


def euler(start, steps):
    """从 σ=1 均匀走到 0。最后一次只用 σ=1/steps 处的速度。"""
    if type(steps) is not int or steps < 1:
        raise ValueError("步数必须是正整数")
    point = start
    for i in range(steps, 0, -1):
        point = step(point, i / steps, (i - 1) / steps)
    return point


def exact(start, sigma):
    """只用于核对。这条解析轨迹从 σ=1 的 start 出发。"""
    if not 0 <= sigma <= 1:
        raise ValueError("噪声水平应在 0 到 1 之间")
    a = (1 - sigma) ** 2 + sigma ** 2
    return (start[0] * sqrt(a), start[1] * sigma)


def main():
    print("一  两条人为选取的训练记录")
    point_a, va, sa = labels((2, 0), (0, 1), 0.5)
    point_b, vb, sb = labels((0, 0), (2, 1), 0.5)
    print("甲  位置", point_a, "速度", va, "条件得分", sa)
    print("乙  位置", point_b, "速度", vb, "条件得分", sb)
    print("等权平均  速度", average(va, vb), "得分", average(sa, sb))

    print("\n二  固定橙点 (1, 0.5)，改变噪声水平")
    orange = (1, 0.5)
    for sigma in (1, 0.75, 0.5, 0.25):
        (sx, sy), (vx, vy) = fields(orange, sigma)
        print(f"σ={sigma:.2f}  Score ({sx:.2f}, {sy:.2f})  降噪方向 ({0-vx:.2f}, {-vy:.2f})")

    print("\n三  从橙点出发，σ 从 0.5 降到 0.4")
    print("一步欧拉", step(orange, 0.5, 0.4))
    print("精确位置", exact((sqrt(2), 1), 0.4))

    start = (1, 1)
    target = exact(start, 0)
    print("\n四  从", start, "出发，σ 从 1 降到 0，精确终点", target)
    for steps in (1, 2, 4, 8, 30):
        x, y = euler(start, steps)
        print(f"{steps:2} 步  终点 ({x:.6f}, {y:.6f})  横向误差 {abs(x - target[0]):.6f}")


if __name__ == "__main__":
    main()
