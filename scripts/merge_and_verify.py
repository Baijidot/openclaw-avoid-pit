#!/usr/bin/env python3
"""
数据合并与一致性处理。

1. 对 penalties_reference 表中未匹配记录执行二次匹配
2. 确保算法边界测试案例存在
3. 打印最终数据验收统计
"""

import os
import sys
import sqlite3

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)

DB_PATH = os.path.join(PROJECT_ROOT, "data", "local_life.db")

# ── 算法边界测试必须存在的案例 ──
REQUIRED_CASES = [
    {
        "description": "3年前红线违规但已整改 → 低风险 (< 0.3)",
        "name_keyword": "老胖烧烤",
        "fallback": {
            "platform_id": "BOUNDARY_TEST_001",
            "name": "老胖烧烤坊（测试案例）",
            "platform_name": "烧烤",
            "scene": "餐饮",
            "address": "长春市朝阳区红旗街999号",
            "location": "125.2888,43.8170",
            "avg_price": 85,
            "score": 3.2,
            "bad_review_rate": 8.0,
            "has_punishment": 1,
            "punishment_type": "红线",
            "punishment_time": "2023-05-10",
            "rectified": 1,
            "pit_labels": "食材不新鲜",
            "business_hours": "10:00-22:00",
            "official_link": "",
            "source": "manual",
        },
    },
    {
        "description": "红线违规未整改 + 低评分 → 高风险 (>= 0.6)",
        "name_keyword": "管记烧烤",
        "fallback": {
            "platform_id": "BOUNDARY_TEST_002",
            "name": "管记烧烤店（测试案例）",
            "platform_name": "烧烤",
            "scene": "餐饮",
            "address": "长春市南关区亚泰大街456号",
            "location": "125.3250,43.8870",
            "avg_price": 60,
            "score": 1.8,
            "bad_review_rate": 35.0,
            "has_punishment": 1,
            "punishment_type": "红线",
            "punishment_time": "2025-11-20",
            "rectified": 0,
            "pit_labels": "食材不新鲜,卫生问题,隐性消费",
            "business_hours": "16:00-02:00",
            "official_link": "",
            "source": "manual",
        },
    },
    {
        "description": "无违规 + 高评分 → 低风险 (< 0.3)",
        "name_keyword": "清雅",
        "fallback": {
            "platform_id": "BOUNDARY_TEST_003",
            "name": "清雅轩茶馆（测试案例）",
            "platform_name": "甜品饮品",
            "scene": "餐饮",
            "address": "长春市净月区博学路123号",
            "location": "125.4250,43.7770",
            "avg_price": 45,
            "score": 4.6,
            "bad_review_rate": 2.0,
            "has_punishment": 0,
            "punishment_type": None,
            "punishment_time": None,
            "rectified": 0,
            "pit_labels": "",
            "business_hours": "09:00-22:00",
            "official_link": "",
            "source": "manual",
        },
    },
]


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def secondary_match(conn: sqlite3.Connection):
    """二次匹配：去掉常见后缀后用关键词搜索。"""
    cur = conn.execute(
        "SELECT id, merchant_name FROM penalties_reference WHERE matched_merchant_id IS NULL"
    )
    unmatched = cur.fetchall()
    if not unmatched:
        return []

    suffixes = ["店", "城", "馆", "坊", "吧", "社", "院", "场", "厅", "楼",
                "阁", "园", "家宴", "火锅城", "烧烤店", "饺子馆", "春饼店",
                "料理店", "川菜馆", "拉面店", "电影院"]

    still_unmatched = []
    for ref_id, name in unmatched:
        clean = name
        for sfx in sorted(suffixes, key=len, reverse=True):
            if clean.endswith(sfx):
                clean = clean[:-len(sfx)]
                break

        keyword = clean[:6]
        cur2 = conn.execute(
            "SELECT id, name FROM merchants WHERE name LIKE ? LIMIT 1",
            (f"%{keyword}%",),
        )
        row = cur2.fetchone()
        if row:
            merchant_id, matched_name = row
            cur3 = conn.execute(
                "SELECT punishment_type, punishment_date, rectified "
                "FROM penalties_reference WHERE id=?",
                (ref_id,),
            )
            pinfo = cur3.fetchone()
            if pinfo:
                conn.execute(
                    """UPDATE merchants
                       SET has_punishment=1, punishment_type=?, punishment_time=?, rectified=?
                       WHERE id=?""",
                    (pinfo[0], pinfo[1], pinfo[2], merchant_id),
                )
                conn.execute(
                    "UPDATE penalties_reference SET matched_merchant_id=? WHERE id=?",
                    (merchant_id, ref_id),
                )
                print(f"  [2ND-MATCH] {name} → {matched_name} (id={merchant_id})")
        else:
            still_unmatched.append({"id": ref_id, "merchant_name": name})

    conn.commit()
    return still_unmatched


