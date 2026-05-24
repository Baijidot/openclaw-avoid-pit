#!/usr/bin/env python3
"""
从高德地图公开 API 获取长春商户 POI 数据，写入 merchants 表。

API Key 从环境变量 AMAP_API_KEY 读取。
合规: 仅使用高德地图开放平台合法公开接口，不涉及美团/点评数据。
"""

import os
import sys
import time
import sqlite3

import requests

# ── 配置 ──────────────────────────────────────────────
API_KEY = os.getenv("AMAP_API_KEY", "").strip()
if not API_KEY:
    print("[ERROR] 环境变量 AMAP_API_KEY 未设置。")
    print("        请先到 https://lbs.amap.com 申请 Key，然后执行:")
    print("        export AMAP_API_KEY=你的Key")
    sys.exit(1)

BASE_URL = "https://restapi.amap.com/v3"
CITY = "长春"
KEYWORDS = ["火锅", "川菜", "东北菜", "日料", "剧本杀", "密室逃脱", "KTV"]
REQUEST_TIMEOUT = 5
MAX_RETRIES = 1
USER_AGENT = (
    "OpenClaw-AvoidPit/1.0 (data-research project; "
    "contact: student-project@example.com)"
)

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)
DB_PATH = os.path.join(PROJECT_ROOT, "data", "local_life.db")

# ── 数据库 ────────────────────────────────────────────
def get_db() -> sqlite3.Connection:
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


# ── 场景归类 ──────────────────────────────────────────
def classify_scene(keyword: str, amap_type: str) -> str:
    k = keyword
    t = amap_type or ""
    if k in ("火锅", "川菜", "东北菜", "日料") or "餐饮" in t:
        return "餐饮"
    if k in ("剧本杀", "密室逃脱", "KTV") or "娱乐" in t or "休闲" in t:
        return "娱乐"
    return ""


# ── API 调用 ──────────────────────────────────────────
def fetch_poi_page(keyword: str, page: int):
    params = {
        "keywords": keyword,
        "city": CITY,
        "offset": 20,
        "page": page,
        "key": API_KEY,
        "extensions": "all",
    }
    for attempt in range(MAX_RETRIES + 1):
        try:
            resp = requests.get(
                f"{BASE_URL}/place/text",
                params=params,
                timeout=REQUEST_TIMEOUT,
                headers={"User-Agent": USER_AGENT},
            )
            resp.raise_for_status()
            data = resp.json()
            if data.get("status") != "1":
                print(f"  [WARN] API 返回错误: {data.get('info')} (关键词={keyword}, page={page})")
                return None
            return data
        except requests.Timeout:
            if attempt < MAX_RETRIES:
                print(f"  [RETRY] 请求超时，重试中... (关键词={keyword}, page={page})")
                time.sleep(1)
            else:
                print(f"  [SKIP] 请求超时，跳过 (关键词={keyword}, page={page})")
                return None
        except requests.RequestException as e:
            print(f"  [SKIP] 网络错误: {e} (关键词={keyword}, page={page})")
            return None
    return None


# ── 数据提取 ──────────────────────────────────────────
def extract_merchant(poi: dict, keyword: str) -> dict:
    biz_ext = poi.get("biz_ext", {}) or {}

    cost = biz_ext.get("cost") or poi.get("cost")
    if cost:
        try:
            cost = float(str(cost).replace("￥", "").replace("¥", "").strip())
        except (ValueError, TypeError):
            cost = None

    rating = biz_ext.get("rating") or poi.get("rating")
    if rating:
        try:
            rating = float(rating)
        except (ValueError, TypeError):
            rating = None

    amap_type = poi.get("type", "")
    if ";" in amap_type:
        amap_type = amap_type.split(";")[0]

    scene = classify_scene(keyword, amap_type)

    return {
        "platform_id": poi.get("id", ""),
        "name": poi.get("name", ""),
        "platform_name": keyword,
        "scene": scene,
        "address": poi.get("address", ""),
        "location": poi.get("location", ""),
        "avg_price": int(cost) if cost else None,
        "score": rating,
        "bad_review_rate": 0.0,
        "has_punishment": 0,
        "punishment_type": None,
        "punishment_time": None,
        "rectified": 0,
        "pit_labels": "",
        "business_hours": "",
        "official_link": "",
        "meituan_pit_type": None,
        "has_group_deal": 0,
        "group_deal_discount": None,
        "fake_review_risk": 0.0,
        "delivery_issue_rate": 0.0,
        "amap_type": amap_type,
    }


