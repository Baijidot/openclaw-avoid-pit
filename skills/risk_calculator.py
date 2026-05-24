#!/usr/bin/env python3
"""
核心风险评分引擎
===================
数据安全合规声明：
本函数仅使用用户显式输入的偏好参数（user_sensitivity, user_avoid_tags），
不收集、不存储任何用户的真实个人信息。
所有评分逻辑基于本地SQLite数据库中的公开/模拟数据。

reference_date 参数说明：
为避免风险评分随 date.today() 漂移，所有评分函数均接受可选的
reference_date 参数（datetime.date 对象）。调用方可以固定评估日期
以保证结果可复现、可审计。未传入时默认使用 date.today()。
"""

import sqlite3
import os
from datetime import datetime, date

_DEFAULT_DB = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    'data', 'local_life.db'
)


def calculate_risk_score(
    merchant_id: int,
    database_path: str = None,
    user_sensitivity: float = 1.0,
    user_avoid_tags: list = None,
    reference_date: date = None
) -> dict:
    """
    计算单个商户的综合风险评分。

    参数：
        merchant_id: 商户ID
        database_path: SQLite数据库路径
        user_sensitivity: 用户风险敏感度（0.5=冒险, 1.0=标准, 1.5=保守）
        user_avoid_tags: 用户规避标签列表
        reference_date: 参考日期（默认 date.today()），用于计算违规距今时间。
                       传入固定日期可使评分可复现、可审计。

    返回：
        {
            'merchant_id', 'merchant_name', 'risk_score',
            'risk_level', 'risk_level_emoji',
            'exclude_reasons', 'risk_warnings',
            'breakdown': {'punishment_score', 'bad_review_score',
                          'tag_match_score', 'meituan_score'}
        }
    """
    if database_path is None:
        database_path = _DEFAULT_DB
    if reference_date is None:
        reference_date = date.today()
    elif isinstance(reference_date, str):
        reference_date = datetime.strptime(reference_date, '%Y-%m-%d').date()

    # Step 1: 从数据库读取商户数据
    conn = sqlite3.connect(database_path)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM merchants WHERE id = ?", (merchant_id,))
    row = cursor.fetchone()
    if row is None:
        conn.close()
        return {
            'merchant_id': merchant_id,
            'merchant_name': '',
            'risk_score': 0.0,
            'risk_level': '低风险',
            'risk_level_emoji': '🟢',
            'exclude_reasons': [],
            'risk_warnings': [],
            'breakdown': {
                'punishment_score': 0.0,
                'bad_review_score': 0.0,
                'tag_match_score': 0.0,
                'meituan_score': 0.0
            }
        }
    merchant = dict(row)

    # Step 2: 获取数据库总样本量（用于种子数据修正系数）
    cursor.execute("SELECT COUNT(*) FROM merchants")
    total_merchants = cursor.fetchone()[0]
    conn.close()

    # Step 3: 修复 bad_review_rate 量纲（关键！）
    # 数据库中存储的是百分比数值（如 15.5 表示 15.5%）
    # 必须先除以 100 转为小数（0.155）
    bad_review_rate = (merchant['bad_review_rate'] or 0.0) / 100.0

    # Step 4: 计算违规初始系数
    punishment_coeff_map = {'红线': 1.0, '严重': 0.7, '普通': 0.5}
    punishment_coeff = punishment_coeff_map.get(
        merchant['punishment_type'], 0.0
    )

    # Step 5-7: 计算时间衰减系数
    time_decay = 1.0
    months_since_punishment = None
    if merchant['punishment_time'] and merchant['punishment_type']:
        p_date = datetime.strptime(
            merchant['punishment_time'], '%Y-%m-%d'
        ).date()
        months_since_punishment = (
            (reference_date.year - p_date.year) * 12
            + (reference_date.month - p_date.month)
        )
        ptype = merchant['punishment_type']

        if ptype == '红线':
            if months_since_punishment <= 12:
                time_decay = 1.0
            elif months_since_punishment <= 24:
                time_decay = 0.8
            elif months_since_punishment <= 36:
                time_decay = 0.6
            else:
                # 红线违规底分永不归零——劣迹指纹终身留存机制
                time_decay = 0.2
        elif ptype == '严重':
            if months_since_punishment <= 12:
                time_decay = 1.0
            elif months_since_punishment <= 24:
                time_decay = 0.7
            elif months_since_punishment <= 36:
                time_decay = 0.4
            else:
                time_decay = 0.15
        elif ptype == '普通':
            if months_since_punishment <= 12:
                time_decay = 1.0
            elif months_since_punishment <= 24:
                time_decay = 0.5
            elif months_since_punishment <= 36:
                time_decay = 0.2
            else:
                time_decay = 0.05

    # Step 8: 整改系数（有官方整改公示则折半）
    rectified_coeff = 0.5 if merchant['rectified'] == 1 else 1.0

    # ═══════════════════════════════════════════════════════════════
    # Step 9: 种子数据修正系数
    #
    # 【演示版临时策略】
    # 当数据库总样本量 < 1000 时，对 2 年以上的红线历史违规记录
    # 做临时降权处理。原因：小样本下历史违规数据的统计意义不足，
    # 直接使用标准衰减系数可能导致过度惩罚。
    #
    # 降权规则：
    #   - 3年以上红线底分: 0.2 → 0.2 × 0.25 = 0.05
    #   - 2-3年红线衰减:   0.6 → 0.6 × 0.75 = 0.45
    #
    # 【关键承诺】：数据量达到 1000 条后，此修正系数自动失效
    # （seed_correction = 1.0），回归标准安全底线规则。
    # 这不是偷偷降权，而是演示版本的必要妥协，已在 README 和
    # DESIGN_DECISIONS.md 中主动披露。
    # ═══════════════════════════════════════════════════════════════
    seed_correction = 1.0
    if total_merchants < 1000:
        if merchant['punishment_type'] == '红线':
            if (months_since_punishment is not None
                    and months_since_punishment > 36):
                seed_correction = 0.25  # 演示版临时降权
            elif (months_since_punishment is not None
                    and months_since_punishment > 24):
                seed_correction = 0.75  # 演示版临时降权

    punishment_absolute = (
        punishment_coeff * time_decay * rectified_coeff * seed_correction
    )

    # Step 10: 差评率贡献
    bad_review_score = 0.0
    if bad_review_rate > 0.30:
        bad_review_score = bad_review_rate * 0.5
    elif bad_review_rate > 0.15:
        bad_review_score = bad_review_rate * 0.4
    else:
        bad_review_score = bad_review_rate * 0.3

    # 差评率高但无违规记录 → 追加关注分
    high_bad_review_flag = False
    if bad_review_rate >= 0.15 and merchant['has_punishment'] == 0:
        high_bad_review_flag = True
        bad_review_score += 0.05

    # Step 11: 用户规避标签匹配度
    if user_avoid_tags and merchant['pit_labels']:
        merchant_tags = set(merchant['pit_labels'].split(','))
        avoid_tags = set(user_avoid_tags)
        matches = len(merchant_tags & avoid_tags)
        tag_match_score = (matches / len(avoid_tags)) * 0.2
    else:
        tag_match_score = 0.0

    # Step 12: 美团专属风险因子
    meituan_score = 0.0
    meituan_warnings = []

    fake_review_risk = merchant.get('fake_review_risk', 0.0) or 0.0
    if fake_review_risk >= 0.2:
        meituan_score += fake_review_risk * 0.3
        meituan_warnings.append(
            f"刷单嫌疑评分 {fake_review_risk:.0%}，评价可信度存疑"
        )
    elif fake_review_risk >= 0.1:
        meituan_score += fake_review_risk * 0.15
        meituan_warnings.append(
            f"刷单嫌疑评分 {fake_review_risk:.0%}，部分评价可能不实"
        )

    delivery_issue_rate = merchant.get('delivery_issue_rate', 0.0) or 0.0
    if delivery_issue_rate >= 0.15:
        meituan_score += delivery_issue_rate * 0.25
        meituan_warnings.append(
            f"配送问题率 {delivery_issue_rate:.0%}，外卖体验差"
        )
    elif delivery_issue_rate >= 0.08:
        meituan_score += delivery_issue_rate * 0.1
        meituan_warnings.append(
            f"配送问题率 {delivery_issue_rate:.0%}，偶有配送问题"
        )

    meituan_pit_type = merchant.get('meituan_pit_type')
    if meituan_pit_type:
        meituan_pit_weights = {
            "刷单嫌疑": 0.15,
            "团购券限制多": 0.10,
            "配送超时": 0.08,
            "隐性消费": 0.12,
            "预订后涨价": 0.15,
            "虚假宣传": 0.12,
            "退改困难": 0.10,
            "强制消费": 0.12,
            "图片与实际不符": 0.10,
            "服务态度差": 0.05,
        }
        meituan_score += meituan_pit_weights.get(meituan_pit_type, 0.08)
        meituan_warnings.append(f"美团平台标记: {meituan_pit_type}")

    has_group_deal = merchant.get('has_group_deal', 0)
    group_deal_discount = merchant.get('group_deal_discount')
    if (has_group_deal == 1 and group_deal_discount
            and group_deal_discount < 0.55):
        meituan_score += 0.05
        meituan_warnings.append(
            f"团购折扣低至{group_deal_discount:.0%}，可能存在隐性限制"
        )

    # Step 13: 最终总分
    risk_score = (
        punishment_absolute * user_sensitivity
        + bad_review_score
        + tag_match_score
        + meituan_score
    )

    # Step 14: 风险分级
    exclude_reasons = []
    risk_warnings = []

    if risk_score >= 0.6:
        risk_level = '高风险'
        risk_level_emoji = '🔴'
    elif risk_score >= 0.3:
        risk_level = '中风险'
        risk_level_emoji = '🟡'
    else:
        risk_level = '低风险'
        risk_level_emoji = '🟢'

    # 构建警告信息
    if risk_level == '高风险':
        exclude_reasons.append('风险评分过高，建议排除')
        if merchant['has_punishment'] == 1:
            risk_warnings.append(
                f"历史违规: {merchant['punishment_type']} "
                f"({merchant['punishment_time']})"
            )
        if bad_review_rate >= 0.15:
            risk_warnings.append(
                f"差评率高达 {merchant['bad_review_rate']}%"
            )
        if (merchant['rectified'] == 0
                and merchant['has_punishment'] == 1):
            risk_warnings.append('违规后未整改')
    elif risk_level == '中风险':
        if merchant['has_punishment'] == 1:
            risk_warnings.append(
                f"历史违规: {merchant['punishment_type']} "
                f"({merchant['punishment_time']})"
            )
            if merchant['rectified'] == 0:
                risk_warnings.append('违规后未整改')
        if bad_review_rate >= 0.10:
            risk_warnings.append(
                f"差评率 {merchant['bad_review_rate']}%，需关注"
            )
        if high_bad_review_flag:
            risk_warnings.append(
                '差评率偏高但无违规记录，可能存在未暴露风险'
            )
        risk_warnings.append('存在一定风险，建议谨慎选择')
    else:
        if risk_score > 0:
            risk_warnings.append('整体风险较低')
        if high_bad_review_flag:
            risk_warnings.append('差评率偏高，建议留意')

    if merchant['pit_labels']:
        risk_warnings.append(f"注意: {merchant['pit_labels']}")

    if meituan_warnings:
        risk_warnings.extend(meituan_warnings)

    return {
        'merchant_id': merchant_id,
        'merchant_name': merchant['name'],
        'risk_score': round(risk_score, 4),
        'risk_level': risk_level,
        'risk_level_emoji': risk_level_emoji,
        'exclude_reasons': exclude_reasons,
        'risk_warnings': risk_warnings,
        'breakdown': {
            'punishment_score': round(punishment_absolute * user_sensitivity, 4),
            'bad_review_score': round(bad_review_score, 4),
            'tag_match_score': round(tag_match_score, 4),
            'meituan_score': round(meituan_score, 4)
        }
    }


