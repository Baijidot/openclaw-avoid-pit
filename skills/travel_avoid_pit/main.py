#!/usr/bin/env python3
"""
出行避坑反向规划助手 - 核心实现
==================================
数据安全合规声明：
本模块仅使用用户显式输入的地址文本和出行偏好参数，
不收集、不存储任何用户的真实个人信息或实时位置数据。
所有路线规划基于高德地图公开API及本地Mock数据，
地址解析使用预置坐标映射表，不追踪用户实际位置。
"""
import sqlite3
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, os.path.dirname(__file__))
from amap_tools import get_driving_route, get_traffic_status, filter_safe_routes, query_intercity_routes, filter_economy_routes, plan_multi_city_itinerary

_DEFAULT_DB = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    'data', 'local_life.db'
)

ADDRESS_COORD_MAP = {
    "长春市南关区净月大街": "125.425,43.820",
    "长春市朝阳区桂林路": "125.328,43.880",
    "长春市绿园区站前路": "125.280,43.900",
    "长春市宽城区长白路": "125.350,43.910",
    "长春财经学院": "125.425,43.820",
    "桂林路": "125.328,43.880",
    "长春西站": "125.280,43.900",
    "长春站": "125.350,43.910",
}


def resolve_address(address: str) -> str:
    """
    将用户输入的地址解析为经纬度坐标

    参数：
        address: 地址文本（如"长春财经学院"、"桂林路"）

    返回：
        经纬度字符串（如"125.425,43.820"），未匹配时返回空字符串
    """
    for key, coord in ADDRESS_COORD_MAP.items():
        if key in address or address in key:
            return coord
    return ""


def query_travel_routes(
    origin: str,
    destination: str,
    api_key: str = None,
    database_path: str = None
) -> dict:
    """
    查询出行路线并执行避坑过滤

    参数：
        origin: 起点地址
        destination: 终点地址
        api_key: 高德API密钥，默认从环境变量读取
        database_path: 数据库路径（默认使用项目 data/local_life.db）

    返回：
        {
            'safe_routes': [...],     # 安全路线列表
            'excluded_routes': [...], # 被排除的路线及原因
            'origin': str,
            'destination': str
        }
    """
    if database_path is None:
        database_path = _DEFAULT_DB
    route_result = get_driving_route(origin, destination, api_key=api_key)
    routes = route_result.get('routes', [])

    origin_coord = resolve_address(origin)
    dest_coord = resolve_address(destination)

    # 获取路况数据：优先使用坐标调用高德API，Mock降级使用地址名称匹配
    traffic_data = None
    if origin_coord and dest_coord:
        traffic_data = get_traffic_status(origin_coord, dest_coord, api_key=api_key)
    # 无API Key时，直接用地址名称查询Mock路况（Mock键使用地址名而非坐标）
    if traffic_data is None:
        traffic_data = get_traffic_status(origin, destination, api_key=api_key)

    safe_routes = filter_safe_routes(routes, traffic_data)

    excluded = []
    if safe_routes:
        excluded = safe_routes[0].get('_excluded_reasons', [])
        for s in safe_routes:
            s.pop('_excluded_count', None)
            s.pop('_excluded_reasons', None)

    if not safe_routes and routes:
        excluded = [{"route_name": r.get("route_name", "未知路线"), "reasons": ["所有路线均不安全"]} for r in routes]

    return {
        'safe_routes': safe_routes,
        'excluded_routes': excluded,
        'origin': origin,
        'destination': destination,
        'data_source': route_result.get('_source', 'unknown')
    }


def format_travel_output(result: dict) -> str:
    """
    将出行避坑结果格式化为Markdown输出

    参数：
        result: query_travel_routes 的返回值

    返回：
        格式化的Markdown字符串
    """
    safe = result.get('safe_routes', [])
    excluded = result.get('excluded_routes', [])
    origin = result.get('origin', '')
    destination = result.get('destination', '')

    if not safe and not excluded:
        return f"未找到从{origin}到{destination}的出行方案。"

    lines = []
    lines.append(f"🚗 **已为您备好出行避坑方案**")
    lines.append("")

    if excluded:
        lines.append(f"从**{origin}**出发，已为您避开：")
        for ex in excluded:
            name = ex.get('route_name', '未知路线')
            reasons = ex.get('reasons', [])
            lines.append(f"- {name}（{', '.join(reasons)}）")
        lines.append("")

    if safe:
        lines.append("✅ **推荐方案：**")
        for i, r in enumerate(safe, 1):
            name = r.get('route_name', f'方案{i}')
            duration = r.get('duration', '?')
            cost = r.get('cost', 0)
            congestion = r.get('congestion_prob', 0)
            lines.append(f"**{name}**：全程约{duration}分钟，费用{cost}元，拥堵概率{congestion * 100:.0f}%")

            steps = r.get('steps', [])
            if steps:
                for step in steps:
                    lines.append(f"  → {step}")

    return "\n".join(lines)


