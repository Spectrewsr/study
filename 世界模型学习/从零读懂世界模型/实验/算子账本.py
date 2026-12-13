"""Cosmos3-Edge 前向动力学的纸笔估算。只依赖 Python 标准库，不加载模型。

在本目录运行 python 算子账本.py --help。假设和边界见同名 Markdown。
"""

import argparse


LAYERS = 28
HEADS = 16
D = HEADS * 128       # 每行 Q 的总宽度，也是隐藏宽度
KV = 8 * 128          # 每行 K 或 V 的总宽度
FF = 9216             # MLP 中间宽度
PATCH = 2 * 2 * 48    # 每个视频块包含的潜变量数
B = 2                 # 假定矩阵的每个数都占 2 字节


def linear(rows, width_in, width_out, weight_sets=2):
    """返回乘加次数、读字节、写字节。文本和生成分支各有一套权重。"""
    mac = rows * width_in * width_out
    read = B * (rows * width_in + weight_sets * width_in * width_out)
    write = B * rows * width_out
    return mac, read, write


def attention(queries, keys, pairs):
    """一个分支的 QK 转置乘和按权重汇总 V。pairs 是每个查询头可见的配对数。"""
    mac = 2 * D * pairs
    read = B * (queries * D + 2 * keys * KV)
    write = B * queries * D
    return mac, read, write


def main():
    parser = argparse.ArgumentParser(description="估算一段视频的部分算子，默认文本长度是假设值。")
    parser.add_argument("--height", type=int, default=256, help="有效图高，32 的正倍数")
    parser.add_argument("--width", type=int, default=256, help="有效图宽，32 的正倍数")
    parser.add_argument("--actions", type=int, default=16, help="单段动作步数，4 的正倍数")
    parser.add_argument("--text", type=int, default=64, help="含模板及特殊标记的文本长度")
    parser.add_argument("--steps", type=int, default=30, help="单段采样步数，每步一次网络前向")
    args = parser.parse_args()
    if min(vars(args).values()) <= 0:
        parser.error("所有参数都应为正整数。")
    if args.height % 32 or args.width % 32 or args.actions % 4:
        parser.error("本练习只算无补边的形状。高、宽须为 32 的倍数，动作步数须为 4 的倍数。")

    blocks = (args.height // 32) * (args.width // 32)
    future = blocks * (args.actions // 4)
    t = args.text
    g = blocks + future + args.actions
    n = t + g
    causal = t * (t + 1) // 2
    full = g * n
    print(f"图像 {args.height}×{args.width}，首帧块 {blocks}，未来块 {future}，动作 {args.actions}")
    print(f"假设文本 T={t}，生成分支 G={g}，总长 N={n}")
    print(f"每个查询头可见配对 {causal:,} + {full:,} = {causal + full:,}")

    layer = {
        "Q 投影": linear(n, D, D),
        "K 投影": linear(n, D, KV),
        "V 投影": linear(n, D, KV),
        "文本注意力": attention(t, t, causal),
        "生成注意力": attention(g, n, full),
        "注意力输出投影": linear(n, D, D),
        "MLP 升维": linear(n, D, FF),
        "MLP 降维": linear(n, FF, D),
    }
    head = linear(future, D, PATCH, weight_sets=1)
    print("\n各算子独立冷启动，每套权重只读一次。依次列出 MAC、最少读写字节（忽略偏置）")
    for name, (mac, read, write) in layer.items():
        print(f"{name}    {mac:,} MAC    读 {read:,} B    写 {write:,} B")
    print(f"末尾 proj_out    {head[0]:,} MAC    读 {head[1]:,} B    写 {head[2]:,} B")

    per_layer = sum(cost[0] for cost in layer.values())
    per_step = LAYERS * per_layer + head[0]
    print(f"\n仅计上述乘加。单层 {per_layer:,}，单步 {per_step:,}，{args.steps} 步 {args.steps * per_step:,}")
    dense_bytes = 2 * B * HEADS * (t * t + full)
    print(f"另做假设。若每层把两支完整分数矩阵写出再读回一次，需 {dense_bytes:,} B/层。")


if __name__ == "__main__":
    main()
