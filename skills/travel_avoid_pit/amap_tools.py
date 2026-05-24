#!/usr/bin/env python3
"""
出行避坑反向规划助手 - 高德地图API工具
=========================================
数据安全合规声明：
本模块调用高德地图公开API获取实时路况与路线规划数据，
API Key 从环境变量 AMAP_API_KEY 读取，不硬编码。
所有请求参数为用户显式输入的地址文本，不涉及用户实时位置追踪。
无 API Key 时自动降级为本地 Mock 数据，不出站请求。
"""
import os
import json

AMAP_BASE_URL = "https://restapi.amap.com/v3"

MOCK_ROUTES = [
    {
        "origin": "长春市南关区净月大街",
        "destination": "长春市朝阳区桂林路",
        "routes": [
            {
                "route_name": "经解放大路（最短路径）",
                "duration": 22,
                "distance": 14500,
                "traffic_lights": 18,
                "congestion_prob": 0.85,
                "hazards": ["高峰期拥堵", "延时风险高"],
                "cost": 35,
                "steps": [
                    "净月大街向南行驶",
                    "右转进入卫星路",
                    "沿解放大路直行",
                    "右转进入桂林路"
                ]
            },
            {
                "route_name": "绕行南四环",
                "duration": 28,
                "distance": 18500,
                "traffic_lights": 12,
                "congestion_prob": 0.25,
                "hazards": ["部分路段施工"],
                "cost": 45,
                "steps": [
                    "净月大街向南",
                    "右转进入南四环路",
                    "沿南四环向西行驶",
                    "左转进入桂林路"
                ]
            },
            {
                "route_name": "地铁1号线",
                "duration": 25,
                "distance": 15200,
                "traffic_lights": 0,
                "congestion_prob": 0.0,
                "hazards": [],
                "cost": 3,
                "steps": [
                    "步行至净月潭公园站",
                    "乘坐地铁1号线（北环城路方向）",
                    "桂林路站下车，步行约5分钟"
                ]
            }
        ]
    },
    {
        "origin": "长春市南关区净月大街",
        "destination": "长春市绿园区站前路",
        "routes": [
            {
                "route_name": "经解放大路（车流密集）",
                "duration": 35,
                "distance": 22000,
                "traffic_lights": 25,
                "congestion_prob": 0.85,
                "hazards": ["高峰期拥堵", "延时风险高"],
                "cost": 35,
                "steps": [
                    "净月大街直行",
                    "进入解放大路",
                    "沿解放大路向西",
                    "右转进入站前路"
                ]
            },
            {
                "route_name": "绕行南四环",
                "duration": 32,
                "distance": 24500,
                "traffic_lights": 14,
                "congestion_prob": 0.25,
                "hazards": ["部分路段施工"],
                "cost": 45,
                "steps": [
                    "净月大街向南",
                    "右转进入南四环路",
                    "沿南四环向西",
                    "左转进入站前路"
                ]
            },
            {
                "route_name": "地铁1号线",
                "duration": 30,
                "distance": 18000,
                "traffic_lights": 0,
                "congestion_prob": 0.03,
                "hazards": [],
                "cost": 4,
                "steps": [
                    "步行至净月潭公园站",
                    "乘坐地铁1号线（北环城路方向）",
                    "长春西站下车"
                ]
            }
        ]
    },
    {
        "origin": "长春市南关区净月大街",
        "destination": "长春市朝阳区红旗街",
        "routes": [
            {
                "route_name": "经人民大街（常规路线）",
                "duration": 20,
                "distance": 12000,
                "traffic_lights": 15,
                "congestion_prob": 0.70,
                "hazards": ["早晚高峰拥堵"],
                "cost": 28,
                "steps": [
                    "净月大街向北行驶",
                    "进入人民大街",
                    "沿人民大街向北",
                    "右转进入红旗街"
                ]
            },
            {
                "route_name": "地铁1号线+步行",
                "duration": 22,
                "distance": 13000,
                "traffic_lights": 0,
                "congestion_prob": 0.0,
                "hazards": [],
                "cost": 3,
                "steps": [
                    "步行至净月潭公园站",
                    "乘坐地铁1号线",
                    "红旗街站下车步行3分钟"
                ]
            },
            {
                "route_name": "经卫星路绕行",
                "duration": 25,
                "distance": 16000,
                "traffic_lights": 10,
                "congestion_prob": 0.15,
                "hazards": [],
                "cost": 32,
                "steps": [
                    "净月大街向西",
                    "进入卫星路",
                    "沿卫星路向西",
                    "右转进入红旗街"
                ]
            }
        ]
    },
    {
        "origin": "长春市朝阳区桂林路",
        "destination": "长春市宽城区长白路",
        "routes": [
            {
                "route_name": "经辽宁路（黑车高频）",
                "duration": 18,
                "distance": 9000,
                "traffic_lights": 12,
                "congestion_prob": 0.65,
                "hazards": ["黑车高频", "不安全"],
                "cost": 22,
                "steps": [
                    "桂林路向东行驶",
                    "进入辽宁路",
                    "沿辽宁路向北",
                    "左转进入长白路"
                ]
            },
            {
                "route_name": "地铁1号线",
                "duration": 20,
                "distance": 11000,
                "traffic_lights": 0,
                "congestion_prob": 0.0,
                "hazards": [],
                "cost": 3,
                "steps": [
                    "步行至桂林路站",
                    "乘坐地铁1号线（北环城路方向）",
                    "长春站下车步行5分钟"
                ]
            },
            {
                "route_name": "经人民大街",
                "duration": 22,
                "distance": 12000,
                "traffic_lights": 16,
                "congestion_prob": 0.55,
                "hazards": ["高峰拥堵"],
                "cost": 25,
                "steps": [
                    "桂林路向东",
                    "进入人民大街",
                    "沿人民大街向北",
                    "右转进入长白路"
                ]
            }
        ]
    },
    {
        "origin": "长春市朝阳区桂林路",
        "destination": "长春市绿园区站前路",
        "routes": [
            {
                "route_name": "经西安大路",
                "duration": 30,
                "distance": 18000,
                "traffic_lights": 20,
                "congestion_prob": 0.60,
                "hazards": ["高峰拥堵"],
                "cost": 38,
                "steps": [
                    "桂林路向西行驶",
                    "进入西安大路",
                    "沿西安大路向西",
                    "右转进入站前路"
                ]
            },
            {
                "route_name": "地铁2号线转1号线",
                "duration": 25,
                "distance": 16000,
                "traffic_lights": 0,
                "congestion_prob": 0.0,
                "hazards": [],
                "cost": 5,
                "steps": [
                    "步行至文化广场站",
                    "乘坐地铁2号线",
                    "换乘1号线",
                    "长春西站下车"
                ]
            },
            {
                "route_name": "经景阳大路（施工中）",
                "duration": 35,
                "distance": 20000,
                "traffic_lights": 18,
                "congestion_prob": 0.45,
                "hazards": ["部分路段施工", "绕行"],
                "cost": 42,
                "steps": [
                    "桂林路向西",
                    "进入景阳大路",
                    "沿景阳大路向西",
                    "左转进入站前路"
                ]
            }
        ]
    },
    {
        "origin": "长春市朝阳区红旗街",
        "destination": "长春市南关区净月大街",
        "routes": [
            {
                "route_name": "经卫星路（施工绕行）",
                "duration": 28,
                "distance": 17000,
                "traffic_lights": 14,
                "congestion_prob": 0.55,
                "hazards": ["施工绕行"],
                "cost": 35,
                "steps": [
                    "红旗街向南行驶",
                    "进入卫星路",
                    "沿卫星路向东",
                    "右转进入净月大街"
                ]
            },
            {
                "route_name": "地铁1号线",
                "duration": 22,
                "distance": 13000,
                "traffic_lights": 0,
                "congestion_prob": 0.0,
                "hazards": [],
                "cost": 3,
                "steps": [
                    "步行至红旗街站",
                    "乘坐地铁1号线（红嘴子方向）",
                    "净月潭公园站下车步行5分钟"
                ]
            },
            {
                "route_name": "经人民大街",
                "duration": 20,
                "distance": 12000,
                "traffic_lights": 15,
                "congestion_prob": 0.70,
                "hazards": ["早晚高峰拥堵"],
                "cost": 28,
                "steps": [
                    "红旗街向南",
                    "进入人民大街",
                    "沿人民大街向南",
                    "左转进入净月大街"
                ]
            }
        ]
    },
    {
        "origin": "长春市宽城区长白路",
        "destination": "长春市朝阳区红旗街",
        "routes": [
            {
                "route_name": "轻轨4号线",
                "duration": 18,
                "distance": 10000,
                "traffic_lights": 0,
                "congestion_prob": 0.0,
                "hazards": [],
                "cost": 4,
                "steps": [
                    "步行至长春站北",
                    "乘坐轻轨4号线",
                    "红旗街站下车"
                ]
            },
            {
                "route_name": "经辽宁路",
                "duration": 15,
                "distance": 8500,
                "traffic_lights": 10,
                "congestion_prob": 0.50,
                "hazards": ["高峰拥堵"],
                "cost": 20,
                "steps": [
                    "长白路向南",
                    "进入辽宁路",
                    "沿辽宁路向南",
                    "右转进入红旗街"
                ]
            },
            {
                "route_name": "经人民大街（拥堵路段）",
                "duration": 22,
                "distance": 12000,
                "traffic_lights": 18,
                "congestion_prob": 0.82,
                "hazards": ["高峰期拥堵", "延时风险高"],
                "cost": 30,
                "steps": [
                    "长白路向南",
                    "进入人民大街",
                    "沿人民大街向南",
                    "右转进入红旗街"
                ]
            }
        ]
    },
    {
        "origin": "长春市绿园区站前路",
        "destination": "长春市朝阳区桂林路",
        "routes": [
            {
                "route_name": "地铁2号线转1号线",
                "duration": 25,
                "distance": 16000,
                "traffic_lights": 0,
                "congestion_prob": 0.0,
                "hazards": [],
                "cost": 5,
                "steps": [
                    "步行至长春西站",
                    "乘坐地铁2号线",
                    "换乘1号线",
                    "桂林路站下车"
                ]
            },
            {
                "route_name": "经景阳大路（施工中）",
                "duration": 32,
                "distance": 20000,
                "traffic_lights": 18,
                "congestion_prob": 0.45,
                "hazards": ["部分路段施工"],
                "cost": 40,
                "steps": [
                    "站前路向东",
                    "进入景阳大路",
                    "沿景阳大路向东",
                    "右转进入桂林路"
                ]
            },
            {
                "route_name": "经西安大路",
                "duration": 28,
                "distance": 18000,
                "traffic_lights": 20,
                "congestion_prob": 0.60,
                "hazards": ["高峰拥堵"],
                "cost": 35,
                "steps": [
                    "站前路向东",
                    "进入西安大路",
                    "沿西安大路向东",
                    "左转进入桂林路"
                ]
            }
        ]
    },
    {
        "origin": "长春市朝阳区南湖大路",
        "destination": "长春市南关区净月大街",
        "routes": [
            {
                "route_name": "经卫星路",
                "duration": 18,
                "distance": 11000,
                "traffic_lights": 8,
                "congestion_prob": 0.20,
                "hazards": [],
                "cost": 22,
                "steps": [
                    "南湖大路向东行驶",
                    "进入卫星路",
                    "沿卫星路向东",
                    "右转进入净月大街"
                ]
            },
            {
                "route_name": "步行+公交",
                "duration": 15,
                "distance": 8000,
                "traffic_lights": 0,
                "congestion_prob": 0.0,
                "hazards": [],
                "cost": 2,
                "steps": [
                    "步行至南湖大路站",
                    "乘坐160路公交",
                    "净月大街站下车"
                ]
            },
            {
                "route_name": "环城高速（绕路远）",
                "duration": 40,
                "distance": 28000,
                "traffic_lights": 4,
                "congestion_prob": 0.10,
                "hazards": ["绕路远", "费用高"],
                "cost": 55,
                "steps": [
                    "南湖大路向东",
                    "进入环城高速",
                    "沿高速行驶",
                    "净月出口下高速"
                ]
            }
        ]
    },
    {
        "origin": "长春市朝阳区红旗街",
        "destination": "长春市绿园区站前路",
        "routes": [
            {
                "route_name": "经西安大路",
                "duration": 25,
                "distance": 15000,
                "traffic_lights": 16,
                "congestion_prob": 0.55,
                "hazards": ["高峰拥堵"],
                "cost": 32,
                "steps": [
                    "红旗街向西",
                    "进入西安大路",
                    "沿西安大路向西",
                    "右转进入站前路"
                ]
            },
            {
                "route_name": "地铁2号线",
                "duration": 20,
                "distance": 14000,
                "traffic_lights": 0,
                "congestion_prob": 0.0,
                "hazards": [],
                "cost": 4,
                "steps": [
                    "步行至文化广场站",
                    "乘坐地铁2号线",
                    "长春西站下车"
                ]
            },
            {
                "route_name": "经景阳大路（施工中）",
                "duration": 30,
                "distance": 18000,
                "traffic_lights": 14,
                "congestion_prob": 0.40,
                "hazards": ["部分路段施工"],
                "cost": 38,
                "steps": [
                    "红旗街向西",
                    "进入景阳大路",
                    "沿景阳大路向西",
                    "左转进入站前路"
                ]
            }
        ]
    },
    {
        "origin": "长春市宽城区长白路",
        "destination": "长春市绿园区站前路",
        "routes": [
            {
                "route_name": "地铁1号线",
                "duration": 15,
                "distance": 10000,
                "traffic_lights": 0,
                "congestion_prob": 0.0,
                "hazards": [],
                "cost": 4,
                "steps": [
                    "步行至长春站",
                    "乘坐地铁1号线",
                    "长春西站下车"
                ]
            },
            {
                "route_name": "经青年路",
                "duration": 20,
                "distance": 12000,
                "traffic_lights": 14,
                "congestion_prob": 0.45,
                "hazards": [],
                "cost": 25,
                "steps": [
                    "长白路向西",
                    "进入青年路",
                    "沿青年路向南",
                    "右转进入站前路"
                ]
            },
            {
                "route_name": "经北环城路（大车多）",
                "duration": 25,
                "distance": 15000,
                "traffic_lights": 10,
                "congestion_prob": 0.35,
                "hazards": ["大车多", "路况差"],
                "cost": 30,
                "steps": [
                    "长白路向西",
                    "进入北环城路",
                    "沿环城路向西",
                    "进入站前路"
                ]
            }
        ]
    },
    {
        "origin": "长春市二道区东环城路",
        "destination": "长春市朝阳区桂林路",
        "routes": [
            {
                "route_name": "经自由大路",
                "duration": 22,
                "distance": 14000,
                "traffic_lights": 16,
                "congestion_prob": 0.50,
                "hazards": ["高峰拥堵"],
                "cost": 28,
                "steps": [
                    "东环城路向西",
                    "进入自由大路",
                    "沿自由大路向西",
                    "右转进入桂林路"
                ]
            },
            {
                "route_name": "地铁2号线+步行",
                "duration": 20,
                "distance": 13000,
                "traffic_lights": 0,
                "congestion_prob": 0.0,
                "hazards": [],
                "cost": 4,
                "steps": [
                    "步行至东环城路站",
                    "乘坐地铁2号线",
                    "文化广场站下车步行8分钟"
                ]
            },
            {
                "route_name": "经吉林大路（拥堵严重）",
                "duration": 30,
                "distance": 16000,
                "traffic_lights": 20,
                "congestion_prob": 0.82,
                "hazards": ["高峰期拥堵", "延时风险高"],
                "cost": 35,
                "steps": [
                    "东环城路向西",
                    "进入吉林大路",
                    "沿吉林大路向西",
                    "左转进入桂林路"
                ]
            }
        ]
    },
]

