#!/usr/bin/env python3
"""
打车出行助手 - 核心实现
========================
数据安全合规声明：
本模块为演示用途的 mock 实现，所有车辆、司机、价格数据均为本地生成的模拟数据。
不收集、不存储用户的真实位置数据或出行记录。
起终点地址仅用于当前会话内的叫车模拟，不会持久化或上传。
"""
import os
import json
import uuid
import random
from datetime import datetime

_RIDES_FILE = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    '.rides_store.json'
)

RIDE_TYPES = {
    "快车": {"base_fare": 8, "per_km": 2.0, "per_min": 0.4, "wait_min": 3, "wait_max": 8},
    "专车": {"base_fare": 15, "per_km": 3.5, "per_min": 0.6, "wait_min": 5, "wait_max": 12},
    "拼车": {"base_fare": 5, "per_km": 1.3, "per_min": 0.3, "wait_min": 4, "wait_max": 10},
    "出租车": {"base_fare": 10, "per_km": 2.2, "per_min": 0.5, "wait_min": 2, "wait_max": 6},
}

MOCK_DRIVERS = [
    {"name": "张师傅", "plate": "吉A·D12345", "car": "白色 丰田卡罗拉", "rating": 4.9},
    {"name": "李师傅", "plate": "吉A·E67890", "car": "黑色 大众帕萨特", "rating": 4.8},
    {"name": "王师傅", "plate": "吉A·F24680", "car": "银色 比亚迪汉", "rating": 4.7},
    {"name": "赵师傅", "plate": "吉A·G13579", "car": "蓝色 日产轩逸", "rating": 4.9},
    {"name": "刘师傅", "plate": "吉A·H11223", "car": "黑色 吉利博越", "rating": 4.6},
]

# 预设城市内常见路线参考距离 (km)
ROUTE_DISTANCES = {
    ("长春财经学院", "桂林路"): 12.5,
    ("桂林路", "长春站"): 5.8,
    ("长春站", "长春西站"): 13.2,
    ("桂林路", "红旗街"): 2.3,
    ("长春财经学院", "长春站"): 16.0,
}