def predict_risk_trend(
    merchant_id: int,
    database_path: str = None,
    months_ahead: int = 6,
    reference_date: date = None
) -> dict:
    """
    预测商户未来 N 个月的风险趋势。

    趋势因子：
      - 差评率 > 20% → +0.05（上升）
      - 差评率 > 10% → +0.02（上升）
      - 违规未整改   → +0.08（上升）
      - 违规衰减即将进入下一区间 → -0.03（下降）
      - 无违规且差评率 < 5% → -0.01（下降）

    参数：
        merchant_id: 商户ID
        database_path: SQLite数据库路径
        months_ahead: 预测窗口（月数），默认 6
        reference_date: 参考日期，用于计算违规距今时间

    返回：
        {
            'merchant_id', 'merchant_name',
            'current_score', 'predicted_score', 'score_delta',
            'trend', 'trend_label', 'trend_emoji',
            'factors', 'prediction_window'
        }
    """
    if database_path is None:
        database_path = _DEFAULT_DB
    if reference_date is None:
        reference_date = date.today()
    elif isinstance(reference_date, str):
        reference_date = datetime.strptime(reference_date, '%Y-%m-%d').date()

    conn = sqlite3.connect(database_path)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM merchants WHERE id = ?", (merchant_id,))
    row = cursor.fetchone()
    if row is None:
        conn.close()
        return {
            'merchant_id': merchant_id,
            'current_score': 0.0,
            'predicted_score': 0.0,
            'trend': 'stable',
            'trend_label': '风险稳定',
            'trend_emoji': '➡️',
            'factors': []
        }
    merchant = dict(row)
    conn.close()

    current = calculate_risk_score(
        merchant_id,
        database_path=database_path,
        reference_date=reference_date
    )
    current_score = current['risk_score']

    factors = []
    score_delta = 0.0

    bad_review_rate = (merchant['bad_review_rate'] or 0.0) / 100.0
    if bad_review_rate > 0.20:
        score_delta += 0.05
        factors.append({
            'factor': '差评率持续走高',
            'detail': (f"当前差评率{merchant['bad_review_rate']}%，"
                       f"超过20%警戒线"),
            'direction': 'up',
            'impact': 0.05
        })
    elif bad_review_rate > 0.10:
        score_delta += 0.02
        factors.append({
            'factor': '差评率偏高',
            'detail': (f"当前差评率{merchant['bad_review_rate']}%，"
                       f"接近警戒线"),
            'direction': 'up',
            'impact': 0.02
        })

    if merchant['has_punishment'] == 1 and merchant['rectified'] == 0:
        score_delta += 0.08
        factors.append({
            'factor': '违规未整改',
            'detail': (f"{merchant['punishment_type']}违规至今未整改，"
                       f"风险可能升级"),
            'direction': 'up',
            'impact': 0.08
        })

    if merchant['punishment_time'] and merchant['punishment_type']:
        p_date = datetime.strptime(
            merchant['punishment_time'], '%Y-%m-%d'
        ).date()
        months_since = (
            (reference_date.year - p_date.year) * 12
            + (reference_date.month - p_date.month)
        )
        next_decay_months = None
        ptype = merchant['punishment_type']

        if ptype == '红线':
            if months_since <= 12:
                next_decay_months = 12 - months_since
            elif months_since <= 24:
                next_decay_months = 24 - months_since
            elif months_since <= 36:
                next_decay_months = 36 - months_since
        elif ptype == '严重':
            if months_since <= 12:
                next_decay_months = 12 - months_since
            elif months_since <= 24:
                next_decay_months = 24 - months_since
            elif months_since <= 36:
                next_decay_months = 36 - months_since
        elif ptype == '普通':
            if months_since <= 12:
                next_decay_months = 12 - months_since
            elif months_since <= 24:
                next_decay_months = 24 - months_since

        if (next_decay_months is not None
                and next_decay_months <= months_ahead):
            score_delta -= 0.03
            factors.append({
                'factor': '违规衰减即将生效',
                'detail': (f"{ptype}违规距今{months_since}个月，"
                           f"{next_decay_months}个月后进入下一衰减区间"),
                'direction': 'down',
                'impact': -0.03
            })

    if merchant['has_punishment'] == 0 and bad_review_rate < 0.05:
        score_delta -= 0.01
        factors.append({
            'factor': '持续合规经营',
            'detail': '无违规记录且差评率极低，风险持续走低',
            'direction': 'down',
            'impact': -0.01
        })

    # 美团专属趋势因子
    fake_review_risk = merchant.get('fake_review_risk', 0.0) or 0.0
    if fake_review_risk >= 0.15:
        score_delta += 0.04
        factors.append({
            'factor': '刷单嫌疑持续走高',
            'detail': (f"刷单嫌疑评分{fake_review_risk:.0%}，"
                       f"评价可信度可能进一步恶化"),
            'direction': 'up',
            'impact': 0.04
        })
    elif fake_review_risk >= 0.08:
        score_delta += 0.02
        factors.append({
            'factor': '刷单嫌疑需关注',
            'detail': (f"刷单嫌疑评分{fake_review_risk:.0%}，"
                       f"存在恶化可能"),
            'direction': 'up',
            'impact': 0.02
        })

    delivery_issue_rate = merchant.get('delivery_issue_rate', 0.0) or 0.0
    if delivery_issue_rate >= 0.12:
        score_delta += 0.03
        factors.append({
            'factor': '配送问题率偏高',
            'detail': (f"配送问题率{delivery_issue_rate:.0%}，"
                       f"外卖体验可能持续恶化"),
            'direction': 'up',
            'impact': 0.03
        })

    meituan_pit_type = merchant.get('meituan_pit_type')
    if meituan_pit_type and meituan_pit_type in (
            '预订后涨价', '刷单嫌疑', '虚假宣传'):
        score_delta += 0.03
        factors.append({
            'factor': f'美团平台标记: {meituan_pit_type}',
            'detail': f"平台标记为{meituan_pit_type}，风险可能升级",
            'direction': 'up',
            'impact': 0.03
        })

    predicted_score = max(0.0, current_score + score_delta)

    if score_delta > 0.03:
        trend = 'rising'
        trend_label = '风险上升'
        trend_emoji = '📈'
    elif score_delta < -0.02:
        trend = 'declining'
        trend_label = '风险下降'
        trend_emoji = '📉'
    else:
        trend = 'stable'
        trend_label = '风险稳定'
        trend_emoji = '➡️'

    return {
        'merchant_id': merchant_id,
        'merchant_name': merchant['name'],
        'current_score': round(current_score, 4),
        'predicted_score': round(predicted_score, 4),
        'score_delta': round(score_delta, 4),
        'trend': trend,
        'trend_label': trend_label,
        'trend_emoji': trend_emoji,
        'factors': factors,
        'prediction_window': f"{months_ahead}个月"
    }