MOCK_TRAFFIC = {
    "长春市南关区净月大街：长春市朝阳区桂林路": {
        "duration": 28,
        "traffic_level": "畅通",
        "congestion_delay": 0
    },
    "长春市南关区净月大街：长春市绿园区站前路": {
        "duration": 35,
        "traffic_level": "缓行",
        "congestion_delay": 5
    },
    "长春市南关区净月大街：长春市朝阳区红旗街": {
        "duration": 22,
        "traffic_level": "畅通",
        "congestion_delay": 2
    },
    "长春市朝阳区桂林路：长春市宽城区长白路": {
        "duration": 20,
        "traffic_level": "畅通",
        "congestion_delay": 0
    },
    "长春市朝阳区桂林路：长春市绿园区站前路": {
        "duration": 30,
        "traffic_level": "缓行",
        "congestion_delay": 5
    },
    "长春市朝阳区红旗街：长春市南关区净月大街": {
        "duration": 22,
        "traffic_level": "畅通",
        "congestion_delay": 2
    },
    "长春市宽城区长白路：长春市朝阳区红旗街": {
        "duration": 18,
        "traffic_level": "畅通",
        "congestion_delay": 0
    },
    "长春市绿园区站前路：长春市朝阳区桂林路": {
        "duration": 28,
        "traffic_level": "缓行",
        "congestion_delay": 3
    },
    "长春市朝阳区南湖大路：长春市南关区净月大街": {
        "duration": 18,
        "traffic_level": "畅通",
        "congestion_delay": 0
    },
    "长春市朝阳区红旗街：长春市绿园区站前路": {
        "duration": 25,
        "traffic_level": "缓行",
        "congestion_delay": 5
    },
    "长春市宽城区长白路：长春市绿园区站前路": {
        "duration": 15,
        "traffic_level": "畅通",
        "congestion_delay": 0
    },
    "长春市二道区东环城路：长春市朝阳区桂林路": {
        "duration": 22,
        "traffic_level": "畅通",
        "congestion_delay": 2
    },
}

