#!/usr/bin/env python3
"""
主动推送引擎 - Mock 事件生成器
==============================
数据安全合规声明：
本模块为演示用途，所有事件均为基于本地数据库的模拟生成。
不连接任何外部服务，不收集用户个人信息。
仅用于展示"管家 7×24 主动服务"的产品形态。
"""
import sqlite3
import os
import random
import json
from datetime import datetime, date, timedelta

try:
    _DEFAULT_DB = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        'data', 'local_life.db'
    )
except NameError:
    _DEFAULT_DB = os.path.join(os.getcwd(), 'data', 'local_life.db')

# 事件模板
EVENT_TEMPLATES = {
    "price_drop": {
        "emoji": "💰",
        "title": "收藏商户限时优惠",
        "template": "你关注的 {name} 今天有团购优惠，{discount}折起，人均低至{low_price}元。要去看看吗？回复「订座」帮你预约。"
    },
    "new_risk": {
        "emoji": "⚠️",
        "title": "风险变动提醒",
        "template": "你收藏的 {name} 最近收到{count}条新差评，风险评分从 {old_score} 升至 {new_score}。建议谨慎选择。"
    },
    "traffic_alert": {
        "emoji": "🚧",
        "title": "出行预警",
        "template": "明天 {route} 路段有施工（预计工期至{end_date}），建议绕行或选择地铁出行。"
    },
    "weather_tip": {
        "emoji": "🌧️",
        "title": "天气出行提示",
        "template": "明天 {city} 预计有{weather}，出门记得带伞。如需打车回家，回复「打车」我帮你叫车。"
    },
    "new_shop": {
        "emoji": "🆕",
        "title": "新店发现",
        "template": "{location}商圈新开了一家 {name}（{scene}），评分{score}，目前零违规记录，看起来不错！"
    },
    "booking_reminder": {
        "emoji": "⏰",
        "title": "预约提醒",
        "template": "提醒：你预约的 {name} {date} {time_slot} 还有{hours}小时。如需取消，回复「取消预约 {booking_id}」。"
    },
}


def generate_daily_events(database_path: str = None, city: str = "长春") -> list:
    """生成当日主动推送事件列表。"""
    if database_path is None:
        database_path = _DEFAULT_DB

    events = []
    rng = random.Random(date.today().toordinal())

    conn = sqlite3.connect(database_path)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    # 1. 随机选 1 家商户做"限时优惠"推送
    cursor.execute(
        "SELECT id, name, scene, avg_price, score FROM merchants "
        "WHERE avg_price > 0 AND scene IN ('餐饮','外卖') "
        "ORDER BY RANDOM() LIMIT 1"
    )
    row = cursor.fetchone()
    if row:
        discount = rng.choice([6.8, 7.5, 7.8, 8.0, 8.5])
        events.append({
            "type": "price_drop",
            "emoji": "💰",
            "title": "收藏商户限时优惠",
            "message": (
                f"你关注的 {row['name']} 今天有团购优惠，{discount}折起，"
                f"人均低至{int(row['avg_price'] * discount / 10)}元。要去看看吗？回复「订座」帮你预约。"
            ),
            "priority": "medium",
        })

    # 2. 随机选 1 家有违规商户做"风险变动提醒"
    cursor.execute(
        "SELECT id, name, bad_review_rate FROM merchants "
        "WHERE has_punishment = 1 AND bad_review_rate > 10 "
        "ORDER BY RANDOM() LIMIT 1"
    )
    row = cursor.fetchone()
    if row:
        old_score = round(row['bad_review_rate'] / 100, 2)
        new_score = round(old_score + rng.uniform(0.02, 0.10), 2)
        events.append({
            "type": "new_risk",
            "emoji": "⚠️",
            "title": "风险变动提醒",
            "message": (
                f"你收藏的 {row['name']} 最近收到{rng.randint(3, 8)}条新差评，"
                f"风险评分从 {old_score} 升至 {new_score}。建议谨慎选择。"
            ),
            "priority": "high",
        })

    # 3. 施工预警
    mock_routes = [
        ("解放大路", "2026-06-15"),
        ("人民大街南段", "2026-07-01"),
        ("卫星路", "2026-05-30"),
    ]
    route, end_date = rng.choice(mock_routes)
    events.append({
        "type": "traffic_alert",
        "emoji": "🚧",
        "title": "出行预警",
        "message": f"明天 {route} 路段有施工（预计工期至{end_date}），建议绕行或选择地铁出行。",
        "priority": "medium",
    })

    # 4. 天气提示
    weather_opts = ["中雨", "阵雨", "雷阵雨", "小雨"]
    events.append({
        "type": "weather_tip",
        "emoji": "🌧️",
        "title": "天气出行提示",
        "message": (
            f"明天 {city} 预计有{rng.choice(weather_opts)}，出门记得带伞。"
            "如需打车回家，回复「打车」我帮你叫车。"
        ),
        "priority": "low",
    })

    conn.close()

    # 按优先级排序
    priority_order = {"high": 0, "medium": 1, "low": 2}
    events.sort(key=lambda e: priority_order.get(e.get("priority", "low"), 2))

    return events


def format_push_message(event: dict) -> str:
    """格式化单条推送消息为飞书/IM 可发送的 Markdown。"""
    lines = []
    lines.append(f"{event['emoji']} **{event['title']}**")
    lines.append("")
    lines.append(event["message"])
    lines.append("")
    lines.append("---")
    lines.append("*本消息由小泽管家自动推送 · 全天候为您守护本地生活安全*")
    return "\n".join(lines)


def get_push_summary(events: list) -> str:
    """生成推送摘要（用于每日早安/晚安播报）。"""
    if not events:
        return "今天一切正常，没有特别需要提醒的事项。安心享受生活吧 ☀️"

    lines = []
    lines.append("📋 **小泽管家今日提醒**")
    lines.append("")
    high_count = sum(1 for e in events if e.get("priority") == "high")
    if high_count:
        lines.append(f"🔴 {high_count} 条重要提醒需要关注：")
    for e in events:
        lines.append(f"> {e['emoji']} {e['title']}：{e['message'][:60]}...")
    lines.append("")
    lines.append("回复任意消息即可查看详情，或直接告诉我你需要什么帮助。")
    return "\n".join(lines)


if __name__ == '__main__':
    import sys
    sys.stdout.reconfigure(encoding='utf-8')

    print("=== 生成今日主动推送事件 ===\n")
    events = generate_daily_events()
    for i, ev in enumerate(events, 1):
        print(f"--- 事件 {i} ({ev['priority']}优先级) ---")
        print(format_push_message(ev))
        print()

    print("=== 推送摘要 ===")
    print(get_push_summary(events))