def query_intercity_travel(
    origin: str,
    destination: str,
    max_budget: int = None,
    min_comfort: int = 5,
) -> dict:
    plans = query_intercity_routes(origin, destination)
    if not plans:
        return {"origin": origin, "destination": destination, "economy_plans": [], "excluded_plans": []}

    economy = filter_economy_routes(plans, max_budget=max_budget, min_comfort=min_comfort)

    excluded = []
    economy_names = {p["plan_name"] for p in economy}
    for p in plans:
        if p["plan_name"] not in economy_names:
            reasons = []
            if p.get("comfort_score", 5) < min_comfort:
                reasons.append(f"舒适度仅{p['comfort_score']}分")
            if max_budget and p["cost"] > max_budget:
                reasons.append(f"超出预算({p['cost']}>{max_budget})")
            pits = p.get("pit_labels", "")
            if "安全风险" in pits:
                reasons.append("存在安全风险")
            excluded.append({"plan_name": p["plan_name"], "reasons": reasons})

    return {
        "origin": origin,
        "destination": destination,
        "economy_plans": economy,
        "excluded_plans": excluded,
    }


def format_intercity_output(result: dict) -> str:
    origin = result.get("origin", "")
    destination = result.get("destination", "")
    economy = result.get("economy_plans", [])
    excluded = result.get("excluded_plans", [])

    if not economy and not excluded:
        return f"未找到从{origin}到{destination}的出行方案。"

    lines = []
    lines.append(f"🚄✈️ **{origin} → {destination} 省钱舒适出行方案**")
    lines.append("")

    if excluded:
        lines.append(f"❌ 已排除 {len(excluded)} 个不推荐方案：")
        for ex in excluded:
            name = ex["plan_name"]
            reasons = " + ".join(ex["reasons"])
            lines.append(f"- ~~{name}~~（{reasons}）")
        lines.append("")

    if economy:
        lines.append("✅ **最实惠最舒服的方案（按性价比排序）：**")
        lines.append("")
        lines.append("| 方案 | 交通方式 | 耗时 | 费用 | 舒适度 | 性价比 | 注意事项 |")
        lines.append("| :--- | :--- | :--- | :--- | :--- | :--- | :--- |")

        for p in economy:
            name = p["plan_name"]
            mode = p.get("mode", "")
            duration_h = p["total_duration"] // 60
            duration_m = p["total_duration"] % 60
            duration_str = f"{duration_h}h{duration_m}m" if duration_h > 0 else f"{duration_m}m"
            cost = f"{p['total_cost']}元"
            comfort = "⭐" * p.get("comfort_score", 5)
            value = f"{p.get('value_score', 0):.1f}"
            pit = p.get("pit_labels", "无")
            lines.append(f"| {name} | {mode} | {duration_str} | {cost} | {comfort} | {value} | {pit} |")

        lines.append("")
        best = economy[0]
        lines.append(f"💡 **最佳推荐：{best['plan_name']}** — {best.get('mode','')}，{best['total_cost']}元，舒适度{best.get('comfort_score',5)}/10，性价比{best.get('value_score',0):.1f}")

    lines.append("")
    lines.append("---")
    lines.append("💬 *想调整预算或舒适度？回复「预算X元」或「舒适优先」即可重新筛选。*")

    return "\n".join(lines)


def plan_trip(
    home: str,
    cities: list,
    depart_date: str = None,
    return_date: str = None,
    days_per_city: dict = None,
    max_budget: int = None,
    min_comfort: int = 5,
) -> dict:
    return plan_multi_city_itinerary(
        home=home,
        cities=cities,
        depart_date=depart_date,
        return_date=return_date,
        days_per_city=days_per_city,
        max_budget=max_budget,
        min_comfort=min_comfort,
    )


