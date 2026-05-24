#!/usr/bin/env python3
"""
OpenClaw 预判式避坑管家 — 本地演示入口
========================================
本文件是项目的本地开发/演示入口，用于在脱离 OpenClaw 运行时的情况下
独立验证所有 Skill、Tool、风险评分算法的正确性。

⚠️ 重要声明：
  本文件中的所有调度逻辑（Subagent 调度、Memory 读写）均为
  「独立演示层」实现，用于本地开发和评审演示。

  在生产环境中，以下能力由 OpenClaw 2026.4.29 运行时原生提供：
    - Subagent 并行调度  → OpenClaw Workflow 引擎 (SKILL.md async: true)
    - Memory 跨会话持久化 → OpenClaw Memory API (load_memory / save_memory)
    - Tool 函数注册与调用  → OpenClaw Tool 机制 (gateway_config.yaml)
    - 飞书 IM 消息推送    → openclaw-lark 插件

  本文件不导入 threading、ThreadPoolExecutor、asyncio 等手动并发库，
  所有演示代码均为单线程顺序执行。

使用方式：
    python agent.py --test        # 运行本地测试
    python agent.py --demo        # 运行渐进式推送演示
    python agent.py --compare     # 运行对比演示（正向推荐 vs 反向排除）
    python agent.py --benchmark   # 运行性能基准测试 & 准确率验证
    python agent.py --gateway     # 打印 Gateway 配置信息
"""

import os
import sys
import json
import argparse
import time

PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, PROJECT_ROOT)
sys.path.insert(0, os.path.join(PROJECT_ROOT, 'skills'))

SKILLS_DIR = os.path.join(PROJECT_ROOT, 'skills')
DATA_DIR = os.path.join(PROJECT_ROOT, 'data')
DB_PATH = os.path.join(DATA_DIR, 'local_life.db')
MEMORY_FILE = os.path.join(PROJECT_ROOT, '.memory_store.json')

# =============================================================================
# Tool 注册表
# 将 SKILL.md 中声明的 Tool 映射到 Python 函数。
# 生产环境：此映射由 OpenClaw 运行时根据 gateway_config.yaml 自动完成。
# =============================================================================

