#!/usr/bin/env python3
"""
酒店住宿避坑反向筛选助手 - 核心实现
=====================================
本模块实现酒店Skill的核心Tool函数。
所有数据处理在本地完成，不涉及任何用户隐私数据的收集或上传。
商家数据来自公开渠道（市场监督管理局公示、大众点评公开页面）及模拟数据。

数据安全合规声明：
本模块仅使用用户显式输入的筛选条件（位置、价格、酒店类型），
不收集、不存储任何用户的真实个人信息、历史入住记录、位置轨迹。
"""

import sqlite3
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from risk_calculator import calculate_risk_score

_DEFAULT_DB = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    'data', 'local_life.db'
)


def query_hotels_db(
    location: str = None,
    max_price: int = None,
    hotel_type: str = None,
    database_path: str = None
) -> list:
    if database_path is None:
        database_path = _DEFAULT_DB
    conn = sqlite3.connect(database_path)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    conditions = ["scene = '酒店'"]
    params = []

    if location:
        conditions.append("address LIKE ?")
        params.append(f"%{location}%")
    if max_price:
        conditions.append("avg_price <= ?")
        params.append(max_price)
    if hotel_type:
        conditions.append("(name LIKE ? OR platform_name LIKE ?)")
        params.append(f"%{hotel_type}%")
        params.append(f"%{hotel_type}%")

    where_clause = " AND ".join(conditions)
    sql = f"SELECT * FROM merchants WHERE {where_clause} ORDER BY score DESC"
    cursor.execute(sql, params)
    rows = cursor.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def batch_calculate_hotel_risks(merchants: list, database_path: str = None) -> list:
    if database_path is None:
        database_path = _DEFAULT_DB
    results = []
    for m in merchants:
        result = calculate_risk_score(m['id'], database_path=database_path)
        result['avg_price'] = m['avg_price']
        result['score'] = m['score']
        result['address'] = m['address']
        result['business_hours'] = m.get('business_hours', '')
        result['official_link'] = m.get('official_link', '')
        result['meituan_pit_type'] = m.get('meituan_pit_type')
        result['has_group_deal'] = m.get('has_group_deal', 0)
        result['group_deal_discount'] = m.get('group_deal_discount')
        result['fake_review_risk'] = m.get('fake_review_risk', 0.0)
        results.append(result)
    return results


def query_hotel_avoid_pit(
    location: str = None,
    max_price: int = None,
    hotel_type: str = None,
    database_path: str = None
) -> dict:
    if database_path is None:
        database_path = _DEFAULT_DB
    merchants = query_hotels_db(location, max_price, hotel_type, database_path)
    if not merchants:
        return {
            'safe_hotels': [],
            'excluded_hotels': [],
            'warning_hotels': [],
            'total': 0,
            'excluded_count': 0,
        }

    results = batch_calculate_hotel_risks(merchants, database_path)

    safe_hotels = [r for r in results if r['risk_score'] < 0.3]
    warning_hotels = [r for r in results if 0.3 <= r['risk_score'] < 0.6]
    excluded_hotels = [r for r in results if r['risk_score'] >= 0.6]

    safe_hotels.sort(key=lambda x: x['risk_score'])
    warning_hotels.sort(key=lambda x: x['risk_score'])

    return {
        'safe_hotels': safe_hotels,
        'excluded_hotels': excluded_hotels,
        'warning_hotels': warning_hotels,
        'total': len(results),
        'excluded_count': len(excluded_hotels),
    }


def format_hotel_output(result: dict) -> str:
    safe = result.get('safe_hotels', [])
    excluded = result.get('excluded_hotels', [])
    warning = result.get('warning_hotels', [])
    total = result.get('total', 0)
    excluded_count = result.get('excluded_count', 0)

    if total == 0:
        return "未找到符合条件的酒店。"

    lines = []
    lines.append(f"🏨 已为您排除{excluded_count}家高风险酒店，找到{len(safe)}家绿色安全酒店：")
    lines.append("")

    if excluded:
        lines.append(f"❌ 已排除的高风险酒店：")
        lines.append("| 酒店名 | 人均 | 排除原因 | 风险分 |")
        lines.append("| :--- | :--- | :--- | :--- |")
        for h in excluded[:5]:
            reasons = "；".join(h.get('risk_warnings', [])[:2])
            lines.append(f"| {h['merchant_name']} | {h.get('avg_price', '?')}元 | {reasons} | {h['risk_score']:.2f} |")
        lines.append("")

    if warning:
        lines.append(f"⚠️ 需关注的酒店（{len(warning)}家）：")
        for h in warning[:3]:
            warnings_str = "；".join(h.get('risk_warnings', [])[:2])
            lines.append(f"- {h['merchant_name']}（{h.get('avg_price', '?')}元）— {warnings_str}")
        lines.append("")

    if safe:
        lines.append(f"✅ 绿色安全酒店（可放心选择）：")
        lines.append("| 酒店名 | 评分 | 人均 | 安全原因 | 风险分 | 直达 |")
        lines.append("| :--- | :--- | :--- | :--- | :--- | :--- |")
        for h in safe[:8]:
            safety = "无任何违规记录" if h.get('breakdown', {}).get('punishment_score', 0) < 0.001 else "历史违规已完成整改"
            meituan_info = ""
            if h.get('has_group_deal') and h.get('group_deal_discount'):
                meituan_info = f" 美团团购{h['group_deal_discount']:.0%}"
            link = h.get('official_link', '')
            link_md = f"[美团]({link})" if link else "—"
            lines.append(f"| {h['merchant_name']} | {h.get('score', '?')} | {h.get('avg_price', '?')}元 | {safety}{meituan_info} | {h['risk_score']:.4f} | {link_md} |")
        lines.append("")

    lines.append("---")
    lines.append("💬 *想调整条件？回复「桂林路附近」「预算300以内」「商务酒店」即可重新筛选。*")

    return "\n".join(lines)