def format_trip_output(result: dict) -> str:
    home = result.get("home", "")
    cities = result.get("cities", [])
    days_per_city = result.get("days_per_city", {})
    legs = result.get("legs", [])
    itinerary = result.get("itinerary", [])
    total_cost = result.get("total_cost", 0)
    total_travel = result.get("total_travel_minutes", 0)
    total_days = result.get("total_days", 0)
    depart_date = result.get("depart_date", "")
    return_date = result.get("return_date", "")

    if not cities:
        return "未指定要去的城市。"

    lines = []
    city_str = " → ".join(cities)
    lines.append(f"🗺️ **{home}出发 · {city_str} · 返回{home}**")
    lines.append("")

    if depart_date:
        lines.append(f"📅 出发日期：{depart_date}")
    if return_date:
        lines.append(f"📅 返回日期：{return_date}")
    lines.append(f"⏱️ 总行程：{total_days}天（含交通日）")
    travel_h = total_travel // 60
    travel_m = total_travel % 60
    lines.append(f"💰 总交通费：**{total_cost}元** | 总交通时间：{travel_h}h{travel_m}m")
    lines.append("")

    lines.append("---")
    lines.append("📋 **逐日行程：**")
    lines.append("")

    for entry in itinerary:
        if entry["type"] == "travel":
            lines.append(f"**🚀 Day {entry['day']} · {entry['date']} — 交通日**")
            lines.append(f"  {entry['from']} → {entry['to']}")
            lines.append(f"  ✅ {entry['plan']}（{entry['mode']}）· {entry['duration']} · {entry['cost']}元 · 舒适度{'⭐' * entry['comfort']}")
            if entry.get("pit_labels") and entry["pit_labels"] not in ("", "无"):
                lines.append(f"  ⚠️ {entry['pit_labels']}")
            lines.append("")
        elif entry["type"] == "stay":
            lines.append(f"**🏨 Day {entry['day']}+ · {entry['date_range']} — {entry['city']}游玩**")
            lines.append(f"  停留 {entry['days']} 天")
            lines.append("")

    lines.append("---")
    lines.append("📊 **交通费用明细：**")
    lines.append("")
    lines.append("| 路段 | 方案 | 方式 | 耗时 | 费用 | 舒适度 |")
    lines.append("| :--- | :--- | :--- | :--- | :--- | :--- |")

    for leg in legs:
        best = leg["best_plan"]
        dur_h = best.get("total_duration", 0) // 60
        dur_m = best.get("total_duration", 0) % 60
        dur_str = f"{dur_h}h{dur_m}m" if dur_h > 0 else f"{dur_m}m"
        comfort = "⭐" * best.get("comfort_score", 0)
        lines.append(f"| {leg['from']}→{leg['to']} | {best.get('plan_name','')} | {best.get('mode','')} | {dur_str} | {best.get('total_cost',0)}元 | {comfort} |")

    lines.append("")
    lines.append(f"💰 **交通总费用：{total_cost}元**")

    lines.append("")
    lines.append("---")
    lines.append("💬 *想调整行程？回复「加1天北京」「预算5000元」「跳过大连」即可重新规划。*")

    return "\n".join(lines)


if __name__ == '__main__':
    import sys
    sys.stdout.reconfigure(encoding='utf-8')

    print("=== 测试 resolve_address ===")
    for addr in ["长春财经学院", "桂林路", "长春西站"]:
        coord = resolve_address(addr)
        print(f"  {addr} → {coord}")

    print("\n=== 测试 query_travel_routes ===")
    result = query_travel_routes("长春财经学院", "桂林路")
    print(f"安全路线: {len(result['safe_routes'])} 条")
    print(f"排除路线: {len(result['excluded_routes'])} 条")
    print(f"数据源: {result['data_source']}")

    print("\n=== 测试 format_travel_output ===")
    output = format_travel_output(result)
    print(output)

    print("\n=== 测试大交通：长春→北京 ===")
    intercity = query_intercity_travel("长春", "北京")
    print(f"经济方案: {len(intercity['economy_plans'])} 个")
    print(f"排除方案: {len(intercity['excluded_plans'])} 个")
    output2 = format_intercity_output(intercity)
    print(output2)

    print("\n=== 测试大交通：长春→上海（预算800元） ===")
    intercity2 = query_intercity_travel("长春", "上海", max_budget=800)
    output3 = format_intercity_output(intercity2)
    print(output3)

    print("\n=== 测试多城市行程规划 ===")
    trip = plan_trip(
        home="长春",
        cities=["北京", "西安", "成都"],
        depart_date="2026-07-01",
        return_date="2026-07-10",
        days_per_city={"北京": 3, "西安": 2, "成都": 3},
        max_budget=5000,
    )
    output4 = format_trip_output(trip)
    print(output4)
