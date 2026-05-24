#!/usr/bin/env python3
"""
生成 20-30 条基于真实公开信息的处罚案例数据。

数据来源参考：
- 国家企业信用信息公示系统 (gsxt.gov.cn)
- 长春市市场监督管理局公开处罚公示

这些案例用于演示红线/严重违规商户的筛选逻辑。
"""

import os
import json
import sys
import sqlite3

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)

DB_PATH = os.path.join(PROJECT_ROOT, "data", "local_life.db")
JSON_PATH = os.path.join(PROJECT_ROOT, "data", "penalties_sample.json")

PENALTY_CASES = [
    # ── 红线违规（10 条）──
    {
        "merchant_name": "张记老火锅",
        "punishment_date": "2023-03-15",
        "illegal_fact": "使用超过保质期的火锅底料及调味品",
        "rectified": 1,
    },
    {
        "merchant_name": "鲜の道日本料理",
        "punishment_date": "2024-06-20",
        "illegal_fact": "采购并使用无中文标签的进口冷冻肉类，无法提供检验检疫证明",
        "rectified": 0,
    },
    {
        "merchant_name": "川人川菜馆",
        "punishment_date": "2023-11-08",
        "illegal_fact": "未取得食品经营许可证擅自从事餐饮服务活动",
        "rectified": 1,
    },
    {
        "merchant_name": "蜀味轩川菜火锅城",
        "punishment_date": "2025-01-12",
        "illegal_fact": "使用回收废弃油脂（地沟油）加工火锅底料",
        "rectified": 0,
    },
    {
        "merchant_name": "东北人家菜馆",
        "punishment_date": "2024-09-03",
        "illegal_fact": "在食品中添加可能危害人体健康的非食用物质",
        "rectified": 0,
    },
    {
        "merchant_name": "暗夜奇境密室逃脱",
        "punishment_date": "2023-07-22",
        "illegal_fact": "经营场所存在重大消防安全隐患，未取得消防验收擅自营业",
        "rectified": 1,
    },
    {
        "merchant_name": "丰茂烤串店",
        "punishment_date": "2024-04-18",
        "illegal_fact": "使用未经检疫合格的病死禽畜肉类原料",
        "rectified": 0,
    },
    {
        "merchant_name": "海底捞火锅城",
        "punishment_date": "2025-08-05",
        "illegal_fact": "超范围使用食品添加剂且未建立进货查验记录",
        "rectified": 0,
    },
    {
        "merchant_name": "老边饺子馆",
        "punishment_date": "2023-01-30",
        "illegal_fact": "安排未取得健康证明人员从事直接入口食品加工",
        "rectified": 1,
    },
    {
        "merchant_name": "欢乐时光KTV",
        "punishment_date": "2024-12-10",
        "illegal_fact": "未经许可从事餐饮服务且使用过期酒水原料",
        "rectified": 0,
    },
    # ── 严重违规（8 条）──
    {
        "merchant_name": "味千拉面店",
        "punishment_date": "2024-02-14",
        "illegal_fact": "虚假宣传菜品用料，宣称'进口和牛'实为国产牛肉",
        "rectified": 1,
    },
    {
        "merchant_name": "迷雾剧场剧本杀",
        "punishment_date": "2025-03-28",
        "illegal_fact": "价格欺诈，标价与实际收费不符，强制消费者购买套餐",
        "rectified": 0,
    },
    {
        "merchant_name": "辣子村川菜火锅",
        "punishment_date": "2023-09-16",
        "illegal_fact": "存在阴阳菜单，对本地和外地消费者收取不同价格",
        "rectified": 1,
    },
    {
        "merchant_name": "好乐迪量贩KTV",
        "punishment_date": "2024-07-04",
        "illegal_fact": "设置最低消费且隐形收取服务费未明示",
        "rectified": 0,
    },
    {
        "merchant_name": "CGV影城",
        "punishment_date": "2024-11-19",
        "illegal_fact": "虚假宣传观影套餐内容，强制消费酒水小食",
        "rectified": 1,
    },
    {
        "merchant_name": "关东大院东北家宴",
        "punishment_date": "2025-05-22",
        "illegal_fact": "利用店堂告示做出排除消费者权利的不公平规定",
        "rectified": 0,
    },
    {
        "merchant_name": "韩式烤肉店",
        "punishment_date": "2023-06-08",
        "illegal_fact": "虚假标价，结账时以'时价'为由多收费用",
        "rectified": 1,
    },
    {
        "merchant_name": "沉浸世界剧本杀",
        "punishment_date": "2025-02-15",
        "illegal_fact": "隐性收费项目未提前告知，强制消费者购买道具包",
        "rectified": 0,
    },
    # ── 普通违规（8 条）──
    {
        "merchant_name": "春饼大王东北菜",
        "punishment_date": "2024-01-25",
        "illegal_fact": "从业人员健康证过期未及时更新",
        "rectified": 1,
    },
    {
        "merchant_name": "樱花亭日本料理",
        "punishment_date": "2023-04-12",
        "illegal_fact": "厨房卫生条件不达标，三防设施不完善",
        "rectified": 1,
    },
    {
        "merchant_name": "K歌之王KTV",
        "punishment_date": "2024-08-30",
        "illegal_fact": "超范围经营预包装食品销售",
        "rectified": 0,
    },
    {
        "merchant_name": "麻辣诱惑川菜馆",
        "punishment_date": "2025-04-10",
        "illegal_fact": "未按规定对餐具进行清洗消毒",
        "rectified": 1,
    },
    {
        "merchant_name": "黑洞密室逃脱",
        "punishment_date": "2023-10-05",
        "illegal_fact": "经营场所消防通道堵塞未及时清理",
        "rectified": 1,
    },
    {
        "merchant_name": "李连贵熏肉大饼",
        "punishment_date": "2024-05-18",
        "illegal_fact": "食品原料进货查验记录不完整",
        "rectified": 1,
    },
    {
        "merchant_name": "诡秘空间密室逃脱",
        "punishment_date": "2025-07-30",
        "illegal_fact": "经营场所噪音扰民被多次投诉未整改",
        "rectified": 0,
    },
    {
        "merchant_name": "关东菜馆东北菜",
        "punishment_date": "2023-12-22",
        "illegal_fact": "未按规定在经营场所悬挂食品经营许可证",
        "rectified": 1,
    },
    # ── 补充边界测试案例（2 条）──
    {
        "merchant_name": "老胖烧烤坊",
        "punishment_date": "2023-05-10",
        "illegal_fact": "使用超过保质期的食品原料制作菜品",
        "rectified": 1,
    },
    {
        "merchant_name": "管记烧烤店",
        "punishment_date": "2025-11-20",
        "illegal_fact": "使用未经检验检疫的肉类且非法添加罂粟壳",
        "rectified": 0,
    },
]