BLACKLIST_KEYWORDS = ["黑车", "不安全", "施工封闭", "管制", "道路封闭"]
HAZARD_KEYWORDS = ["拥堵", "施工", "封闭", "管制", "黑车", "溢价", "延时"]


def _get_api_key(api_key: str = None) -> str:
    if api_key:
        return api_key
    return os.environ.get("AMAP_API_KEY", "")


def _find_mock_data(origin: str, destination: str) -> dict:
    origin_lower = origin.lower().replace(" ", "")
    dest_lower = destination.lower().replace(" ", "")
    for mock in MOCK_ROUTES:
        mock_origin = mock["origin"].lower().replace(" ", "")
        mock_dest = mock["destination"].lower().replace(" ", "")
        if (origin_lower in mock_origin or mock_origin in origin_lower) and \
           (dest_lower in mock_dest or mock_dest in dest_lower):
            return mock
    # 无匹配：返回第一条Mock数据并附加警告标记
    fallback = dict(MOCK_ROUTES[0])
    fallback["_no_match_warning"] = (
        f"未找到 {origin} → {destination} 的Mock路线数据，"
        f"返回默认路线（{MOCK_ROUTES[0]['origin']} → {MOCK_ROUTES[0]['destination']}）"
    )
    return fallback


def get_driving_route(origin: str, destination: str, api_key: str = None) -> dict:
    """
    获取驾车路线规划

    参数：
        origin: 起点地址（如"长春市南关区净月大街"）
        destination: 终点地址（如"长春市朝阳区桂林路"）
        api_key: 高德API密钥，默认从环境变量 AMAP_API_KEY 读取

    返回：
        {
            'routes': [
                {
                    'duration': int,   # 预计耗时（分钟）
                    'distance': int,   # 距离（米）
                    'traffic_lights': int,
                    'steps': [...]    # 导航步骤
                }
            ]
        }
    """
    key = _get_api_key(api_key)

    if not key:
        mock = _find_mock_data(origin, destination)
        return {
            "origin": origin,
            "destination": destination,
            "routes": mock["routes"],
            "_source": "mock"
        }

    try:
        import requests
    except ImportError:
        mock = _find_mock_data(origin, destination)
        return {
            "origin": origin,
            "destination": destination,
            "routes": mock["routes"],
            "_source": "mock",
            "_warning": "requests库未安装，使用模拟数据"
        }

    params = {
        "key": key,
        "origin": origin,
        "destination": destination,
        "extensions": "all",
        "strategy": "5"
    }

    try:
        resp = requests.get(
            f"{AMAP_BASE_URL}/direction/v2/driving",
            params=params,
            timeout=10
        )
        resp.raise_for_status()
        data = resp.json()

        if data.get("status") != "1":
            mock = _find_mock_data(origin, destination)
            return {
                "origin": origin,
                "destination": destination,
                "routes": mock["routes"],
                "_source": "mock",
                "_warning": f"API返回错误: {data.get('info', '未知错误')}"
            }

        route_data = data.get("route", {})
        paths = route_data.get("paths", [])

        routes = []
        for path in paths:
            routes.append({
                "duration": int(path.get("duration", 0) / 60),
                "distance": int(path.get("distance", 0)),
                "traffic_lights": int(path.get("traffic_lights", 0)),
                "cost": int(path.get("cost", 0)),
                "congestion_prob": 0.0,
                "hazards": [],
                "route_name": f"路线{len(routes) + 1}",
                "steps": [
                    step.get("instruction", "")
                    for step in path.get("steps", [])
                ]
            })

        return {
            "origin": origin,
            "destination": destination,
            "routes": routes,
            "_source": "amap"
        }

    except requests.exceptions.Timeout:
        mock = _find_mock_data(origin, destination)
        return {
            "origin": origin,
            "destination": destination,
            "routes": mock["routes"],
            "_source": "mock",
            "_warning": "高德API请求超时，使用模拟数据"
        }
    except requests.exceptions.ConnectionError:
        mock = _find_mock_data(origin, destination)
        return {
            "origin": origin,
            "destination": destination,
            "routes": mock["routes"],
            "_source": "mock",
            "_warning": "网络连接失败，使用模拟数据"
        }
    except Exception as e:
        mock = _find_mock_data(origin, destination)
        return {
            "origin": origin,
            "destination": destination,
            "routes": mock["routes"],
            "_source": "mock",
            "_warning": f"API调用异常: {str(e)}"
        }