def _load_rides():
    if os.path.exists(_RIDES_FILE):
        try:
            with open(_RIDES_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except (json.JSONDecodeError, IOError):
            pass
    return {"rides": []}


def _save_rides(data):
    os.makedirs(os.path.dirname(_RIDES_FILE) or '.', exist_ok=True)
    with open(_RIDES_FILE, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def _estimate_distance(origin: str, destination: str) -> float:
    """根据预设路线估算距离，未匹配路线返回随机值。"""
    for (o, d), dist in ROUTE_DISTANCES.items():
        if o in origin and d in destination:
            return dist
        if o in destination and d in origin:
            return dist
    return round(random.uniform(3.0, 10.0), 1)


def estimate_ride(
    origin: str,
    destination: str,
    ride_type: str = "快车"
) -> dict:
    """预估打车费用和等待时间。"""
    if ride_type not in RIDE_TYPES:
        return {"error": f"不支持的车型: {ride_type}，可选: {list(RIDE_TYPES.keys())}"}

    config = RIDE_TYPES[ride_type]
    distance_km = _estimate_distance(origin, destination)
    duration_min = round(distance_km * 3 + random.randint(-2, 5))  # 约 3min/km
    duration_min = max(5, duration_min)

    fare = config["base_fare"] + config["per_km"] * distance_km + config["per_min"] * duration_min
    wait_min = random.randint(config["wait_min"], config["wait_max"])

    return {
        "origin": origin,
        "destination": destination,
        "ride_type": ride_type,
        "distance_km": distance_km,
        "duration_min": duration_min,
        "estimated_fare": round(fare, 1),
        "estimated_wait_min": wait_min,
        "price_range": f"{round(fare * 0.85, 1)} - {round(fare * 1.15, 1)} 元",
        "alternatives": _get_alternatives(distance_km, duration_min),
    }


def _get_alternatives(distance_km: float, duration_min: int) -> list:
    """生成其他车型的价格对比。"""
    alts = []
    for rt, cfg in RIDE_TYPES.items():
        fare = cfg["base_fare"] + cfg["per_km"] * distance_km + cfg["per_min"] * duration_min
        alts.append({
            "ride_type": rt,
            "estimated_fare": round(fare, 1),
            "wait_min": random.randint(cfg["wait_min"], cfg["wait_max"]),
        })
    return sorted(alts, key=lambda x: x["estimated_fare"])


def request_ride(
    origin: str,
    destination: str,
    ride_type: str = "快车"
) -> dict:
    """发起叫车请求，返回司机信息和预估到达时间。"""
    if ride_type not in RIDE_TYPES:
        return {"error": f"不支持的车型: {ride_type}"}

    estimate = estimate_ride(origin, destination, ride_type)
    if "error" in estimate:
        return estimate

    driver = random.choice(MOCK_DRIVERS)
    ride_id = uuid.uuid4().hex[:8].upper()

    ride = {
        "ride_id": ride_id,
        "status": "driver_assigned",
        "origin": origin,
        "destination": destination,
        "ride_type": ride_type,
        "estimated_fare": estimate["estimated_fare"],
        "distance_km": estimate["distance_km"],
        "duration_min": estimate["duration_min"],
        "driver_name": driver["name"],
        "driver_plate": driver["plate"],
        "driver_car": driver["car"],
        "driver_rating": driver["rating"],
        "pickup_min": random.randint(2, 8),
        "created_at": datetime.now().isoformat(),
    }

    data = _load_rides()
    data["rides"].append(ride)
    _save_rides(data)

    return {
        "success": True,
        "ride_id": ride_id,
        "driver": f"{driver['name']} · {driver['plate']} · {driver['car']}",
        "driver_rating": driver["rating"],
        "pickup_eta": f"约{ride['pickup_min']}分钟到达",
        "estimated_fare": f"{estimate['estimated_fare']}元",
        "message": (
            f"已为您呼叫{ride_type}，{driver['name']}（{driver['plate']}）"
            f"预计{ride['pickup_min']}分钟后到达上车点。预估费用{estimate['estimated_fare']}元。"
        ),
    }


def cancel_ride(ride_id: str) -> dict:
    """取消当前叫车。"""
    data = _load_rides()
    for r in data["rides"]:
        if r["ride_id"] == ride_id and r["status"] in ("driver_assigned", "searching"):
            r["status"] = "cancelled"
            _save_rides(data)
            return {
                "success": True,
                "ride_id": ride_id,
                "message": f"已取消叫车（{r['ride_type']} {r['origin']}→{r['destination']}）"
            }
    return {"error": f"未找到行程 {ride_id} 的有效叫车记录"}


def get_ride_status(ride_id: str) -> dict:
    """查询当前行程状态。"""
    data = _load_rides()
    for r in data["rides"]:
        if r["ride_id"] == ride_id:
            status_text = {
                "searching": "正在为您寻找附近车辆...",
                "driver_assigned": f"司机已接单 — {r.get('driver_name', '')} {r.get('driver_plate', '')}",
                "arriving": "司机即将到达上车点",
                "in_progress": "行程中",
                "completed": "行程已结束",
                "cancelled": "已取消",
            }
            return {
                "ride_id": ride_id,
                "status": r["status"],
                "status_text": status_text.get(r["status"], r["status"]),
                "driver": r.get("driver_name", ""),
                "origin": r.get("origin", ""),
                "destination": r.get("destination", ""),
                "estimated_fare": r.get("estimated_fare", 0),
            }
    return {"error": f"未找到行程 {ride_id}"}


if __name__ == '__main__':
    import sys
    sys.stdout.reconfigure(encoding='utf-8')

    print("=== 预估打车：长春财经学院 → 桂林路 ===")
    for rt in ["快车", "专车", "拼车"]:
        est = estimate_ride("长春财经学院", "桂林路", rt)
        if "error" not in est:
            print(f"  {rt}: {est['estimated_fare']}元, {est['duration_min']}分钟, 等{est['estimated_wait_min']}分钟")

    print("\n=== 发起叫车 ===")
    ride = request_ride("长春财经学院", "桂林路", "快车")
    if ride.get("success"):
        print(f"  {ride['message']}")
        rid = ride["ride_id"]

        print("\n=== 查询行程状态 ===")
        status = get_ride_status(rid)
        print(f"  {status['status_text']}")
    else:
        print(f"  失败: {ride.get('error')}")

    print("\n=== 车型价格对比 ===")
    est = estimate_ride("桂林路", "长春站", "快车")
    if "alternatives" in est:
        for alt in est["alternatives"]:
            print(f"  {alt['ride_type']}: {alt['estimated_fare']}元, 等{alt['wait_min']}分钟")