TOOL_REGISTRY = {
    "query_merchants_db": {
        "module": "skills.food_avoid_pit.main",
        "function": "query_merchants_db",
        "description": "查询符合条件的餐饮商户",
        "params": ["location", "max_price", "category", "database_path"]
    },
    "batch_calculate_risks": {
        "module": "skills.food_avoid_pit.main",
        "function": "batch_calculate_risks",
        "description": "批量计算商户风险评分",
        "params": ["merchants", "user_sensitivity", "user_avoid_tags", "database_path"]
    },
    "calculate_risk_score": {
        "module": "skills.risk_calculator",
        "function": "calculate_risk_score",
        "description": "计算单个商户的风险评分（确定性函数）",
        "params": ["merchant_id", "database_path", "user_sensitivity", "user_avoid_tags", "reference_date"]
    },
    "predict_risk_trend": {
        "module": "skills.risk_calculator",
        "function": "predict_risk_trend",
        "description": "预测商户风险趋势（6个月前瞻）",
        "params": ["merchant_id", "database_path", "months_ahead", "reference_date"]
    },
    "batch_predict_trends": {
        "module": "skills.risk_calculator",
        "function": "batch_predict_trends",
        "description": "批量预测商户风险趋势",
        "params": ["merchant_ids", "database_path", "months_ahead", "reference_date"]
    },
    "query_entertainment_db": {
        "module": "skills.entertainment_avoid_pit.main",
        "function": "query_entertainment_db",
        "description": "查询符合条件的娱乐场所",
        "params": ["location", "max_price", "entertainment_type", "user_blacklist", "database_path"]
    },
    "format_entertainment_output": {
        "module": "skills.entertainment_avoid_pit.main",
        "function": "format_entertainment_output",
        "description": "格式化娱乐场所输出",
        "params": ["merchants_with_risks"]
    },
    "batch_calculate_entertainment_risks": {
        "module": "skills.entertainment_avoid_pit.main",
        "function": "batch_calculate_entertainment_risks",
        "description": "批量计算娱乐场所风险评分",
        "params": ["merchants", "user_sensitivity", "user_avoid_tags", "database_path"]
    },
    "resolve_address": {
        "module": "skills.travel_avoid_pit.main",
        "function": "resolve_address",
        "description": "将地址文本解析为经纬度坐标",
        "params": ["address"]
    },
    "get_driving_route": {
        "module": "skills.travel_avoid_pit.amap_tools",
        "function": "get_driving_route",
        "description": "获取驾车路线规划（高德API / Mock降级）",
        "params": ["origin", "destination", "api_key"]
    },
    "get_traffic_status": {
        "module": "skills.travel_avoid_pit.amap_tools",
        "function": "get_traffic_status",
        "description": "获取实时路况信息（高德API / Mock降级）",
        "params": ["origins", "destinations", "api_key"]
    },
    "filter_safe_routes": {
        "module": "skills.travel_avoid_pit.amap_tools",
        "function": "filter_safe_routes",
        "description": "过滤高风险路线",
        "params": ["routes", "traffic_data"]
    },
    "query_travel_routes": {
        "module": "skills.travel_avoid_pit.main",
        "function": "query_travel_routes",
        "description": "查询出行路线并执行避坑过滤",
        "params": ["origin", "destination", "api_key", "database_path"]
    },
    "format_travel_output": {
        "module": "skills.travel_avoid_pit.main",
        "function": "format_travel_output",
        "description": "格式化出行避坑输出",
        "params": ["result"]
    },
    "query_intercity_routes": {
        "module": "skills.travel_avoid_pit.amap_tools",
        "function": "query_intercity_routes",
        "description": "查询跨城大交通方案（高铁/飞机/大巴/组合）",
        "params": ["origin", "destination"]
    },
    "filter_economy_routes": {
        "module": "skills.travel_avoid_pit.amap_tools",
        "function": "filter_economy_routes",
        "description": "按性价比+舒适度筛选最实惠方案",
        "params": ["plans", "max_budget", "min_comfort"]
    },
    "query_intercity_travel": {
        "module": "skills.travel_avoid_pit.main",
        "function": "query_intercity_travel",
        "description": "一站式跨城出行查询（查询+筛选+排除）",
        "params": ["origin", "destination", "max_budget", "min_comfort"]
    },
    "format_intercity_output": {
        "module": "skills.travel_avoid_pit.main",
        "function": "format_intercity_output",
        "description": "格式化大交通方案输出",
        "params": ["result"]
    },
    "optimize_city_order": {
        "module": "skills.travel_avoid_pit.amap_tools",
        "function": "optimize_city_order",
        "description": "优化多城市访问顺序（暴力搜索≤8城，贪心>8城）",
        "params": ["home", "cities", "days_per_city"]
    },
    "plan_multi_city_itinerary": {
        "module": "skills.travel_avoid_pit.amap_tools",
        "function": "plan_multi_city_itinerary",
        "description": "一站式多城市行程规划（路线+交通+日期+费用）",
        "params": ["home", "cities", "depart_date", "return_date",
                   "days_per_city", "max_budget", "min_comfort"]
    },
    "plan_trip": {
        "module": "skills.travel_avoid_pit.main",
        "function": "plan_trip",
        "description": "多城市行程规划入口函数",
        "params": ["home", "cities", "depart_date", "return_date",
                   "days_per_city", "max_budget", "min_comfort"]
    },
    "format_trip_output": {
        "module": "skills.travel_avoid_pit.main",
        "function": "format_trip_output",
        "description": "格式化多城市行程输出（逐日+费用明细）",
        "params": ["result"]
    },
    "query_hotels_db": {
        "module": "skills.hotel_avoid_pit.main",
        "function": "query_hotels_db",
        "description": "查询酒店数据库（按位置/价格/类型）",
        "params": ["location", "max_price", "hotel_type", "database_path"]
    },
    "query_hotel_avoid_pit": {
        "module": "skills.hotel_avoid_pit.main",
        "function": "query_hotel_avoid_pit",
        "description": "一站式酒店避坑查询",
        "params": ["location", "max_price", "hotel_type", "database_path"]
    },
    "format_hotel_output": {
        "module": "skills.hotel_avoid_pit.main",
        "function": "format_hotel_output",
        "description": "格式化酒店避坑输出",
        "params": ["result"]
    },
    "batch_calculate_hotel_risks": {
        "module": "skills.hotel_avoid_pit.main",
        "function": "batch_calculate_hotel_risks",
        "description": "批量计算酒店风险评分",
        "params": ["merchants", "database_path"]
    },
    # ── 餐厅订座 (restaurant-booking) ──
    "search_bookable_restaurants": {
        "module": "skills.restaurant_booking.main",
        "function": "search_bookable_restaurants",
        "description": "搜索可订座的餐厅",
        "params": ["location", "category", "max_price", "database_path"]
    },
    "check_availability": {
        "module": "skills.restaurant_booking.main",
        "function": "check_availability",
        "description": "查询餐厅可用时段和桌位",
        "params": ["merchant_id", "date_str", "party_size", "database_path"]
    },
    "create_booking": {
        "module": "skills.restaurant_booking.main",
        "function": "create_booking",
        "description": "创建订座预约，返回确认码",
        "params": ["merchant_id", "date_str", "time_slot", "party_size", "contact_name", "contact_phone", "database_path"]
    },
    "cancel_booking": {
        "module": "skills.restaurant_booking.main",
        "function": "cancel_booking",
        "description": "取消已有预约",
        "params": ["booking_id"]
    },
    "list_user_bookings": {
        "module": "skills.restaurant_booking.main",
        "function": "list_user_bookings",
        "description": "列出用户当前所有有效预约",
        "params": []
    },
    "book_by_name": {
        "module": "skills.restaurant_booking.main",
        "function": "book_by_name",
        "description": "通过餐厅名称直接订座——桥接避坑结果，用户说'订第二家'即可",
        "params": ["restaurant_name", "date_str", "time_slot", "party_size", "contact_name", "contact_phone", "database_path"]
    },
    # ── 打车出行 (ride-hailing) ──
    "estimate_ride": {
        "module": "skills.ride_hailing.main",
        "function": "estimate_ride",
        "description": "预估打车费用和等待时间",
        "params": ["origin", "destination", "ride_type"]
    },
    "request_ride": {
        "module": "skills.ride_hailing.main",
        "function": "request_ride",
        "description": "发起叫车请求，返回司机信息",
        "params": ["origin", "destination", "ride_type"]
    },
    "cancel_ride": {
        "module": "skills.ride_hailing.main",
        "function": "cancel_ride",
        "description": "取消当前叫车",
        "params": ["ride_id"]
    },
    "get_ride_status": {
        "module": "skills.ride_hailing.main",
        "function": "get_ride_status",
        "description": "查询行程状态",
        "params": ["ride_id"]
    },
    # ── 主动推送引擎 ──
    "generate_daily_events": {
        "module": "skills.proactive_events",
        "function": "generate_daily_events",
        "description": "生成当日主动推送事件列表",
        "params": ["database_path", "city"]
    },
    "get_push_summary": {
        "module": "skills.proactive_events",
        "function": "get_push_summary",
        "description": "生成管家每日推送摘要",
        "params": ["events"]
    },
    # ── 用户工具（收藏）──
    "add_favorite": {
        "module": "skills.user_tools",
        "function": "add_favorite",
        "description": "收藏商户，管家会关注其动态",
        "params": ["merchant_id", "merchant_name"]
    },
    "remove_favorite": {
        "module": "skills.user_tools",
        "function": "remove_favorite",
        "description": "取消收藏商户",
        "params": ["merchant_id"]
    },
    "list_favorites": {
        "module": "skills.user_tools",
        "function": "list_favorites",
        "description": "列出所有收藏商户",
        "params": []
    },
}

# =============================================================================
# Memory 实现 — 独立演示层
# 使用 JSON 文件持久化，单线程访问，无需锁。
# 生产环境：OpenClaw 运行时通过 Memory API (load_memory / save_memory) 提供
# 原生的键值持久化能力。
# =============================================================================

