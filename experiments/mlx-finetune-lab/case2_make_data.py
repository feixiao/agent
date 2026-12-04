"""实战案例 2 数据生成脚本：中文口语化工单 → 严格 JSON 提取（240 条）。"""

from __future__ import annotations

import argparse
import json
import random
from pathlib import Path

SYSTEM_PROMPT = (
    "你是工单结构化解析器。将用户输入解析为严格 JSON，禁止输出 Markdown 代码块或任何解释文字。"
    "字段：category(物流/退款/质量/账号/咨询), urgency(低/中/高), order_id(字符串或null), need_human(布尔值)。"
)

VALID_CATEGORIES = ("物流", "退款", "质量", "账号", "咨询")
VALID_URGENCIES = ("低", "中", "高")

TEMPLATES: list[tuple[str, str, bool, list[str]]] = [
    (
        "物流",
        "高",
        True,
        [
            "急死我了！{ord_txt}显示已经签收但我根本没收到货，今天就要用，马上帮我查！",
            "{ord_txt}物流卡在广州转运中心整整5天不动了，再不到货我要投诉了。",
            "快递员没打电话直接把{ord_txt}扔门口丢了，快找人处理！",
        ],
    ),
    (
        "物流",
        "中",
        False,
        [
            "麻烦帮忙看下{ord_txt}大概什么时候能送到？",
            "{ord_txt}昨天发货的，现在怎么查不到物流单号啊。",
            "想改一下{ord_txt}的收货地址，还没派送可以改吗？",
        ],
    ),
    (
        "退款",
        "高",
        True,
        [
            "{ord_txt}重复扣了我两次钱！立刻给我把多扣的退回来！",
            "已经退货一周了{ord_txt}退款还没到账，赶紧转人工处理。",
            "买错了刚取消{ord_txt}，钱怎么没原路退回？急用钱！",
        ],
    ),
    (
        "退款",
        "中",
        False,
        [
            "不想要了，{ord_txt}怎么申请仅退款？",
            "请问{ord_txt}七天无理由退货运费谁出呀？",
            "刚提交了{ord_txt}的退货申请，多久审核通过？",
        ],
    ),
    (
        "质量",
        "高",
        True,
        [
            "{ord_txt}收到的机器一插电就冒烟，太危险了，必须给个说法！",
            "刚拆开{ord_txt}屏幕就是碎的，包装都烂了，立刻安排赔付。",
            "{ord_txt}买的食物已经发霉变质，吃坏肚子你们负责吗？",
        ],
    ),
    (
        "质量",
        "中",
        True,
        [
            "{ord_txt}衣服拉链有点卡顿，能帮我换一件新的吗？",
            "收到的{ord_txt}少发了一个配件，麻烦补发一下。",
            "{ord_txt}耳机左耳声音明显比右耳小，是不是次品？",
        ],
    ),
    (
        "账号",
        "高",
        True,
        [
            "我账号好像被盗了！{ord_txt}不是我本人下的单，快帮我冻结！",
            "登录一直提示密码错误，绑定的手机号也收不到验证码，急死人了。",
            "账号突然被无缘无故封禁，里面还有余额，马上解封！",
        ],
    ),
    (
        "账号",
        "低",
        False,
        [
            "请问怎么修改账号绑定的邮箱地址？",
            "我想把实名认证信息更新一下，入口在哪里？",
            "怎么注销旧账号重新注册一个？",
        ],
    ),
    (
        "咨询",
        "低",
        False,
        [
            "这款商品支持开发票吗？能开增值税专票不？",
            "请问你们平时几点发货，周末发不发顺丰？",
            "买两件有满减优惠吗，保修期是几年？",
            "这个型号兼容 Mac Studio M4 吗？",
        ],
    ),
]

PREFIXES = ["", "你好，", "客服在吗？", "请问一下，", "喂，", "麻烦看下："]
SUFFIXES = ["", " 谢谢", "！", "，在线等", "，麻烦尽快回复", "。"]


def generate_dataset(
    output_dir: Path,
    total_count: int = 240,
    seed: int = 2026,
) -> dict[str, int]:
    if total_count < 10:
        raise ValueError("total_count 至少为 10")

    output_dir.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)

    records: list[dict] = []
    seen_texts: set[str] = set()
    max_attempts = total_count * 50
    attempts = 0

    while len(records) < total_count and attempts < max_attempts:
        attempts += 1
        cat, urg, human, tmpls = rng.choice(TEMPLATES)
        tmpl = rng.choice(tmpls)
        has_order = "{ord_txt}" in tmpl and rng.random() < 0.78
        if has_order:
            oid = f"ORD-{rng.randint(100000, 999999)}"
            ord_txt = rng.choice(
                [f"订单 {oid}", f"单号{oid}", f"订单号是{oid}的那个"]
            )
        else:
            oid = None
            ord_txt = rng.choice(["这单", "我刚买的这个", "我的订单"])

        user_msg = (
            rng.choice(PREFIXES)
            + tmpl.format(ord_txt=ord_txt)
            + rng.choice(SUFFIXES)
        )
        if user_msg in seen_texts:
            continue
        seen_texts.add(user_msg)

        target = {
            "category": cat,
            "urgency": urg,
            "order_id": oid,
            "need_human": human,
        }
        records.append(
            {
                "messages": [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user_msg},
                    {
                        "role": "assistant",
                        "content": json.dumps(target, ensure_ascii=False),
                    },
                ]
            }
        )

    if len(records) < total_count:
        raise RuntimeError(f"仅生成了 {len(records)} 条不重复样本，低于目标 {total_count}")

    rng.shuffle(records)
    n_valid = max(1, total_count // 8)
    n_test = max(1, total_count // 8)
    n_train = total_count - n_valid - n_test

    splits = {
        "train.jsonl": records[:n_train],
        "valid.jsonl": records[n_train : n_train + n_valid],
        "test.jsonl": records[n_train + n_valid :],
    }

    counts: dict[str, int] = {}
    for fname, subset in splits.items():
        path = output_dir / fname
        with path.open("w", encoding="utf-8") as f:
            for rec in subset:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        counts[fname] = len(subset)
    return counts


def main() -> None:
    parser = argparse.ArgumentParser(description="生成实战案例 2 中文工单 JSON 数据集")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path(__file__).resolve().parent / "case2_data",
    )
    parser.add_argument("--count", type=int, default=240)
    parser.add_argument("--seed", type=int, default=2026)
    args = parser.parse_args()

    counts = generate_dataset(args.output_dir, total_count=args.count, seed=args.seed)
    for fname, count in counts.items():
        print(f"已生成 {args.output_dir / fname} ({count} 条)")


if __name__ == "__main__":
    main()
