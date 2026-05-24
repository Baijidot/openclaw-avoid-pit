#!/usr/bin/env python3
"""
餐饮避坑反向筛选助手 - 核心实现
==================================
本模块提供餐饮Skill的两个核心Tool函数，供OpenClaw Skill框架调用。
所有数据处理在本地完成，不涉及任何用户隐私数据的收集或上传。
"""
import sqlite3
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from risk_calculator import calculate_risk_score

_DEFAULT_DB = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    'data', 'local_life.db'
)


def query_merchants_db(
    location: str = None,
    max_price: int = None,
    category: str = None,
    database_path: str = None
) -> list:
    """
    查询符合条件的餐饮商户

    参数：
        location: 用户指定的位置关键词，如"桂林路"
        max_price: 人均价格上限
        category: 餐饮品类关键词，如"火锅"、"川菜"
        database_path: 数据库路径

    返回：
        符合条件的商户列表，每个商户为dict格式
    """
    if database_path is None:
        database_path = _DEFAULT_DB
    conn = sqlite3.connect(database_path)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    sql = "SELECT * FROM merchants WHERE scene IN ('餐饮', '外卖')"
    params = []

    if location:
        sql += " AND address LIKE ?"
        params.append(f"%{location}%")

    if max_price is not None:
        sql += " AND avg_price <= ?"
        params.append(max_price)

    if category:
        sql += " AND (name LIKE ? OR platform_name LIKE ? OR pit_labels LIKE ?)"
        params.append(f"%{category}%")
        params.append(f"%{category}%")
        params.append(f"%{category}%")

    cursor.execute(sql, params)
    rows = cursor.fetchall()
    result = [dict(row) for row in rows]
    conn.close()
    return result


def batch_calculate_risks(
    merchants: list,
    user_sensitivity: float = 1.0,
    user_avoid_tags: list = None,
    database_path: str = None
) -> list:
    if database_path is None:
        database_path = _DEFAULT_DB
    results = []
    for merchant in merchants:
        risk_result = calculate_risk_score(
            merchant_id=merchant['id'],
            database_path=database_path,
            user_sensitivity=user_sensitivity,
            user_avoid_tags=user_avoid_tags
        )
        merchant_with_risk = dict(merchant)
        merchant_with_risk.update({
            'risk_score': risk_result['risk_score'],
            'risk_level': risk_result['risk_level'],
            'risk_level_emoji': risk_result['risk_level_emoji'],
            'exclude_reasons': risk_result['exclude_reasons'],
            'risk_warnings': risk_result['risk_warnings'],
            'breakdown': risk_result['breakdown'],
        })
        results.append(merchant_with_risk)

    results.sort(key=lambda x: x['risk_score'])
    return results


if __name__ == '__main__':
    import sys
    sys.stdout.reconfigure(encoding='utf-8')

    print("=== 测试 query_merchants_db ===")
    merchants = query_merchants_db(location="桂林路", max_price=100)
    print(f"查询到 {len(merchants)} 家符合条件的餐饮门店")
    for m in merchants:
        print(f"  {m['name']} | 人均{m['avg_price']}元 | 评分{m['score']}")

    print("\n=== 测试 batch_calculate_risks ===")
    results = batch_calculate_risks(merchants)
    for r in results:
        print(f"  {r['name']} | 风险分={r['risk_score']} | {r['risk_level_emoji']} {r['risk_level']}")