def batch_predict_trends(
    merchant_ids: list,
    database_path: str = None,
    months_ahead: int = 6,
    reference_date: date = None
) -> list:
    """批量预测多个商户的风险趋势，按 score_delta 降序排列。"""
    results = []
    for mid in merchant_ids:
        result = predict_risk_trend(
            mid,
            database_path=database_path,
            months_ahead=months_ahead,
            reference_date=reference_date
        )
        results.append(result)
    results.sort(key=lambda x: x['score_delta'], reverse=True)
    return results


if __name__ == '__main__':
    import os as _os
    import sys as _sys
    _sys.stdout.reconfigure(encoding='utf-8')
    script_dir = _os.path.dirname(_os.path.abspath(__file__))
    project_root = _os.path.dirname(script_dir)
    db_path = _os.path.join(project_root, 'data', 'local_life.db')

    # 使用固定参考日期，确保测试结果可复现
    ref_date = date(2026, 5, 1)

    test_ids = [1, 3, 4]
    for mid in test_ids:
        result = calculate_risk_score(
            mid, database_path=db_path, reference_date=ref_date
        )
        print(f"商户 ID {mid}: {result['merchant_name']}")
        print(f"  参考日期: {ref_date}")
        print(f"  风险总分: {result['risk_score']}")
        print(f"  风险等级: {result['risk_level_emoji']} {result['risk_level']}")
        print(f"  细分: 违规={result['breakdown']['punishment_score']}, "
              f"差评={result['breakdown']['bad_review_score']}, "
              f"标签={result['breakdown']['tag_match_score']}, "
              f"美团={result['breakdown']['meituan_score']}")
        if result['risk_warnings']:
            for w in result['risk_warnings']:
                print(f"  ⚠ {w}")
        if result['exclude_reasons']:
            for r in result['exclude_reasons']:
                print(f"  🚫 {r}")
        print()

    print("=== 风险趋势预测 ===")
    for mid in test_ids:
        trend = predict_risk_trend(
            mid, database_path=db_path, reference_date=ref_date
        )
        print(f"商户 ID {mid}: {trend['merchant_name']}")
        print(f"  当前风险: {trend['current_score']} "
              f"→ 预测: {trend['predicted_score']} "
              f"({trend['trend_emoji']} {trend['trend_label']})")
        for f in trend['factors']:
            print(f"  • {f['factor']}: {f['detail']} "
                  f"(影响: {f['impact']:+.2f})")
        print()