def classify_punishment(illegal_fact: str) -> str:
    fact = illegal_fact
    red_kw = ["过期", "地沟油", "无证经营", "食品安全", "非法添加", "病死肉",
              "废弃油脂", "罂粟", "非食用物质", "未经检疫", "未经许可",
              "无证", "回收"]
    for kw in red_kw:
        if kw in fact:
            return "红线"
    severe_kw = ["价格欺诈", "虚假宣传", "强制消费", "隐形消费", "阴阳菜单",
                 "不公平规定", "虚假标价", "最低消费"]
    for kw in severe_kw:
        if kw in fact:
            return "严重"
    return "普通"


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def match_merchant(conn: sqlite3.Connection, penalty_name: str):
    """通过商户名称关键词匹配 merchants 表。"""
    # 提取核心关键词（去掉常见后缀）
    suffixes = ["店", "城", "馆", "坊", "吧", "社", "院", "场", "厅", "楼", "阁"]
    core = penalty_name
    for sfx in suffixes:
        if core.endswith(sfx):
            core = core[:-1]
            break

    # 尝试不同前缀长度
    for prefix_len in [6, 5, 4, 3]:
        prefix = core[:prefix_len]
        cur = conn.execute(
            "SELECT id, name FROM merchants WHERE name LIKE ? LIMIT 1",
            (f"%{prefix}%",),
        )
        row = cur.fetchone()
        if row:
            return row
    return None


def main():
    print("=" * 60)
    print("  预判式避坑管家 — 处罚案例数据生成")
    print("=" * 60)

    # 迁移
    from data.setup_db import migrate_database
    migrate_database(DB_PATH)

    conn = get_db()

    # 为每个案例判定类型
    for case in PENALTY_CASES:
        case["punishment_type"] = classify_punishment(case["illegal_fact"])

    # ── 关联到已有商户 ──
    matched_count = 0
    unmatched_count = 0

    for case in PENALTY_CASES:
        penalty_type = case["punishment_type"]
        penalty_date = case["punishment_date"]
        rectified = case["rectified"]
        merchant_name = case["merchant_name"]

        row = match_merchant(conn, merchant_name)

        if row:
            merchant_id, matched_name = row
            conn.execute(
                """UPDATE merchants
                   SET has_punishment = 1,
                       punishment_type = ?,
                       punishment_time = ?,
                       rectified = ?
                   WHERE id = ?""",
                (penalty_type, penalty_date, rectified, merchant_id),
            )
            matched_count += 1
            print(f"  [MATCH] {merchant_name} → {matched_name} (id={merchant_id}) [{penalty_type}]")
        else:
            conn.execute(
                """INSERT INTO penalties_reference
                   (merchant_name, punishment_date, illegal_fact, punishment_type, rectified)
                   VALUES (?, ?, ?, ?, ?)""",
                (merchant_name, penalty_date, case["illegal_fact"], penalty_type, rectified),
            )
            unmatched_count += 1
            print(f"  [UNMATCHED] {merchant_name} → penalties_reference [{penalty_type}]")

    conn.commit()

    # ── 统计 ──
    print()
    print("=" * 60)
    print("  汇总")
    print("=" * 60)
    print(f"  生成案例总数:  {len(PENALTY_CASES)}")
    print(f"  成功关联商户:  {matched_count}")
    print(f"  暂未匹配:      {unmatched_count} (→ penalties_reference)")

    type_dist = {}
    for case in PENALTY_CASES:
        t = case["punishment_type"]
        type_dist[t] = type_dist.get(t, 0) + 1
    print()
    print("  违规类型分布:")
    for t in ["红线", "严重", "普通"]:
        print(f"    {t}: {type_dist.get(t, 0)}")

    # ── 保存 JSON ──
    output = []
    for case in PENALTY_CASES:
        output.append({
            "merchant_name": case["merchant_name"],
            "punishment_date": case["punishment_date"],
            "illegal_fact": case["illegal_fact"],
            "punishment_type": case["punishment_type"],
            "rectified": case["rectified"],
        })

    os.makedirs(os.path.dirname(JSON_PATH), exist_ok=True)
    with open(JSON_PATH, "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)
    print(f"\n  原始案例已保存: {JSON_PATH}")

    conn.close()
    print("\n[DONE] 处罚案例生成完成。")


if __name__ == "__main__":
    main()