def get_traffic_status(origins: str, destinations: str, api_key: str = None) -> dict:
    """
    获取实时路况信息

    参数：
        origins: 起点坐标（经纬度）
        destinations: 终点坐标
        api_key: 高德API密钥，默认从环境变量 AMAP_API_KEY 读取

    返回：
        {
            'duration': int,      # 考虑路况后的耗时（分钟）
            'traffic_level': str  # 拥堵级别
        }
    """
    key = _get_api_key(api_key)

    if not key:
        mock_key = f"{origins}：{destinations}"
        traffic = MOCK_TRAFFIC.get(mock_key)
        if traffic:
            return {"duration": traffic["duration"], "traffic_level": traffic["traffic_level"]}
        # 精确匹配失败，尝试模糊匹配（地址名包含关系）
        for mk, mv in MOCK_TRAFFIC.items():
            mk_parts = mk.split("：")
            if len(mk_parts) == 2:
                if ((origins in mk_parts[0] or mk_parts[0] in origins) and
                    (destinations in mk_parts[1] or mk_parts[1] in destinations)):
                    return {"duration": mv["duration"], "traffic_level": mv["traffic_level"]}
        return {"duration": 25, "traffic_level": "畅通"}

    try:
        import requests
    except ImportError:
        return {"duration": 25, "traffic_level": "畅通", "_source": "mock"}

    params = {
        "key": key,
        "origins": origins,
        "destinations": destinations,
        "type": "1"
    }

    try:
        resp = requests.get(
            f"{AMAP_BASE_URL}/traffic/status/matrix",
            params=params,
            timeout=10
        )
        resp.raise_for_status()
        data = resp.json()

        if data.get("status") != "1":
            return {"duration": 25, "traffic_level": "畅通", "_source": "mock"}

        results = data.get("data", {}).get("rows", [])
        if results and results[0].get("elements"):
            element = results[0]["elements"][0]
            duration = int(element.get("duration", 0) / 60)
            status = element.get("status", "0")
            level_map = {"0": "未知", "1": "畅通", "2": "缓行", "3": "拥堵", "4": "严重拥堵"}
            return {
                "duration": duration,
                "traffic_level": level_map.get(status, "未知"),
                "_source": "amap"
            }

        return {"duration": 25, "traffic_level": "畅通", "_source": "amap"}

    except Exception:
        return {"duration": 25, "traffic_level": "畅通", "_source": "mock"}


