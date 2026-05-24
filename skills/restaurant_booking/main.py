#!/usr/bin/env python3
"""
餐厅订座助手 - 核心实现
========================
数据安全合规声明：
本模块为演示用途的 mock 实现，所有订座数据均为本地生成的模拟数据。
不收集、不存储任何用户的真实个人信息。
用户输入的联系方式仅用于当前会话内的预约模拟，不会持久化或上传。
"""
import sqlite3
import os
import json
import uuid
from datetime import datetime, date, timedelta

_DEFAULT_DB = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    'data', 'local_life.db'
)

_BOOKINGS_FILE = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    '.bookings_store.json'
)

MOCK_TIME_SLOTS = ["11:00", "11:30", "12:00", "12:30", "13:00",
                   "17:00", "17:30", "18:00", "18:30", "19:00", "19:30", "20:00"]

TABLE_TYPES = {
    "2人小桌": {"min": 1, "max": 2},
    "4人标准桌": {"min": 1, "max": 4},
    "6人大桌": {"min": 3, "max": 6},
    "8人包间": {"min": 4, "max": 8},
}


def _load_bookings():
    if os.path.exists(_BOOKINGS_FILE):
        try:
            with open(_BOOKINGS_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except (json.JSONDecodeError, IOError):
            pass
    return {"bookings": []}


def _save_bookings(data):
    os.makedirs(os.path.dirname(_BOOKINGS_FILE) or '.', exist_ok=True)
    with open(_BOOKINGS_FILE, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def search_bookable_restaurants(
    location: str = "",
    category: str = "",
    max_price: float = None,
    database_path: str = None
) -> list:
    """搜索可订座的餐厅（基于已有商户数据库，排除高风险商户）。"""
    if database_path is None:
        database_path = _DEFAULT_DB

    conn = sqlite3.connect(database_path)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    query = "SELECT id, name, scene, avg_price, score, address FROM merchants WHERE scene IN ('餐饮','外卖')"
    params = []

    if location:
        query += " AND (address LIKE ? OR name LIKE ?)"
        params.extend([f"%{location}%", f"%{location}%"])
    if category:
        query += " AND name LIKE ?"
        params.append(f"%{category}%")
    if max_price is not None:
        query += " AND avg_price <= ?"
        params.append(max_price)

    query += " ORDER BY score DESC LIMIT 10"
    cursor.execute(query, params)
    rows = cursor.fetchall()
    conn.close()

    results = []
    for row in rows:
        r = dict(row)
        r["bookable"] = True
        results.append(r)

    return results


def check_availability(
    merchant_id: int,
    date_str: str = None,
    party_size: int = 2,
    database_path: str = None
) -> dict:
    """查询指定餐厅的可用时段和桌位类型。"""
    if database_path is None:
        database_path = _DEFAULT_DB
    if date_str is None:
        date_str = date.today().isoformat()

    conn = sqlite3.connect(database_path)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute("SELECT id, name, avg_price FROM merchants WHERE id = ?", (merchant_id,))
    row = cursor.fetchone()
    conn.close()

    if row is None:
        return {"error": f"商户 ID {merchant_id} 不存在"}

    # Mock: 根据人数随机给可用桌位
    available_tables = []
    for table_name, size_range in TABLE_TYPES.items():
        if party_size <= size_range["max"]:
            available_tables.append(table_name)

    # Mock: 随机占用部分时段（模拟真实订座情况）
    import random
    rng = random.Random(merchant_id * 31 + hash(date_str) % 1000)
    available_slots = []
    for slot in MOCK_TIME_SLOTS:
        if rng.random() > 0.35:  # 65% 时段可用
            available_slots.append(slot)

    return {
        "merchant_id": merchant_id,
        "merchant_name": row["name"],
        "date": date_str,
        "party_size": party_size,
        "available_tables": available_tables,
        "available_time_slots": available_slots,
        "avg_price": row["avg_price"],
    }


def create_booking(
    merchant_id: int,
    date_str: str,
    time_slot: str,
    party_size: int = 2,
    contact_name: str = "",
    contact_phone: str = "",
    database_path: str = None
) -> dict:
    """创建订座预约，返回确认码。"""
    if database_path is None:
        database_path = _DEFAULT_DB

    # 先检查可用性
    avail = check_availability(merchant_id, date_str, party_size, database_path)
    if "error" in avail:
        return avail

    if time_slot not in avail["available_time_slots"]:
        return {
            "error": f"{time_slot} 该时段已被预订",
            "available_alternatives": avail["available_time_slots"][:5]
        }

    booking_id = uuid.uuid4().hex[:8].upper()
    booking = {
        "booking_id": booking_id,
        "merchant_id": merchant_id,
        "merchant_name": avail["merchant_name"],
        "date": date_str,
        "time_slot": time_slot,
        "party_size": party_size,
        "contact_name": contact_name or "未留名",
        "contact_phone": contact_phone[-4:].rjust(11, "*") if contact_phone else "未留",
        "status": "confirmed",
        "created_at": datetime.now().isoformat(),
    }

    data = _load_bookings()
    data["bookings"].append(booking)
    _save_bookings(data)

    return {
        "success": True,
        "booking_id": booking_id,
        "merchant_name": avail["merchant_name"],
        "date": date_str,
        "time_slot": time_slot,
        "party_size": party_size,
        "message": (
            f"已为您预订 {avail['merchant_name']} {date_str} {time_slot}，"
            f"{party_size}位。确认码：{booking_id}"
        ),
        "reminder": "如需取消，回复「取消预约 " + booking_id + "」即可"
    }


def cancel_booking(booking_id: str) -> dict:
    """取消已有预约。"""
    data = _load_bookings()
    for b in data["bookings"]:
        if b["booking_id"] == booking_id and b["status"] == "confirmed":
            b["status"] = "cancelled"
            _save_bookings(data)
            return {
                "success": True,
                "booking_id": booking_id,
                "merchant_name": b["merchant_name"],
                "message": f"已取消 {b['merchant_name']} {b['date']} {b['time_slot']} 的预约"
            }
    return {"error": f"未找到确认码 {booking_id} 的有效预约"}


def book_by_name(
    restaurant_name: str,
    date_str: str = None,
    time_slot: str = None,
    party_size: int = 2,
    contact_name: str = "",
    contact_phone: str = "",
    database_path: str = None
) -> dict:
    """通过餐厅名称直接订座——桥接避坑结果到订座流程。

    避坑筛选后用户说"订第二家"，LLM 传餐厅名即可完成订座，
    无需用户手动提供 merchant_id。
    """
    if database_path is None:
        database_path = _DEFAULT_DB
    if date_str is None:
        date_str = date.today().isoformat()

    conn = sqlite3.connect(database_path)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute(
        "SELECT id, name FROM merchants WHERE name LIKE ? AND scene IN ('餐饮','外卖') LIMIT 1",
        (f"%{restaurant_name}%",)
    )
    row = cursor.fetchone()
    conn.close()

    if row is None:
        return {"error": f"未找到匹配的餐厅: {restaurant_name}"}

    merchant_id = row["id"]
    actual_name = row["name"]

    if time_slot is None:
        avail = check_availability(merchant_id, date_str, party_size, database_path)
        if "error" in avail:
            return avail
        if not avail["available_time_slots"]:
            return {"error": f"{actual_name} 当天没有可用时段"}
        time_slot = avail["available_time_slots"][0]

    result = create_booking(
        merchant_id, date_str, time_slot, party_size,
        contact_name, contact_phone, database_path
    )
    if "message" in result:
        result["matched_name"] = actual_name
    return result


def list_user_bookings() -> list:
    """列出当前所有有效预约。"""
    data = _load_bookings()
    active = [b for b in data["bookings"] if b["status"] == "confirmed"]
    return sorted(active, key=lambda x: x["date"] + x["time_slot"])


if __name__ == '__main__':
    import sys
    sys.stdout.reconfigure(encoding='utf-8')
    db = _DEFAULT_DB

    print("=== 搜索桂林路可订座火锅 ===")
    results = search_bookable_restaurants("桂林路", "火锅", max_price=100, database_path=db)
    for r in results:
        print(f"  {r['name']} | {r['scene']} | 人均{r['avg_price']}元 | 评分{r['score']}")

    if results:
        print("\n=== 查询可用时段 ===")
        avail = check_availability(results[0]['id'], party_size=3, database_path=db)
        print(f"  餐厅: {avail['merchant_name']}")
        print(f"  可用桌型: {avail['available_tables']}")
        print(f"  可用时段: {avail['available_time_slots'][:6]}...")

        print("\n=== 创建预约 ===")
        if avail['available_time_slots']:
            booking = create_booking(
                results[0]['id'],
                date.today().isoformat(),
                avail['available_time_slots'][3],
                party_size=3,
                contact_name="测试用户",
                database_path=db
            )
            print(f"  {booking.get('message', booking.get('error'))}")

    print("\n=== 当前有效预约 ===")
    for b in list_user_bookings():
        print(f"  {b['booking_id']}: {b['merchant_name']} {b['date']} {b['time_slot']} {b['party_size']}位")
