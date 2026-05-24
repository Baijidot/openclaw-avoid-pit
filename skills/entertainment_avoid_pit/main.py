#!/usr/bin/env python3
"""
娱乐避坑反向推荐助手 - 核心实现
==================================
本模块实现娱乐Skill的核心Tool函数。
支持从OpenClaw Memory读取用户历史踩坑黑名单，实现跨会话个性化避坑。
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


def query_entertainment_db(
    location: str = None,
    max_price: int = None,
    entertainment_type: str = None,
    user_blacklist: list = None,
    database_path: str = None
) -> list:
    """
    查询符合条件的娱乐场所

    参数：
        location: 位置关键词
        max_price: 人均价格上限
        entertainment_type: 娱乐类型，如"剧本杀"、"密室"、"KTV"
        user_blacklist: 用户历史黑名单（门店名列表），这些门店将被排除
        database_path: 数据库路径

    返回：
        符合条件的娱乐商户列表
    """
    if database_path is None:
        database_path = _DEFAULT_DB
    conn = sqlite3.connect(database_path)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    sql = "SELECT * FROM merchants WHERE scene = '娱乐'"
    params = []

    if location:
        sql += " AND address LIKE ?"
        params.append(f"%{location}%")

    if max_price is not None:
        sql += " AND avg_price <= ?"
        params.append(max_price)

    if entertainment_type:
        sql += " AND (name LIKE ? OR platform_name LIKE ? OR pit_labels LIKE ?)"
        params.append(f"%{entertainment_type}%")
        params.append(f"%{entertainment_type}%")
        params.append(f"%{entertainment_type}%")

    cursor.execute(sql, params)
    rows = cursor.fetchall()
    result = [dict(row) for row in rows]

    if user_blacklist:
        blacklist_set = set(user_blacklist)
        result = [m for m in result if m['name'] not in blacklist_set]

    conn.close()
    return result


def batch_calculate_entertainment_risks(
    merchants: list,
    user_sensitivity: float = 1.0,
    user_avoid_tags: list = None,
    database_path: str = None
) -> list:
    if database_path is None:
        database_path = _DEFAULT_DB
    results = []
    for m in merchants:
        risk = calculate_risk_score(
            m['id'],
            database_path=database_path,
            user_sensitivity=user_sensitivity,
            user_avoid_tags=user_avoid_tags
        )
        rated = dict(m)
        rated.update({
            'risk_score': risk['risk_score'],
            'risk_level': risk['risk_level'],
            'risk_level_emoji': risk['risk_level_emoji'],
            'exclude_reasons': risk['exclude_reasons'],
            'risk_warnings': risk['risk_warnings'],
            'breakdown': risk['breakdown'],
        })
        results.append(rated)
    results.sort(key=lambda x: x['risk_score'])
    return results


def format_entertainment_output(merchants_with_risks: list) -> str:
    if not merchants_with_risks:
        return "未找到符合条件的娱乐场所。"

    excluded = [m for m in merchants_with_risks if m.get('risk_score', 0) >= 0.6]
    warning = [m for m in merchants_with_risks if 0.3 <= m.get('risk_score', 0) < 0.6]
    safe = [m for m in merchants_with_risks if m.get('risk_score', 0) < 0.3]

    safe.sort(key=lambda x: x.get('risk_score', 0))
    warning.sort(key=lambda x: x.get('risk_score', 0))

    lines = []
    if excluded:
        lines.append(f"❌ 已排除 {len(excluded)} 家高风险场所：")
        lines.append("| 门店 | 排除原因 | 风险分 |")
        lines.append("| :--- | :--- | :--- |")
        for m in excluded:
            name = m['name']
            reasons = []
            if m.get('has_punishment'):
                reasons.append(f"{m.get('punishment_type', '')}违规")
                if not m.get('rectified', 1):
                    reasons.append("未整改")
            if m.get('bad_review_rate', 0) >= 15:
                reasons.append(f"差评率{m['bad_review_rate']}%")
            lines.append(f"| {name} | {' + '.join(reasons)} | {m.get('risk_score', 0):.2f} |")
        lines.append("")

    if warning:
        lines.append(f"⚠️ **需注意的娱乐场所（{len(warning)}家）：**")
        lines.append("")
        lines.append("| 门店 | 类型 | 人均 | 注意事项 | 风险等级 |")
        lines.append("| :--- | :--- | :--- | :--- | :--- |")
        for m in warning:
            name = m['name']
            etype = _extract_type(m)
            price = f"{m['avg_price']}元"
            cautions = []
            if m.get('has_punishment'):
                cautions.append(f"{m.get('punishment_type', '')}违规")
            if m.get('bad_review_rate', 0) >= 10:
                cautions.append(f"差评率{m['bad_review_rate']}%")
            level = f"{m.get('risk_level_emoji', '🟡')} {m.get('risk_level', '中风险')}"
            lines.append(f"| {name} | {etype} | {price} | {'; '.join(cautions) if cautions else '需关注'} | {level} |")
        lines.append("")

    if safe:
        lines.append("✅ **安全娱乐场所（可放心选择）：**")
        lines.append("")
        lines.append("| 门店 | 类型 | 人均 | 核心优势 | 已避开的坑 | 美团洞察 | 风险等级 |")
        lines.append("| :--- | :--- | :--- | :--- | :--- | :--- | :--- |")

        for m in safe:
            name = m['name']
            etype = _extract_type(m)
            price = f"{m['avg_price']}元"
            advantage = _build_advantage(m)
            avoided = _build_avoided(m)
            meituan = _build_meituan_insight(m)
            level = f"{m.get('risk_level_emoji', '🟢')} {m.get('risk_level', '低风险')}"
            link = m.get('official_link', '')
            name_display = f"[{name}]({link})" if link else name
            lines.append(f"| {name_display} | {etype} | {price} | {advantage} | {avoided} | {meituan} | {level} |")

    lines.append("")
    lines.append("---")
    lines.append("💬 *踩坑了？回复「踩坑了 + 店名」，下次自动帮你避开。*")

    return "\n".join(lines)


def _extract_type(merchant: dict) -> str:
    name = merchant.get('name', '')
    if '剧本杀' in name or '剧本' in name:
        return '剧本杀'
    elif '密室' in name:
        return '密室逃脱'
    elif 'KTV' in name:
        return 'KTV'
    return '娱乐'


def _build_advantage(merchant: dict) -> str:
    score = merchant.get('score', 0)
    parts = [f"{score}分"]
    if merchant.get('rectified') == 1:
        parts.append('已完成整改')
    if merchant.get('has_punishment') == 0:
        parts.append('无处罚记录')
    return '，'.join(parts)


def _build_avoided(merchant: dict) -> str:
    parts = []
    if merchant.get('has_punishment') == 0:
        parts.append('无违规记录')
    else:
        ptype = merchant.get('punishment_type', '')
        if ptype:
            if merchant.get('rectified') == 1:
                parts.append(f'历史{ptype}违规已完成整改')
            else:
                parts.append(f'存在{ptype}违规未整改')
    if merchant.get('rectified') == 1 and merchant.get('has_punishment') == 0:
        parts.append('已完成合规认证')
    pit = merchant.get('pit_labels', '')
    if pit:
        parts.append(f'注意：{pit}')
    if not parts:
        parts.append('无明显坑点')
    return '，'.join(parts)


def _build_meituan_insight(merchant: dict) -> str:
    parts = []
    if merchant.get('has_group_deal') and merchant.get('group_deal_discount'):
        parts.append(f"团购{merchant['group_deal_discount']:.0%}")
    if merchant.get('fake_review_risk', 0) > 0:
        parts.append(f"刷单嫌疑{merchant['fake_review_risk']:.0%}")
    if merchant.get('meituan_pit_type'):
        parts.append(f"标记:{merchant['meituan_pit_type']}")
    return '；'.join(parts) if parts else '—'


if __name__ == '__main__':
    import sys
    sys.stdout.reconfigure(encoding='utf-8')

    db_path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
        'data', 'local_life.db'
    )

    print("=== 测试 query_entertainment_db ===")
    venues = query_entertainment_db(
        location="桂林路",
        max_price=150,
        database_path=db_path
    )
    print(f"查询到 {len(venues)} 家娱乐场所")
    for v in venues:
        print(f"  {v['name']} | 人均{v['avg_price']}元 | 评分{v['score']}")

    print("\n=== 测试黑名单过滤 ===")
    venues_filtered = query_entertainment_db(
        location="桂林路",
        max_price=150,
        user_blacklist=["剧本人生（桂林路店）"],
        database_path=db_path
    )
    print(f"黑名单过滤后: {len(venues_filtered)} 家")
    for v in venues_filtered:
        print(f"  {v['name']}")

    print("\n=== 测试格式化输出 ===")
    from risk_calculator import calculate_risk_score
    rated = []
    for v in venues_filtered:
        risk = calculate_risk_score(v['id'], database_path=db_path)
        m = dict(v)
        m.update({
            'risk_score': risk['risk_score'],
            'risk_level': risk['risk_level'],
            'risk_level_emoji': risk['risk_level_emoji'],
        })
        rated.append(m)
    output = format_entertainment_output(rated)
    print(output)