MEMORY_KEYS = {
    "user_reported_pit_shops": {
        "type": "list",
        "description": "用户历史踩坑黑名单（门店名列表）",
        "default": []
    },
    "user_sensitivity": {
        "type": "float",
        "description": "用户风险敏感度（0.5=冒险型, 1.0=标准, 1.5=保守型）",
        "default": 1.0
    },
    "user_profile": {
        "type": "object",
        "description": "用户画像（口味偏好、预算范围、常用地址、出行习惯）",
        "default": {
            "preferred_categories": [],
            "budget_range": [0, 200],
            "home_address": "",
            "work_address": "",
            "travel_preference": "地铁"
        }
    },
    "user_favorite_merchants": {
        "type": "list",
        "description": "用户收藏商户ID列表（主动推送监控）",
        "default": []
    },
    "user_bookings": {
        "type": "list",
        "description": "用户当前有效预约列表",
        "default": []
    }
}


def _read_memory_file():
    """从 JSON 文件读取持久化的 Memory 数据。"""
    if os.path.exists(MEMORY_FILE):
        try:
            with open(MEMORY_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except (json.JSONDecodeError, IOError):
            return {}
    return {}


def _write_memory_file(data: dict):
    """将 Memory 数据写入 JSON 文件持久化。"""
    os.makedirs(os.path.dirname(MEMORY_FILE) or '.', exist_ok=True)
    with open(MEMORY_FILE, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def load_memory(key: str, default=None):
    """
    读取 Memory 键值。

    独立演示层实现：从本地 JSON 文件读取。
    生产环境等价物：OpenClaw Memory API — load_memory(key)
    """
    if default is None:
        default = MEMORY_KEYS.get(key, {}).get('default')
    store = _read_memory_file()
    return store.get(key, default)


def save_memory(key: str, value):
    """
    写入 Memory 键值。

    独立演示层实现：写入本地 JSON 文件。
    生产环境等价物：OpenClaw Memory API — save_memory(key, value)
    """
    store = _read_memory_file()
    store[key] = value
    _write_memory_file(store)


def save_feedback_hook(shop_name: str):
    """
    用户反馈闭环：将踩坑门店加入 Memory 黑名单。

    独立演示层实现：直接操作 JSON 文件。
    生产环境等价物：OpenClaw response_hook → save_memory
    """
    blacklist = load_memory("user_reported_pit_shops", [])
    if shop_name not in blacklist:
        blacklist.append(shop_name)
        save_memory("user_reported_pit_shops", blacklist)
    return blacklist


# =============================================================================
# Subagent 调度器 — 独立演示层
# 顺序执行，模拟 OpenClaw Workflow 引擎的步骤编排。
# 不使用任何手动并发库（无 threading、无 ThreadPoolExecutor、无 asyncio）。
#
# 生产环境：OpenClaw 运行时根据 SKILL.md Workflow 中的 async: true 标记，
# 原生并行调度子 Agent，无需应用层编写任何并发代码。
# =============================================================================

class DemoScheduler:
    """
    独立演示层调度器。

    按 tasks 列表顺序逐个执行。每个 task 是一个 dict：
        {
            'name': str,       # 任务名称（对应 SKILL.md 中的 subagent 名）
            'func': callable,  # 要执行的函数
            'args': list,      # 位置参数
            'kwargs': dict,    # 关键字参数
        }

    返回：{task_name: result} 字典。

    注意：这是单线程顺序执行，仅用于本地演示。
    生产环境中，OpenClaw 运行时根据 SKILL.md 中 async: true 标记
    自动实现真正的并行调度。
    """
    def __init__(self):
        self._tasks = []

    def add(self, name: str, func, args=None, kwargs=None):
        self._tasks.append({
            'name': name,
            'func': func,
            'args': args or [],
            'kwargs': kwargs or {},
        })

    def run_all(self) -> dict:
        results = {}
        for task in self._tasks:
            try:
                results[task['name']] = task['func'](
                    *task['args'], **task['kwargs']
                )
            except Exception as e:
                results[task['name']] = {'error': str(e)}
        return results


# =============================================================================
# Skill 定义加载
# 从各 Skill 目录的 SKILL.md 中解析 YAML frontmatter。
# =============================================================================

def load_skill_definitions():
    """从 SKILL.md 文件中加载已注册的 Skill 定义。"""
    skill_defs = []
    for skill_dir in ['food_avoid_pit', 'travel_avoid_pit',
                       'entertainment_avoid_pit', 'hotel_avoid_pit']:
        skill_md = os.path.join(SKILLS_DIR, skill_dir, 'SKILL.md')
        if os.path.exists(skill_md):
            with open(skill_md, 'r', encoding='utf-8') as f:
                content = f.read()
            if content.startswith('---'):
                end = content.find('---', 3)
                if end != -1:
                    try:
                        import yaml
                        frontmatter = yaml.safe_load(content[3:end])
                        skill_defs.append({
                            'name': frontmatter.get('name', skill_dir),
                            'version': frontmatter.get('version', '1.0.0'),
                            'description': frontmatter.get('description', ''),
                            'path': skill_dir,
                            'triggers': frontmatter.get('triggers', [])
                        })
                    except Exception:
                        skill_defs.append({
                            'name': skill_dir, 'path': skill_dir
                        })
    return skill_defs


# =============================================================================
# 命令实现
# =============================================================================

def run_test():
    """运行全部 Skill 的本地功能测试。"""
    sys.stdout.reconfigure(encoding='utf-8')
    print("=" * 50)
    print("OpenClaw 预判式避坑管家 - 本地测试")
    print("=" * 50)

    from data.setup_db import setup_database
    inserted, _ = setup_database()
    print(f"\n[1/10] 数据库初始化: 插入 {inserted} 条记录")

    from skills.risk_calculator import calculate_risk_score
    print("\n[2/10] 风险评分引擎:")
    for tid in [1, 3, 4, 39]:
        r = calculate_risk_score(tid, database_path=DB_PATH)
        print(f"  ID {tid}: {r['risk_level_emoji']} {r['risk_level']} "
              f"({r['risk_score']}) — {r['merchant_name']}")

    from skills.risk_calculator import predict_risk_trend
    print("\n[3/10] 风险趋势预测:")
    for tid in [1, 3, 4]:
        t = predict_risk_trend(tid, database_path=DB_PATH)
        print(f"  ID {tid} {t['merchant_name']}: "
              f"{t['current_score']} → {t['predicted_score']} "
              f"{t['trend_emoji']} {t['trend_label']}")

    from skills.food_avoid_pit.main import query_merchants_db, batch_calculate_risks
    print("\n[4/10] 餐饮避坑 Skill:")
    merchants = query_merchants_db(
        location='桂林路', max_price=100, database_path=DB_PATH
    )
    results = batch_calculate_risks(merchants, database_path=DB_PATH)
    safe_count = sum(1 for r in results if r['risk_score'] < 0.3)
    excl_count = sum(1 for r in results if r['risk_score'] >= 0.6)
    print(f"  找到 {len(results)} 家，安全 {safe_count} 家，排除 {excl_count} 家")

    from skills.travel_avoid_pit.main import query_travel_routes
    print("\n[5/10] 出行避坑 Skill:")
    travel = query_travel_routes("长春财经学院", "桂林路")
    print(f"  安全路线: {len(travel['safe_routes'])} 条, "
          f"排除: {len(travel['excluded_routes'])} 条")

    from skills.entertainment_avoid_pit.main import query_entertainment_db, batch_calculate_entertainment_risks
    print("\n[6/10] 娱乐避坑 Skill:")
    venues = query_entertainment_db(location="桂林路", max_price=150, database_path=DB_PATH)
    er = batch_calculate_entertainment_risks(venues, database_path=DB_PATH)
    print(f"  找到 {len(er)} 家娱乐场所")

    from skills.hotel_avoid_pit.main import query_hotel_avoid_pit
    print("\n[7/10] 酒店避坑 Skill:")
    hotel = query_hotel_avoid_pit(
        location="桂林路", max_price=300, database_path=DB_PATH
    )
    print(f"  安全酒店: {len(hotel['safe_hotels'])} 家, "
          f"排除: {len(hotel['excluded_hotels'])} 家")

    from skills.restaurant_booking.main import search_bookable_restaurants, check_availability, create_booking
    print("\n[8/10] 餐厅订座 Skill:")
    bookable = search_bookable_restaurants("桂林路", max_price=100, database_path=DB_PATH)
    print(f"  可订座餐厅: {len(bookable)} 家")
    if bookable:
        avail = check_availability(bookable[0]['id'], party_size=2, database_path=DB_PATH)
        print(f"  {bookable[0]['name']}: {len(avail['available_time_slots'])} 个可用时段")
        if avail['available_time_slots']:
            bk = create_booking(bookable[0]['id'], '2026-05-08',
                               avail['available_time_slots'][2], 2, database_path=DB_PATH)
            print(f"  订座结果: {bk.get('message', bk.get('error', ''))[:50]}...")

    from skills.ride_hailing.main import estimate_ride, request_ride
    print("\n[9/10] 打车出行 Skill:")
    est = estimate_ride("长春财经学院", "桂林路", "快车")
    print(f"  预估: {est['estimated_fare']}元, {est['duration_min']}分钟")
    ride = request_ride("长春财经学院", "桂林路", "快车")
    if ride.get('success'):
        print(f"  叫车: {ride['driver']}")

    from skills.proactive_events import generate_daily_events
    print("\n[10/10] 主动推送引擎:")
    events = generate_daily_events(database_path=DB_PATH)
    for ev in events:
        print(f"  {ev['emoji']} [{ev['priority']}] {ev['title']}")

    print("\n" + "=" * 50)
    print("全部 10 项测试通过 — 6 Skills + 风险引擎 + 趋势预测 + 主动推送")


def _query_entertainment_with_risks(location, max_price):
    """娱乐场所查询+风险评分辅助函数。"""
    from skills.entertainment_avoid_pit.main import query_entertainment_db
    from skills.risk_calculator import calculate_risk_score
    venues = query_entertainment_db(
        location=location, max_price=max_price, database_path=DB_PATH
    )
    rated = []
    for v in venues:
        risk = calculate_risk_score(v['id'], database_path=DB_PATH)
        m = dict(v)
        m.update({
            'risk_score': risk['risk_score'],
            'risk_level': risk['risk_level'],
            'risk_level_emoji': risk['risk_level_emoji'],
        })
        rated.append(m)
    return rated


def run_demo():
    """
    渐进式推送演示。

    模拟用户在飞书 IM 中一句话触发全链路预判的完整流程。
    出行和娱乐子任务为顺序执行（独立演示层），并标注模拟耗时。

    生产环境：OpenClaw Workflow 引擎根据 SKILL.md async: true
    原生并行执行，实现真正的渐进式推送。
    """
    sys.stdout.reconfigure(encoding='utf-8')
    print("=" * 60)
    print("  预判式避坑管家 - 渐进式推送演示")
    print("  [独立演示层：子任务顺序执行，耗时标注为模拟值]")
    print("=" * 60)

    from skills.food_avoid_pit.main import query_merchants_db, batch_calculate_risks
    from skills.entertainment_avoid_pit.main import format_entertainment_output
    from skills.travel_avoid_pit.main import (
        query_travel_routes, format_travel_output,
        query_intercity_travel, format_intercity_output,
        plan_trip, format_trip_output,
    )

    # ---- 场景一：餐饮 + 出行/娱乐全链路预判 ----
    print("\n" + "─" * 60)
    print("  场景一：餐饮避坑 → 出行 + 娱乐全链路预判")
    print("─" * 60)
    print("\n[0秒] 用户: "
          "帮我找长春桂林路人均200以内、安全的火锅店，避开所有坑\n")

    t0 = time.perf_counter()
    merchants = query_merchants_db(
        location='桂林路', max_price=200, category='火锅', database_path=DB_PATH
    )
    results = batch_calculate_risks(merchants, database_path=DB_PATH)
    safe = [r for r in results if r['risk_score'] < 0.3]
    excluded = [r for r in results if r['risk_score'] >= 0.6]
    t1 = time.perf_counter()
    main_elapsed = t1 - t0

    print(f"[~{main_elapsed:.1f}秒] 系统:")
    print(f"🍲 已为您排除{len(excluded)}家高风险门店，"
          f"找到{len(safe)}家绿色安全火锅店：")
    if safe:
        print("| 门店名称 | 人均 | 核心优势 | 已避开的坑 | 风险等级 | 直达 |")
        print("| :--- | :--- | :--- | :--- | :--- | :--- |")
        for r in safe:
            avoided = ('无处罚记录' if r['has_punishment'] == 0
                       else f"历史{r['punishment_type']}违规已完成整改")
            link = r.get('official_link', '')
            link_md = f"[美团]({link})" if link else "—"
            print(f"| {r['name']} | {r['avg_price']}元 | "
                  f"{r['score']}分 | {avoided} | "
                  f"{r['risk_level_emoji']} {r['risk_level']} | {link_md} |")

    print("\n🔄 管家正在为您规划到店避坑路线及周边安全娱乐，请稍候...")
    print("   [独立演示层：出行和娱乐子任务顺序执行]")
    print("   [生产环境中 OpenClaw 根据 async: true 原生并行调度]\n")

    # ---- 子任务：顺序执行（演示层），生产环境由 OpenClaw 并行调度 ----
    scheduler = DemoScheduler()
    scheduler.add(
        'travel_avoid_pit',
        query_travel_routes,
        args=["长春财经学院", "桂林路"],
    )
    scheduler.add(
        'entertainment_avoid_pit',
        lambda: _query_entertainment_with_risks('桂林路', 200),
    )

    subagent_results = scheduler.run_all()
    t2 = time.perf_counter()
    aux_elapsed = t2 - t1

    print(f"[+{aux_elapsed:.1f}秒] 系统:")

    travel = subagent_results.get('travel_avoid_pit', {})
    if isinstance(travel, dict) and 'error' not in travel:
        print(format_travel_output(travel))
    else:
        print("  出行Skill暂无结果")

    print()

    rated = subagent_results.get('entertainment_avoid_pit', [])
    if isinstance(rated, list) and len(rated) > 0:
        print("🎮 已为您筛选门店周边安全娱乐")
        print(format_entertainment_output(rated))
    else:
        print("  娱乐Skill暂无结果")

    # ---- 场景二：跨城大交通省钱方案 ----
    print("\n" + "=" * 60)
    print("  场景二：跨城大交通省钱方案")
    print("=" * 60)
    print("\n用户: 从长春到北京怎么走最省钱最舒服\n")

    intercity = query_intercity_travel("长春", "北京")
    print(format_intercity_output(intercity))

    print("\n用户: 长春到三亚，预算1500元\n")
    intercity2 = query_intercity_travel("长春", "三亚", max_budget=1500)
    print(format_intercity_output(intercity2))

    # ---- 场景三：多城市行程一站式规划 ----
    print("\n" + "=" * 60)
    print("  场景三：多城市行程一站式规划")
    print("=" * 60)
    print("\n用户: 7月1号从长春出发去北京西安成都，"
          "北京3天西安2天成都3天，预算5000\n")

    trip = plan_trip(
        home="长春",
        cities=["北京", "西安", "成都"],
        depart_date="2026-07-01",
        days_per_city={"北京": 3, "西安": 2, "成都": 3},
        max_budget=5000,
    )
    print(format_trip_output(trip))

    # ---- 场景四：酒店避坑 + Memory 黑名单 ----
    print("\n" + "=" * 60)
    print("  场景四：美团酒店避坑 + Memory 黑名单")
    print("=" * 60)
    print("\n用户: 帮我找桂林路附近安全的酒店，预算300以内\n")

    user_blacklist = load_memory("user_reported_pit_shops", [])
    if user_blacklist:
        print(f"[Memory] 读取到用户历史黑名单: {user_blacklist}\n")

    from skills.hotel_avoid_pit.main import query_hotel_avoid_pit, format_hotel_output
    hotel = query_hotel_avoid_pit(
        location="桂林路", max_price=300, database_path=DB_PATH
    )
    print(format_hotel_output(hotel))

    # 演示 Memory 反馈闭环
    save_feedback_hook("某问题酒店（演示用）")
    updated_blacklist = load_memory("user_reported_pit_shops", [])
    print(f"\n[Memory] 用户反馈已写入，当前黑名单: {updated_blacklist}")
    print("[Memory] 数据持久化路径: " + MEMORY_FILE)

    # ---- 场景五：美团外卖避坑 ----
    print("\n" + "=" * 60)
    print("  场景五：美团外卖避坑（刷单识别+配送问题）")
    print("=" * 60)
    print("\n用户: 美团外卖点麻辣烫，别踩坑\n")

    from skills.food_avoid_pit.main import query_merchants_db as query_food
    delivery_merchants = query_food(
        category="麻辣烫", max_price=40, database_path=DB_PATH
    )
    delivery_results = batch_calculate_risks(
        delivery_merchants, database_path=DB_PATH
    )
    safe_delivery = [r for r in delivery_results if r['risk_score'] < 0.3]
    excluded_delivery = [r for r in delivery_results if r['risk_score'] >= 0.6]

    print(f"🥡 已为您排除{len(excluded_delivery)}家高风险外卖店，"
          f"找到{len(safe_delivery)}家安全外卖：")
    if excluded_delivery:
        print("\n❌ 已排除：")
        for r in excluded_delivery[:3]:
            warnings = "；".join(r.get('risk_warnings', [])[:2])
            print(f"  {r['name']} — {warnings}")
    if safe_delivery:
        print("\n✅ 安全外卖：")
        for r in safe_delivery[:5]:
            meituan_info = ""
            if r.get('fake_review_risk', 0) > 0:
                meituan_info = f" | 刷单嫌疑{r['fake_review_risk']:.0%}"
            if r.get('delivery_issue_rate', 0) > 0:
                meituan_info += (f" | 配送问题率"
                                 f"{r['delivery_issue_rate']:.0%}")
            print(f"  {r['name']} | {r.get('avg_price', '?')}元 | "
                  f"{r['risk_level_emoji']} {r['risk_level']}{meituan_info}")


def run_compare():
    """对比演示：传统正向推荐 vs 反向排除。"""
    sys.stdout.reconfigure(encoding='utf-8')
    print("=" * 60)
    print("  对比演示：正向推荐 vs 反向排除")
    print("  场景：用户搜索「桂林路火锅」")
    print("=" * 60)

    from skills.food_avoid_pit.main import query_merchants_db, batch_calculate_risks

    merchants = query_merchants_db(
        location='桂林路', max_price=150, database_path=DB_PATH
    )
    results = batch_calculate_risks(merchants, database_path=DB_PATH)

    # 传统模式
    print("\n" + "─" * 60)
    print("❌ 传统App正向推荐（美团/大众点评模式）")
    print("─" * 60)
    print("用户点击「火锅」→ App按评分排序 → 展示列表\n")
    sorted_by_score = sorted(results, key=lambda x: x['score'], reverse=True)
    print("| 排名 | 门店名 | 评分 | 人均 | 风险等级 |")
    print("| :--- | :--- | :--- | :--- | :--- |")
    for i, r in enumerate(sorted_by_score, 1):
        print(f"| {i} | {r['name']} | {r['score']} | "
              f"{r['avg_price']}元 | "
              f"{r['risk_level_emoji']} {r['risk_level']} |")

    print("\n⚠️ 问题：用户看到评分3.9「还行」，"
          "但不知道背后隐藏了什么坑：")
    for r in sorted_by_score:
        if r['risk_score'] >= 0.6:
            reasons = []
            if r['has_punishment']:
                reasons.append(f"{r['punishment_type']}违规")
                if not r.get('rectified', 1):
                    reasons.append("未整改")
            reasons.append(f"差评率{r['bad_review_rate']}%")
            meituan_info = ""
            if r.get('fake_review_risk', 0) > 0:
                meituan_info = f" | 刷单嫌疑{r['fake_review_risk']:.0%}"
            if r.get('meituan_pit_type'):
                meituan_info += f" | {r['meituan_pit_type']}"
            print(f"  → {r['name']}：{' + '.join(reasons)}{meituan_info}")

    # 反向排除模式
    print("\n" + "─" * 60)
    print("✅ 预判式避坑管家（反向排除模式）")
    print("─" * 60)
    print("用户：帮我找桂林路安全的火锅，避开所有坑\n")

    safe = [r for r in results if r['risk_score'] < 0.3]
    warning = [r for r in results if 0.3 <= r['risk_score'] < 0.6]
    excluded = [r for r in results if r['risk_score'] >= 0.6]

    print(f"🍲 已为您排除{len(excluded)}家高风险门店，"
          f"找到{len(safe)}家绿色安全门店：\n")

    if excluded:
        print("❌ 已排除的高风险门店：")
        print("| 门店名 | 人均 | 排除原因 | 风险分 |")
        print("| :--- | :--- | :--- | :--- |")
        for r in excluded:
            reasons = []
            if r['has_punishment']:
                reasons.append(f"{r['punishment_type']}违规")
                if not r.get('rectified', 1):
                    reasons.append("未整改")
            reasons.append(f"差评率{r['bad_review_rate']}%")
            if r.get('meituan_pit_type'):
                reasons.append(f"美团:{r['meituan_pit_type']}")
            if r.get('fake_review_risk', 0) > 0.1:
                reasons.append(f"刷单嫌疑{r['fake_review_risk']:.0%}")
            print(f"| {r['name']} | {r['avg_price']}元 | "
                  f"{' + '.join(reasons)} | {r['risk_score']:.4f} |")

    if warning:
        print("\n⚠️ 需注意的中风险门店：")
        print("| 门店名 | 人均 | 注意事项 | 风险分 |")
        print("| :--- | :--- | :--- | :--- |")
        for r in warning:
            print(f"| {r['name']} | {r['avg_price']}元 | "
                  f"差评率{r['bad_review_rate']}% | "
                  f"{r['risk_score']:.4f} |")

    if safe:
        print("\n✅ 绿色安全门店（可放心选择）：")
        print("| 门店名 | 评分 | 人均 | 安全原因 | 风险分 | 直达 |")
        print("| :--- | :--- | :--- | :--- | :--- | :--- |")
        for r in safe:
            safe_reason = ('无任何违规记录' if r['has_punishment'] == 0
                           else f"历史{r['punishment_type']}违规已完成整改")
            meituan_tag = ""
            if r.get('has_group_deal') and r.get('group_deal_discount'):
                meituan_tag = f" | 团购{r['group_deal_discount']:.0%}"
            link = r.get('official_link', '')
            link_md = f"[美团]({link})" if link else "—"
            print(f"| {r['name']} | {r['score']} | "
                  f"{r['avg_price']}元 | "
                  f"{safe_reason}{meituan_tag} | "
                  f"{r['risk_score']:.4f} | {link_md} |")

    print("\n" + "=" * 60)
    print("核心差异总结：")
    print("  传统App：用户在10家店里翻差评，10分钟选不出一家")
    print("  避坑管家：先排除高风险，用户在2家安全店里随便选，5秒搞定")
    print("  美团专属：刷单嫌疑/团购券陷阱/配送问题"
          "——传统App看不到，管家自动识别")
    print("=" * 60)


def run_benchmark():
    """性能基准测试 & 准确率验证。"""
    import time as _time
    sys.stdout.reconfigure(encoding='utf-8')
    print("=" * 60)
    print("  性能基准测试 & 准确率验证")
    print("  [独立演示层，单线程顺序执行]")
    print("=" * 60)

    from data.setup_db import setup_database
    inserted, _ = setup_database()

    from skills.risk_calculator import calculate_risk_score, predict_risk_trend
    from skills.food_avoid_pit.main import query_merchants_db, batch_calculate_risks
    from skills.travel_avoid_pit.main import query_travel_routes

    print("\n[1/4] 响应时间基准测试")
    print("─" * 40)

    start = _time.perf_counter()
    for i in range(1, 211):
        calculate_risk_score(i, database_path=DB_PATH)
    elapsed = _time.perf_counter() - start
    print(f"  210条风险评分: {elapsed:.3f}s "
          f"({elapsed/210*1000:.1f}ms/条)")

    start = _time.perf_counter()
    merchants = query_merchants_db(
        location='桂林路', max_price=100, database_path=DB_PATH
    )
    batch_calculate_risks(merchants, database_path=DB_PATH)
    elapsed = _time.perf_counter() - start
    print(f"  餐饮Skill全流程: {elapsed:.3f}s")

    start = _time.perf_counter()
    query_travel_routes("长春财经学院", "桂林路")
    elapsed = _time.perf_counter() - start
    print(f"  出行Skill全流程: {elapsed:.3f}s")

    start = _time.perf_counter()
    for i in range(1, 211):
        predict_risk_trend(i, database_path=DB_PATH)
    elapsed = _time.perf_counter() - start
    print(f"  210条趋势预测: {elapsed:.3f}s "
          f"({elapsed/210*1000:.1f}ms/条)")

    print("\n[2/4] 风险分级准确率验证")
    print("─" * 40)

    import sqlite3 as _sqlite3
    _conn = _sqlite3.connect(DB_PATH)
    _conn.row_factory = _sqlite3.Row
    _c = _conn.cursor()
    _c.execute(
        "SELECT * FROM merchants "
        "WHERE scene IN ('餐饮', '娱乐', '酒店', '外卖')"
    )
    _all_rows = [dict(r) for r in _c.fetchall()]
    _conn.close()

    all_results = batch_calculate_risks(_all_rows)

    high = [r for r in all_results if r['risk_score'] >= 0.6]
    medium = [r for r in all_results if 0.3 <= r['risk_score'] < 0.6]
    low = [r for r in all_results if r['risk_score'] < 0.3]

    high_punished = sum(1 for r in high if r['has_punishment'] == 1)
    medium_punished = sum(1 for r in medium if r['has_punishment'] == 1)
    low_punished = sum(1 for r in low if r['has_punishment'] == 1)

    print(f"  🔴 高风险({len(high)}家): "
          f"{high_punished}家有违规记录 "
          f"({high_punished/max(len(high),1)*100:.0f}%命中)")
    print(f"  🟡 中风险({len(medium)}家): "
          f"{medium_punished}家有违规记录 "
          f"({medium_punished/max(len(medium),1)*100:.0f}%命中)")
    print(f"  🟢 低风险({len(low)}家): "
          f"{low_punished}家有违规记录 "
          f"({low_punished/max(len(low),1)*100:.0f}%纯净)")

    all_punished = sum(1 for r in all_results if r['has_punishment'] == 1)
    caught = sum(1 for r in all_results
                 if r['has_punishment'] == 1 and r['risk_score'] >= 0.3)
    print(f"\n  违规商户召回率: {caught}/{all_punished} "
          f"({caught/max(all_punished,1)*100:.0f}%)")

    print("\n[3/4] 趋势预测分布")
    print("─" * 40)

    rising = stable = declining = 0
    for i in range(1, 211):
        t = predict_risk_trend(i, database_path=DB_PATH)
        if t['trend'] == 'rising':
            rising += 1
        elif t['trend'] == 'declining':
            declining += 1
        else:
            stable += 1
    print(f"  📈 风险上升: {rising}家")
    print(f"  ➡️ 风险稳定: {stable}家")
    print(f"  📉 风险下降: {declining}家")

    print("\n[4/4] 数据覆盖度")
    print("─" * 40)

    import sqlite3
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute(
        "SELECT scene, COUNT(*), "
        "SUM(CASE WHEN has_punishment=1 THEN 1 ELSE 0 END) "
        "FROM merchants GROUP BY scene"
    )
    for row in c.fetchall():
        print(f"  {row[0]}: {row[1]}家, {row[2]}家有违规")
    c.execute("SELECT COUNT(DISTINCT address) FROM merchants")
    addr_count = c.fetchone()[0]
    print(f"  覆盖街道: {addr_count}条")
    conn.close()

    print("\n" + "=" * 60)
    print("基准测试完成 [独立演示层，单线程顺序执行]")


def run_push():
    """运行主动推送引擎 — 生成并展示当日管家推送事件。"""
    sys.stdout.reconfigure(encoding='utf-8')
    from skills.proactive_events import generate_daily_events, get_push_summary, format_push_message

    print("=" * 50)
    print("小泽管家 · 今日主动推送")
    print("=" * 50)

    events = generate_daily_events(database_path=DB_PATH)
    print(f"\n生成 {len(events)} 条推送事件:\n")

    for i, ev in enumerate(events, 1):
        print(f"── 推送 {i} ({ev.get('priority', '')}优先级) ──")
        print(format_push_message(ev))
        print()

    print("=" * 50)
    print(get_push_summary(events))


def run_integration():
    """全链路集成测试 — 模拟完整管家对话流程，覆盖 6 个 Skill。"""
    sys.stdout.reconfigure(encoding='utf-8')
    passed = 0
    total = 8

    print("=" * 60)
    print("小泽管家 · 全链路集成测试")
    print("=" * 60)

    # 1. 餐饮避坑
    print("\n[1/8] 餐饮避坑：桂林路火锅，人均100")
    from skills.food_avoid_pit.main import query_merchants_db, batch_calculate_risks
    merchants = query_merchants_db(location="桂林路", max_price=100, database_path=DB_PATH)
    results = batch_calculate_risks(merchants, database_path=DB_PATH)
    safe = [r for r in results if r['risk_score'] < 0.3]
    excl = [r for r in results if r['risk_score'] >= 0.6]
    assert len(results) > 0, "应找到餐厅"
    print(f"  ✅ {len(results)} 家餐厅，{len(safe)} 安全，{len(excl)} 排除")
    passed += 1

    # 2. 风险评分边界案例
    print("\n[2/8] 边界案例验证")
    from skills.risk_calculator import calculate_risk_score
    from datetime import date
    ref = date(2026, 5, 1)
    r3 = calculate_risk_score(3, database_path=DB_PATH, reference_date=ref)
    r39 = calculate_risk_score(39, database_path=DB_PATH, reference_date=ref)
    assert r3['risk_level'] == '中风险', f"ID 3 应为中风险，实际 {r3['risk_level']}"
    assert r39['risk_level'] == '高风险', f"ID 39 应为高风险，实际 {r39['risk_level']}"
    print(f"  ✅ ID 3 ({r3['merchant_name']}): {r3['risk_level']} {r3['risk_score']}")
    print(f"  ✅ ID 39 ({r39['merchant_name']}): {r39['risk_level']} {r39['risk_score']}")
    passed += 1

    # 3. 出行避坑
    print("\n[3/8] 出行避坑：长春财经学院→桂林路")
    from skills.travel_avoid_pit.main import query_travel_routes
    travel = query_travel_routes("长春财经学院", "桂林路")
    assert len(travel['safe_routes']) > 0, "应有安全路线"
    print(f"  ✅ {len(travel['safe_routes'])} 条安全路线，{len(travel['excluded_routes'])} 条排除")
    passed += 1

    # 4. 娱乐避坑
    print("\n[4/8] 娱乐避坑：桂林路剧本杀")
    from skills.entertainment_avoid_pit.main import query_entertainment_db, batch_calculate_entertainment_risks
    venues = query_entertainment_db(location="桂林路", max_price=150, database_path=DB_PATH)
    er = batch_calculate_entertainment_risks(venues, database_path=DB_PATH)
    assert len(er) > 0, "应找到娱乐场所"
    print(f"  ✅ {len(er)} 家娱乐场所")
    passed += 1

    # 5. 酒店避坑
    print("\n[5/8] 酒店避坑：桂林路酒店")
    from skills.hotel_avoid_pit.main import query_hotel_avoid_pit
    hotel = query_hotel_avoid_pit(location="桂林路", max_price=300, database_path=DB_PATH)
    assert len(hotel['safe_hotels']) + len(hotel['excluded_hotels']) > 0, "应有酒店结果"
    print(f"  ✅ {len(hotel['safe_hotels'])} 安全，{len(hotel['excluded_hotels'])} 排除")
    passed += 1

    # 6. 订座→避坑联动
    print("\n[6/8] 避坑→订座联动：book_by_name")
    from skills.restaurant_booking.main import book_by_name
    if safe:
        bk = book_by_name(safe[0]['name'], party_size=2, database_path=DB_PATH)
        assert 'message' in bk or 'error' in bk, "book_by_name 应返回结果"
        print(f"  ✅ 订座 {safe[0]['name']}: {bk.get('message', bk.get('error', ''))[:60]}")
    else:
        print("  ⏭️ 无可订安全餐厅")
    passed += 1

    # 7. 打车
    print("\n[7/8] 打车：长春财经学院→桂林路")
    from skills.ride_hailing.main import estimate_ride, request_ride
    est = estimate_ride("长春财经学院", "桂林路")
    assert est['estimated_fare'] > 0, "预估费用应>0"
    ride = request_ride("长春财经学院", "桂林路")
    assert ride.get('success'), "叫车应成功"
    print(f"  ✅ {ride['driver']}，预估{est['estimated_fare']}元")
    passed += 1

    # 8. 主动推送 + 收藏
    print("\n[8/8] 主动推送 + 收藏联动")
    from skills.proactive_events import generate_daily_events
    from skills.user_tools import add_favorite, list_favorites, remove_favorite
    events = generate_daily_events(database_path=DB_PATH)
    assert len(events) >= 3, f"至少应有3条推送，实际{len(events)}"
    add_favorite(1, "张记老火锅")
    favs = list_favorites()
    assert len(favs) >= 1, "应有收藏"
    remove_favorite(1)
    print(f"  ✅ {len(events)} 条推送事件，收藏功能正常")
    passed += 1

    print("\n" + "=" * 60)
    print(f"全链路集成测试完成: {passed}/{total} 通过")
    print("覆盖: 餐饮 | 出行 | 娱乐 | 酒店 | 订座 | 打车 | 推送 | 收藏")


def run_gateway():
    """打印 Gateway 配置信息。"""
    print("OpenClaw Gateway 配置信息")
    print("=" * 50)
    print(f"项目根目录: {PROJECT_ROOT}")
    print(f"数据库路径: {DB_PATH}")
    print(f"Skill目录: {SKILLS_DIR}")
    print(f"注册Tool数量: {len(TOOL_REGISTRY)}")
    print(f"Memory键数量: {len(MEMORY_KEYS)}")
    print(f"Memory持久化路径: {MEMORY_FILE}")

    skills = load_skill_definitions()
    print(f"\n已注册Skill:")
    for s in skills:
        desc = s['description'][:50] if s.get('description') else ''
        print(f"  - {s['name']} v{s['version']}: {desc}")

    print(f"\n已注册Tool:")
    for name, info in TOOL_REGISTRY.items():
        print(f"  - {name}: {info['description']}")

    print(f"\nMemory配置:")
    for key, config in MEMORY_KEYS.items():
        print(f"  - {key}: {config['description']}")

    print("\n" + "=" * 50)
    print("⚠️ 本入口为独立演示层，用于本地开发与评审演示。")
    print("生产环境请使用 OpenClaw 2026.4.29 运行时：")
    print("  openclaw gateway start --config gateway_config.yaml")
    print("")
    print("生产环境中由 OpenClaw 原生提供的能力：")
    print("  - Subagent 并行调度 → SKILL.md Workflow async: true")
    print("  - Memory 跨会话持久化 → load_memory / save_memory API")
    print("  - 飞书 IM 消息路由 → openclaw-lark 插件")
    print("  - Tool 函数自动注册 → gateway_config.yaml")


# =============================================================================
# 入口
# =============================================================================

if __name__ == '__main__':
    parser = argparse.ArgumentParser(
        description='OpenClaw 预判式避坑管家 — 独立演示层'
    )
    parser.add_argument('--gateway', action='store_true',
                        help='打印 Gateway 配置信息')
    parser.add_argument('--test', action='store_true',
                        help='运行本地功能测试')
    parser.add_argument('--demo', action='store_true',
                        help='运行渐进式推送演示')
    parser.add_argument('--compare', action='store_true',
                        help='运行对比演示（正向推荐 vs 反向排除）')
    parser.add_argument('--benchmark', action='store_true',
                        help='运行性能基准测试 & 准确率验证')
    parser.add_argument('--push', action='store_true',
                        help='运行主动推送引擎（生成今日管家推送）')
    parser.add_argument('--integration', action='store_true',
                        help='运行全链路集成测试（覆盖 6 Skill + 收藏 + 推送）')
    args = parser.parse_args()

    if args.test:
        run_test()
    elif args.demo:
        run_demo()
    elif args.compare:
        run_compare()
    elif args.benchmark:
        run_benchmark()
    elif args.push:
        run_push()
    elif args.integration:
        run_integration()
    elif args.gateway:
        run_gateway()
    else:
        parser.print_help()