def filter_safe_routes(routes: list, traffic_data: dict = None) -> list:
    """
    过滤掉高风险路线

    排除条件（模拟判断逻辑）：
    - 拥堵概率 > 80% 的路线
    - 路线描述中包含"施工"、"封闭"、"管制"关键词的
    - 耗时超过最短路线2倍的方案
    - 费用溢价 > 20% 的网约车方案

    返回：安全路线列表
    """
    if not routes:
        return []

    safe = []
    excluded = []

    min_duration = min(r.get("duration", 999) for r in routes)
    min_cost = min(r.get("cost", 999) for r in routes) if any(r.get("cost") for r in routes) else 0

    for r in routes:
        exclude_reasons = []

        congestion = r.get("congestion_prob", 0)
        if congestion > 0.8:
            exclude_reasons.append(f"拥堵概率{congestion * 100:.0f}%")

        hazards = r.get("hazards", [])
        for h in hazards:
            for kw in HAZARD_KEYWORDS:
                if kw in str(h).lower():
                    exclude_reasons.append(f"存在{kw}风险: {h}")
                    break

        route_name = r.get("route_name", "")
        for kw in BLACKLIST_KEYWORDS:
            if kw in route_name:
                exclude_reasons.append(f"路线名称含黑车/不安全标记: {kw}")
                break

        duration = r.get("duration", 999)
        if min_duration > 0 and duration > min_duration * 2:
            exclude_reasons.append(f"耗时{duration}分钟，为最短路线{min_duration}分钟的{duration / min_duration:.1f}倍")

        cost = r.get("cost", 0)
        if min_cost > 0 and cost > min_cost * 1.2:
            exclude_reasons.append(f"费用{cost}元，溢价{(cost - min_cost) / min_cost * 100:.0f}%")

        if exclude_reasons:
            excluded.append({"route": r, "reasons": exclude_reasons})
        else:
            safe.append(r)

    for s in safe:
        s["_excluded_count"] = len(excluded)
        s["_excluded_reasons"] = [
            {"route_name": e["route"].get("route_name", "未知路线"), "reasons": e["reasons"]}
            for e in excluded
        ]

    safe.sort(key=lambda x: (x.get("duration", 999), x.get("cost", 999)))
    return safe


if __name__ == '__main__':
    import sys
    sys.stdout.reconfigure(encoding='utf-8')

    print("=== 测试 get_driving_route（无API Key，使用模拟数据）===")
    result = get_driving_route("长春市南关区净月大街", "长春市朝阳区桂林路")
    print(f"起点: {result['origin']}")
    print(f"终点: {result['destination']}")
    print(f"数据源: {result.get('_source', 'unknown')}")
    print(f"路线数量: {len(result['routes'])}")
    for r in result['routes']:
        print(f"  {r['route_name']}: {r['duration']}分钟, {r['congestion_prob'] * 100:.0f}%拥堵概率, {r['cost']}元")

    print("\n=== 测试 filter_safe_routes ===")
    safe_routes = filter_safe_routes(result['routes'])
    print(f"过滤后安全路线: {len(safe_routes)} 条")
    for r in safe_routes:
        excluded_count = r.get('_excluded_count', 0)
        print(f"  ✅ {r['route_name']}: {r['duration']}分钟, {r['cost']}元 (已排除 {excluded_count} 条高风险路线)")

    if safe_routes:
        print("\n已排除的路线:")
        for ex in safe_routes[0].get('_excluded_reasons', []):
            print(f"  ❌ {ex['route_name']}: {', '.join(ex['reasons'])}")

    print("\n=== 测试 get_traffic_status ===")
    traffic = get_traffic_status("长春市南关区净月大街", "长春市朝阳区桂林路")
    print(f"路况信息: 耗时{traffic['duration']}分钟, 级别: {traffic['traffic_level']}")

    print("\n=== 测试 query_intercity_routes ===")
    routes = query_intercity_routes("长春", "北京")
    for r in routes:
        print(f"  {r['plan_name']}: {r['total_duration']}分钟, {r['total_cost']}元, 舒适度{r['comfort_score']}")

    print("\n=== 测试 filter_economy_routes ===")
    economy = filter_economy_routes(routes)
    for r in economy:
        print(f"  ✅ {r['plan_name']}: {r['total_duration']}分钟, {r['total_cost']}元, 性价比{r['value_score']}")