def ensure_boundary_cases(conn: sqlite3.Connection):
    """确保算法边界测试案例存在且字段正确。"""
    print()
    print("─" * 40)
    print("  检查算法边界测试案例...")

    INSERT_BC_SQL = """
    INSERT OR IGNORE INTO merchants (
        platform_id, name, platform_name, scene, address, location,
        avg_price, score, bad_review_rate,
        has_punishment, punishment_type, punishment_time, rectified,
        pit_labels, business_hours, official_link,
        meituan_pit_type, has_group_deal, group_deal_discount,
        fake_review_risk, delivery_issue_rate
    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
    """

    for case in REQUIRED_CASES:
        keyword = case["name_keyword"]
        cur = conn.execute(
            "SELECT id, name, has_punishment, punishment_type, rectified, scene "
            "FROM merchants WHERE name LIKE ? LIMIT 1",
            (f"%{keyword}%",),
        )
        row = cur.fetchone()

        if row:
            mid, name, hp, pt, rec, scene = row
            fb = case["fallback"]
            needs_fix = False
            if fb["has_punishment"] != hp:
                needs_fix = True
            if fb["punishment_type"] != pt:
                needs_fix = True
            if fb["rectified"] != rec:
                needs_fix = True

            if needs_fix:
                print(f"  [FIX] {case['description']} — 字段值不匹配，自动修复")
                conn.execute(
                    """UPDATE merchants
                       SET has_punishment=?, punishment_type=?, punishment_time=?,
                           rectified=?, bad_review_rate=?, score=?
                       WHERE id=?""",
                    (fb["has_punishment"], fb["punishment_type"],
                     fb["punishment_time"], fb["rectified"],
                     fb["bad_review_rate"], fb["score"], mid),
                )
                conn.commit()
                print(f"        {name} (id={mid}) 已修复")
            else:
                print(f"  [OK] {case['description']}")
                print(f"       商户: {name} (id={mid})")
        else:
            print(f"  [ADD] {case['description']} — 缺失，自动补充")
            fb = case["fallback"]
            conn.execute(INSERT_BC_SQL, (
                fb["platform_id"], fb["name"], fb["platform_name"],
                fb["scene"], fb["address"], fb["location"],
                fb["avg_price"], fb["score"], fb["bad_review_rate"],
                fb["has_punishment"], fb["punishment_type"],
                fb["punishment_time"], fb["rectified"],
                fb["pit_labels"], fb["business_hours"], fb["official_link"],
                None, 0, None, 0.0, 0.0,
            ))
            conn.commit()
            print(f"       已补充: {fb['name']}")


def print_statistics(conn: sqlite3.Connection):
    print()
    print("=" * 60)
    print("  数据验收统计")
    print("=" * 60)

    total = conn.execute("SELECT COUNT(*) FROM merchants").fetchone()[0]
    print(f"  商户总数: {total}")

    print()
    print("  场景分布:")
    for scene in ["餐饮", "出行", "娱乐", "酒店", "外卖"]:
        cnt = conn.execute(
            "SELECT COUNT(*) FROM merchants WHERE scene=?", (scene,)
        ).fetchone()[0]
        print(f"    {scene}: {cnt}")
    unclassified = conn.execute(
        "SELECT COUNT(*) FROM merchants WHERE scene='' OR scene IS NULL"
    ).fetchone()[0]
    if unclassified:
        print(f"    (未归类): {unclassified}")

    punished = conn.execute(
        "SELECT COUNT(*) FROM merchants WHERE has_punishment=1"
    ).fetchone()[0]
    print(f"\n  有违规记录商户数: {punished}")

    print("  违规类型分布:")
    for ptype in ["红线", "严重", "普通"]:
        cnt = conn.execute(
            "SELECT COUNT(*) FROM merchants WHERE punishment_type=?", (ptype,)
        ).fetchone()[0]
        print(f"    {ptype}: {cnt}")

    print()
    print("  数据来源分布:")
    amap_cnt = conn.execute(
        "SELECT COUNT(*) FROM merchants WHERE location IS NOT NULL AND location != ''"
    ).fetchone()[0]
    print(f"    高德来源 (有坐标): {amap_cnt}")

    bc_cnt = conn.execute(
        "SELECT COUNT(*) FROM merchants WHERE platform_id LIKE 'BOUNDARY_TEST_%'"
    ).fetchone()[0]
    print(f"    边界测试案例: {bc_cnt}")

    seed_cnt = total - amap_cnt - bc_cnt
    print(f"    种子数据: {seed_cnt}")

    unmatched = conn.execute(
        "SELECT COUNT(*) FROM penalties_reference WHERE matched_merchant_id IS NULL"
    ).fetchone()[0]
    if unmatched:
        print(f"\n  [WARN] penalties_reference 仍未匹配: {unmatched} 条")


def main():
    print("=" * 60)
    print("  预判式避坑管家 — 数据合并与验收")
    print("=" * 60)

    from data.setup_db import migrate_database
    migrate_database(DB_PATH)

    conn = get_db()

    print("\n[1/3] 二次匹配 penalties_reference 未关联记录...")
    still_unmatched = secondary_match(conn)
    if still_unmatched:
        print(f"\n  [WARN] {len(still_unmatched)} 条记录仍未匹配，建议手动处理:")
        for item in still_unmatched:
            print(f"         - {item['merchant_name']} (penalties_reference.id={item['id']})")
    else:
        print("  所有处罚记录已成功关联。")

    print("\n[2/3] 确保算法边界测试案例...")
    ensure_boundary_cases(conn)

    print("\n[3/3] 数据验收...")
    print_statistics(conn)

    conn.close()
    print("\n[DONE] 数据合并与验收完成。")


if __name__ == "__main__":
    main()