# ── 数据写入 ──────────────────────────────────────────
INSERT_SQL = """
INSERT OR IGNORE INTO merchants (
    platform_id, name, platform_name, scene, address, location,
    avg_price, score, bad_review_rate,
    has_punishment, punishment_type, punishment_time, rectified,
    pit_labels, business_hours, official_link,
    meituan_pit_type, has_group_deal, group_deal_discount,
    fake_review_risk, delivery_issue_rate
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
"""


def insert_merchants(conn: sqlite3.Connection, merchants: list) -> tuple:
    inserted = 0
    skipped = 0
    for m in merchants:
        try:
            cur = conn.execute(INSERT_SQL, (
                m["platform_id"],
                m["name"],
                m["platform_name"],
                m["scene"],
                m["address"],
                m["location"],
                m["avg_price"],
                m["score"],
                m["bad_review_rate"],
                m["has_punishment"],
                m["punishment_type"],
                m["punishment_time"],
                m["rectified"],
                m["pit_labels"],
                m["business_hours"],
                m["official_link"],
                m["meituan_pit_type"],
                m["has_group_deal"],
                m["group_deal_discount"],
                m["fake_review_risk"],
                m["delivery_issue_rate"],
            ))
            if cur.rowcount == 1:
                inserted += 1
            else:
                skipped += 1
        except sqlite3.Error as e:
            print(f"  [ERROR] 写入失败: {e} | {m.get('name', '?')}")
            skipped += 1
    conn.commit()
    return inserted, skipped


# ── 主流程 ────────────────────────────────────────────
def main():
    print("=" * 60)
    print("  预判式避坑管家 — 高德地图商户数据获取")
    print("=" * 60)
    print(f"  城市: {CITY}")
    print(f"  品类: {', '.join(KEYWORDS)}")
    print()

    # 执行数据库迁移
    from data.setup_db import migrate_database
    migrate_database(DB_PATH)

    conn = get_db()

    total_fetched = 0
    total_inserted = 0
    total_skipped = 0
    unclassified = []

    for keyword in KEYWORDS:
        print(f"[→] 正在获取: {keyword}")
        kw_fetched = 0
        kw_merchants = []

        for page in range(1, 4):
            data = fetch_poi_page(keyword, page)
            if data is None:
                break

            pois = data.get("pois", [])
            if not pois:
                break

            for poi in pois:
                m = extract_merchant(poi, keyword)
                kw_merchants.append(m)
                kw_fetched += 1
                if not m["scene"]:
                    unclassified.append(m["name"])

            count = int(data.get("count", 0))
            if page * 20 >= count:
                break
            time.sleep(0.3)

        total_fetched += kw_fetched
        inserted, skipped = insert_merchants(conn, kw_merchants)
        total_inserted += inserted
        total_skipped += skipped

        print(f"      获取 {kw_fetched} 条, 插入 {inserted}, 跳过 {skipped}")

    # ── 汇总 ────────────────────────────────────────────
    print()
    print("=" * 60)
    print("  汇总")
    print("=" * 60)
    print(f"  总共获取:  {total_fetched} 条")
    print(f"  成功插入:  {total_inserted} 条")
    print(f"  跳过(重复): {total_skipped} 条")

    if unclassified:
        print(f"\n  [WARN] {len(unclassified)} 个商户无法自动归类，scene 留空:")
        for name in unclassified[:10]:
            print(f"         - {name}")
        if len(unclassified) > 10:
            print(f"         ... 还有 {len(unclassified) - 10} 个")

    cur = conn.execute(
        "SELECT scene, COUNT(*) FROM merchants WHERE location IS NOT NULL AND location != '' "
        "GROUP BY scene ORDER BY COUNT(*) DESC"
    )
    print()
    print("  场景分布 (高德来源):")
    for scene, cnt in cur.fetchall():
        label = scene if scene else "(未归类)"
        print(f"    {label}: {cnt}")

    conn.close()
    print()
    print("[DONE] 高德数据获取完成。")


if __name__ == "__main__":
    main()