INTERCITY_ROUTES = [
    {
        "origin": "长春", "destination": "北京",
        "plans": [
            {"plan_name": "高铁直达", "mode": "高铁", "line": "G400/G402", "duration": 310, "cost": 435, "comfort_score": 9, "transfer": 0, "pit_labels": ""},
            {"plan_name": "飞机直达", "mode": "飞机", "line": "CA1610", "duration": 130, "cost": 850, "comfort_score": 8, "transfer": 0, "pit_labels": "机场距市区远,需提前2小时到"},
            {"plan_name": "高铁转飞机", "mode": "高铁+飞机", "line": "G382→CA1234(沈阳转)", "duration": 280, "cost": 580, "comfort_score": 7, "transfer": 1, "pit_labels": "沈阳中转需3小时候机"},
            {"plan_name": "普快卧铺", "mode": "火车", "line": "Z62", "duration": 660, "cost": 261, "comfort_score": 5, "transfer": 0, "pit_labels": "耗时过长,卧铺卫生一般"},
            {"plan_name": "大巴直达", "mode": "大巴", "line": "长途客运", "duration": 720, "cost": 198, "comfort_score": 3, "transfer": 0, "pit_labels": "耗时长,舒适度差,安全风险"},
        ]
    },
    {
        "origin": "长春", "destination": "上海",
        "plans": [
            {"plan_name": "飞机直达", "mode": "飞机", "line": "MU5698", "duration": 160, "cost": 980, "comfort_score": 8, "transfer": 0, "pit_labels": "虹桥机场距市区1小时"},
            {"plan_name": "高铁直达", "mode": "高铁", "line": "G1212", "duration": 580, "cost": 765, "comfort_score": 9, "transfer": 0, "pit_labels": ""},
            {"plan_name": "高铁转飞机", "mode": "高铁+飞机", "line": "G1234→MU5100(大连转)", "duration": 350, "cost": 720, "comfort_score": 7, "transfer": 1, "pit_labels": "大连中转需4小时"},
            {"plan_name": "普快卧铺", "mode": "火车", "line": "K518", "duration": 1440, "cost": 430, "comfort_score": 4, "transfer": 0, "pit_labels": "耗时24小时,硬卧体验差"},
        ]
    },
    {
        "origin": "长春", "destination": "大连",
        "plans": [
            {"plan_name": "高铁直达", "mode": "高铁", "line": "G8002", "duration": 180, "cost": 219, "comfort_score": 9, "transfer": 0, "pit_labels": ""},
            {"plan_name": "大巴直达", "mode": "大巴", "line": "长途客运", "duration": 360, "cost": 120, "comfort_score": 3, "transfer": 0, "pit_labels": "舒适度差,安全风险"},
            {"plan_name": "普快火车", "mode": "火车", "line": "K7334", "duration": 420, "cost": 98, "comfort_score": 5, "transfer": 0, "pit_labels": "耗时较长"},
        ]
    },
    {
        "origin": "长春", "destination": "哈尔滨",
        "plans": [
            {"plan_name": "高铁直达", "mode": "高铁", "line": "G393", "duration": 110, "cost": 115, "comfort_score": 9, "transfer": 0, "pit_labels": ""},
            {"plan_name": "普快火车", "mode": "火车", "line": "K701", "duration": 180, "cost": 49, "comfort_score": 5, "transfer": 0, "pit_labels": "耗时较长"},
            {"plan_name": "大巴直达", "mode": "大巴", "line": "长途客运", "duration": 240, "cost": 85, "comfort_score": 3, "transfer": 0, "pit_labels": "冬季路面结冰风险"},
        ]
    },
    {
        "origin": "长春", "destination": "沈阳",
        "plans": [
            {"plan_name": "高铁直达", "mode": "高铁", "line": "G8038", "duration": 95, "cost": 155, "comfort_score": 9, "transfer": 0, "pit_labels": ""},
            {"plan_name": "普快火车", "mode": "火车", "line": "K7356", "duration": 200, "cost": 46, "comfort_score": 5, "transfer": 0, "pit_labels": "耗时较长"},
            {"plan_name": "大巴直达", "mode": "大巴", "line": "长途客运", "duration": 210, "cost": 75, "comfort_score": 3, "transfer": 0, "pit_labels": "舒适度差"},
        ]
    },
    {
        "origin": "长春", "destination": "广州",
        "plans": [
            {"plan_name": "飞机直达", "mode": "飞机", "line": "CZ6406", "duration": 220, "cost": 1350, "comfort_score": 8, "transfer": 0, "pit_labels": "白云机场距市区远"},
            {"plan_name": "高铁转飞机", "mode": "高铁+飞机", "line": "G400→CZ3100(北京转)", "duration": 420, "cost": 980, "comfort_score": 7, "transfer": 1, "pit_labels": "北京中转需4小时"},
            {"plan_name": "高铁直达", "mode": "高铁", "line": "G1290", "duration": 780, "cost": 895, "comfort_score": 9, "transfer": 0, "pit_labels": "耗时13小时"},
        ]
    },
    {
        "origin": "长春", "destination": "成都",
        "plans": [
            {"plan_name": "飞机直达", "mode": "飞机", "line": "3U8832", "duration": 200, "cost": 1180, "comfort_score": 8, "transfer": 0, "pit_labels": "天府机场距市区1.5小时"},
            {"plan_name": "高铁转飞机", "mode": "高铁+飞机", "line": "G382→CA4192(西安转)", "duration": 480, "cost": 860, "comfort_score": 7, "transfer": 1, "pit_labels": "西安中转需3小时"},
            {"plan_name": "高铁直达", "mode": "高铁", "line": "G1282", "duration": 840, "cost": 925, "comfort_score": 9, "transfer": 0, "pit_labels": "耗时14小时"},
        ]
    },
    {
        "origin": "长春", "destination": "青岛",
        "plans": [
            {"plan_name": "高铁直达", "mode": "高铁", "line": "G1206", "duration": 420, "cost": 465, "comfort_score": 9, "transfer": 0, "pit_labels": ""},
            {"plan_name": "飞机直达", "mode": "飞机", "line": "SC4756", "duration": 140, "cost": 780, "comfort_score": 8, "transfer": 0, "pit_labels": "流亭机场距市区远"},
            {"plan_name": "高铁转飞机", "mode": "高铁+飞机", "line": "G1234→SC4612(大连转)", "duration": 320, "cost": 620, "comfort_score": 7, "transfer": 1, "pit_labels": "大连中转需3小时"},
        ]
    },
    {
        "origin": "长春", "destination": "西安",
        "plans": [
            {"plan_name": "飞机直达", "mode": "飞机", "line": "MU2282", "duration": 180, "cost": 1050, "comfort_score": 8, "transfer": 0, "pit_labels": "咸阳机场距市区1小时"},
            {"plan_name": "高铁直达", "mode": "高铁", "line": "G1282", "duration": 660, "cost": 725, "comfort_score": 9, "transfer": 0, "pit_labels": "耗时11小时"},
            {"plan_name": "高铁转飞机", "mode": "高铁+飞机", "line": "G382→MU9966(郑州转)", "duration": 380, "cost": 780, "comfort_score": 7, "transfer": 1, "pit_labels": "郑州中转需2.5小时"},
        ]
    },
    {
        "origin": "长春", "destination": "三亚",
        "plans": [
            {"plan_name": "飞机直达", "mode": "飞机", "line": "CZ6407", "duration": 270, "cost": 1680, "comfort_score": 8, "transfer": 0, "pit_labels": "凤凰机场距市区40分钟"},
            {"plan_name": "高铁转飞机", "mode": "高铁+飞机", "line": "G400→HU7090(北京转)", "duration": 510, "cost": 1280, "comfort_score": 7, "transfer": 1, "pit_labels": "北京中转需3小时"},
            {"plan_name": "飞机转飞机", "mode": "飞机+飞机", "line": "CA1610→HU7090(北京转)", "duration": 420, "cost": 1450, "comfort_score": 6, "transfer": 1, "pit_labels": "两次安检,中转耗时"},
        ]
    },
    {
        "origin": "长春", "destination": "昆明",
        "plans": [
            {"plan_name": "飞机直达", "mode": "飞机", "line": "MU5720", "duration": 240, "cost": 1420, "comfort_score": 8, "transfer": 0, "pit_labels": "长水机场距市区1小时"},
            {"plan_name": "高铁转飞机", "mode": "高铁+飞机", "line": "G1290→MU5800(重庆转)", "duration": 540, "cost": 1080, "comfort_score": 7, "transfer": 1, "pit_labels": "重庆中转需3小时"},
        ]
    },
    {
        "origin": "长春", "destination": "厦门",
        "plans": [
            {"plan_name": "飞机直达", "mode": "飞机", "line": "MF8078", "duration": 200, "cost": 1250, "comfort_score": 8, "transfer": 0, "pit_labels": "高崎机场距市区30分钟"},
            {"plan_name": "高铁直达", "mode": "高铁", "line": "G1276", "duration": 780, "cost": 870, "comfort_score": 9, "transfer": 0, "pit_labels": "耗时13小时"},
            {"plan_name": "高铁转飞机", "mode": "高铁+飞机", "line": "G1212→MU5667(上海转)", "duration": 480, "cost": 980, "comfort_score": 7, "transfer": 1, "pit_labels": "上海中转需3小时"},
        ]
    },
]


def query_intercity_routes(origin: str, destination: str) -> list:
    origin_clean = origin.replace("市", "").replace("省", "").strip()
    dest_clean = destination.replace("市", "").replace("省", "").strip()

    for route in INTERCITY_ROUTES:
        if (origin_clean in route["origin"] or route["origin"] in origin_clean) and \
           (dest_clean in route["destination"] or route["destination"] in dest_clean):
            return route["plans"]

    return _gen_fallback_intercity(origin_clean, dest_clean)


def _gen_fallback_intercity(origin: str, destination: str) -> list:
    import hashlib
    import random
    seed_bytes = hashlib.md5((origin + destination).encode()).digest()
    seed = int.from_bytes(seed_bytes[:4], 'big')
    random.seed(seed)
    base_duration = random.randint(120, 600)
    base_cost = random.randint(200, 1200)
    return [
        {"plan_name": "高铁直达", "mode": "高铁", "line": f"G{random.randint(1000,9999)}", "duration": base_duration, "cost": base_cost, "comfort_score": 9, "transfer": 0, "pit_labels": ""},
        {"plan_name": "飞机直达", "mode": "飞机", "line": f"CA{random.randint(1000,9999)}", "duration": int(base_duration * 0.4), "cost": int(base_cost * 1.8), "comfort_score": 8, "transfer": 0, "pit_labels": "机场距市区远"},
        {"plan_name": "高铁转飞机", "mode": "高铁+飞机", "line": f"G{random.randint(1000,9999)}→CA{random.randint(1000,9999)}", "duration": int(base_duration * 0.6), "cost": int(base_cost * 1.3), "comfort_score": 7, "transfer": 1, "pit_labels": "需中转"},
    ]


def filter_economy_routes(plans: list, max_budget: int = None, min_comfort: int = 5) -> list:
    if not plans:
        return []

    scored = []
    for p in plans:
        comfort = p.get("comfort_score", 5)
        if comfort < min_comfort:
            continue

        cost = p.get("cost", 0)
        if max_budget and cost > max_budget:
            continue

        pits = p.get("pit_labels", "")
        pit_penalty = 0
        for kw in HAZARD_KEYWORDS + ["安全风险", "卫生差", "体验差", "结冰"]:
            if kw in pits:
                pit_penalty += 0.5

        if "大巴" in p.get("mode", "") and "安全风险" in pits:
            continue

        value_score = round((comfort * 10) / max(cost, 1) * 100 - pit_penalty * 10, 2)

        scored.append({
            **p,
            "total_duration": p["duration"],
            "total_cost": cost,
            "value_score": value_score,
        })

    scored.sort(key=lambda x: (-x["value_score"], x["total_cost"]))
    return scored


def optimize_city_order(home: str, cities: list, days_per_city: dict = None) -> list:
    if not cities:
        return []

    if len(cities) <= 1:
        return cities

    if len(cities) <= 8:
        return _optimize_brute_force(home, cities)
    return _optimize_nearest_neighbor(home, cities)


def _get_leg_cost(city_a: str, city_b: str) -> float:
    plans = query_intercity_routes(city_a, city_b)
    if not plans:
        return 9999
    best = min(plans, key=lambda p: p.get("cost", 9999))
    return best.get("cost", 9999)


def _optimize_brute_force(home: str, cities: list) -> list:
    from itertools import permutations

    best_order = cities
    best_cost = float('inf')

    for perm in permutations(cities):
        total = _get_leg_cost(home, perm[0])
        for i in range(len(perm) - 1):
            total += _get_leg_cost(perm[i], perm[i + 1])
        total += _get_leg_cost(perm[-1], home)

        if total < best_cost:
            best_cost = total
            best_order = list(perm)

    return best_order


def _optimize_nearest_neighbor(home: str, cities: list) -> list:
    remaining = list(cities)
    order = []
    current = home

    while remaining:
        nearest = min(remaining, key=lambda c: _get_leg_cost(current, c))
        order.append(nearest)
        remaining.remove(nearest)
        current = nearest

    return order


def plan_multi_city_itinerary(
    home: str,
    cities: list,
    depart_date: str = None,
    return_date: str = None,
    days_per_city: dict = None,
    max_budget: int = None,
    min_comfort: int = 5,
) -> dict:
    if days_per_city is None:
        days_per_city = {c: 2 for c in cities}

    optimal_order = optimize_city_order(home, cities, days_per_city)

    route = [home] + optimal_order + [home]
    legs = []
    total_cost = 0
    total_travel_minutes = 0

    for i in range(len(route) - 1):
        origin = route[i]
        destination = route[i + 1]

        plans = query_intercity_routes(origin, destination)
        economy = filter_economy_routes(plans, max_budget=None, min_comfort=min_comfort)

        if economy:
            best = economy[0]
        elif plans:
            best = {**plans[0], "total_duration": plans[0]["duration"], "total_cost": plans[0]["cost"], "value_score": 0}
        else:
            best = {"plan_name": "未知方案", "mode": "未知", "line": "", "duration": 0, "cost": 0, "comfort_score": 0, "transfer": 0, "pit_labels": "无可用方案", "total_duration": 0, "total_cost": 0, "value_score": 0}

        leg = {
            "from": origin,
            "to": destination,
            "best_plan": best,
            "all_economy_plans": economy[:3],
        }
        legs.append(leg)
        total_cost += best.get("total_cost", 0)
        total_travel_minutes += best.get("total_duration", 0)

    itinerary = _build_day_by_day(legs, optimal_order, days_per_city, depart_date)

    if max_budget and total_cost > max_budget:
        legs, total_cost, total_travel_minutes = _budget_optimize(legs, max_budget, min_comfort)
        itinerary = _build_day_by_day(legs, optimal_order, days_per_city, depart_date)

    return {
        "home": home,
        "cities": optimal_order,
        "days_per_city": days_per_city,
        "depart_date": depart_date,
        "return_date": return_date,
        "legs": legs,
        "itinerary": itinerary,
        "total_cost": total_cost,
        "total_travel_minutes": total_travel_minutes,
        "total_days": sum(days_per_city.get(c, 2) for c in optimal_order) + len(legs),
    }


def _budget_optimize(legs: list, max_budget: int, min_comfort: int) -> tuple:
    total_cost = sum(leg["best_plan"].get("total_cost", 0) for leg in legs)
    if total_cost <= max_budget:
        return legs, total_cost, sum(leg["best_plan"].get("total_duration", 0) for leg in legs)

    for leg in legs:
        if total_cost <= max_budget:
            break
        alternatives = leg.get("all_economy_plans", [])
        for alt in alternatives[1:]:
            if alt.get("total_cost", 0) < leg["best_plan"].get("total_cost", 0):
                leg["best_plan"] = alt
                total_cost = sum(l["best_plan"].get("total_cost", 0) for l in legs)
                if total_cost <= max_budget:
                    break

    total_travel = sum(leg["best_plan"].get("total_duration", 0) for leg in legs)
    return legs, total_cost, total_travel


def _build_day_by_day(legs: list, cities: list, days_per_city: dict, depart_date: str) -> list:
    from datetime import datetime, timedelta

    try:
        current_date = datetime.strptime(depart_date, "%Y-%m-%d") if depart_date else datetime.now()
    except (ValueError, TypeError):
        current_date = datetime.now()

    itinerary = []
    day_num = 1

    for i, leg in enumerate(legs):
        best = leg["best_plan"]
        duration_h = best.get("total_duration", 0) // 60
        duration_m = best.get("total_duration", 0) % 60

        travel_entry = {
            "day": day_num,
            "date": current_date.strftime("%m月%d日"),
            "type": "travel",
            "from": leg["from"],
            "to": leg["to"],
            "plan": best.get("plan_name", ""),
            "mode": best.get("mode", ""),
            "duration": f"{duration_h}h{duration_m}m" if duration_h > 0 else f"{duration_m}m",
            "cost": best.get("total_cost", 0),
            "comfort": best.get("comfort_score", 0),
            "pit_labels": best.get("pit_labels", ""),
        }
        itinerary.append(travel_entry)

        day_num += 1

        if i < len(cities):
            city = cities[i]
            stay_days = days_per_city.get(city, 2)
            current_date += timedelta(days=1)

            stay_entry = {
                "day": day_num,
                "date": current_date.strftime("%m月%d日"),
                "type": "stay",
                "city": city,
                "days": stay_days,
                "date_range": f"{current_date.strftime('%m月%d日')} - {(current_date + timedelta(days=stay_days - 1)).strftime('%m月%d日')}",
            }
            itinerary.append(stay_entry)
            day_num += stay_days
            current_date += timedelta(days=stay_days)
        else:
            current_date += timedelta(days=1)

    return itinerary
