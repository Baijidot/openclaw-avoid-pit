---
name: travel-avoid-pit
version: 3.1.0
description: 出行避坑反向规划助手——聚焦美团打车/周边游核心场景，市内避坑+跨城省钱+多城市行程一站式规划，输入往返时间和城市自动搞定
author: avoid-pit-team
categories: [本地生活, 出行, 美团核心业务, 美团打车, 周边游, 反向决策, 行程规划]
triggers:
  - "帮我规划.*避坑.*路线|出行"
  - "从.*到.*避开所有坑"
  - "怎么去.*安全.*不堵"
  - "避坑出行.*路线"
  - "帮我找.*安全.*交通|地铁|公交|打车"
  - "从.*到.*怎么走.*省钱|实惠|便宜"
  - ".*到.*高铁|飞机|大巴"
  - "帮我找.*最划算.*出行"
  - ".*出行.*性价比"
  - "帮我规划.*行程|旅游|旅行"
  - "去.*玩.*天|几天"
  - "多城市.*行程|路线"
  - "从.*出发.*去.*和.*"
  - "美团.*打车.*避坑|安全"
  - "周边游.*避坑|安全|靠谱"
  - "打车.*不踩坑|不绕路"
---

## Workflow
```yaml
workflow:
  steps:
    - id: detect_travel_type
      action: classify
      description: |
        判断出行类型：
        - 多城市行程：包含多个城市+天数/日期 → multi_city_flow
        - 跨城大交通：单个城市对 → intercity_flow
        - 市内出行：本地地址 → local_flow

    - id: multi_city_flow
      condition: 多城市行程
      steps:
        - id: optimize_order
          tool: optimize_city_order
          description: 优化城市访问顺序（暴力搜索≤8城，贪心>8城）
        - id: plan_itinerary
          tool: plan_multi_city_itinerary
          description: 生成完整行程（路线+交通+日期+费用）
        - id: format_trip
          tool: format_trip_output
          description: 格式化多城市行程输出（逐日行程+费用明细）

    - id: intercity_flow
      condition: 跨城大交通
      steps:
        - id: query_intercity
          tool: query_intercity_routes
          description: 查询跨城出行方案（高铁/飞机/大巴/组合）
        - id: filter_economy
          tool: filter_economy_routes
          description: 按性价比+舒适度+避坑筛选最实惠方案
        - id: format_intercity
          tool: format_intercity_output
          description: 格式化大交通方案输出

    - id: local_flow
      condition: 市内出行
      steps:
        - id: resolve_coordinates
          tool: resolve_address
          description: 将地址解析为经纬度坐标
        - id: get_driving_route
          tool: get_driving_route
          description: 获取多套市内路线方案
        - id: get_traffic_status
          tool: get_traffic_status
          description: 获取实时路况
        - id: filter_routes
          action: filter
          condition: 排除拥堵>80%、施工封闭、黑车高频、溢价>20%
          description: 过滤高风险路线
        - id: format_output
          tool: format_travel_output
          description: 格式化市内出行输出
```

## Tool Definitions
```yaml
tools:
  - name: resolve_address
    module: skills.travel_avoid_pit.main
    function: resolve_address
    description: 将地址文本解析为经纬度坐标
    params:
      - name: address
        type: string
        required: true
        description: 地址文本（如"长春市南关区净月大街"）

  - name: get_driving_route
    module: skills.travel_avoid_pit.amap_tools
    function: get_driving_route
    description: 获取驾车路线规划（无API Key时自动降级为Mock数据）
    params:
      - name: origin
        type: string
        required: true
      - name: destination
        type: string
        required: true
      - name: api_key
        type: string
        required: false

  - name: get_traffic_status
    module: skills.travel_avoid_pit.amap_tools
    function: get_traffic_status
    description: 获取实时路况（无API Key时自动降级为Mock数据）
    params:
      - name: origins
        type: string
        required: true
      - name: destinations
        type: string
        required: true
      - name: api_key
        type: string
        required: false

  - name: filter_safe_routes
    module: skills.travel_avoid_pit.amap_tools
    function: filter_safe_routes
    description: 过滤高风险市内路线
    params:
      - name: routes
        type: list
        required: true
      - name: traffic_data
        type: dict
        required: true

  - name: query_travel_routes
    module: skills.travel_avoid_pit.main
    function: query_travel_routes
    description: 一站式市内出行查询（解析地址+获取路线+路况+过滤），输入起点终点即可得到安全路线
    params:
      - name: origin
        type: string
        required: true
        description: 起点地址
      - name: destination
        type: string
        required: true
        description: 终点地址
      - name: api_key
        type: string
        required: false
      - name: database_path
        type: string
        required: false

  - name: format_travel_output
    module: skills.travel_avoid_pit.main
    function: format_travel_output
    description: 将市内出行避坑结果格式化为Markdown输出
    params:
      - name: result
        type: dict
        required: true
        description: query_travel_routes 的返回值

  - name: query_intercity_routes
    module: skills.travel_avoid_pit.amap_tools
    function: query_intercity_routes
    description: 查询跨城大交通方案（高铁/飞机/大巴/组合换乘）
    params:
      - name: origin
        type: string
        required: true
        description: 出发城市（如"长春"）
      - name: destination
        type: string
        required: true
        description: 目的城市（如"北京"）

  - name: filter_economy_routes
    module: skills.travel_avoid_pit.amap_tools
    function: filter_economy_routes
    description: 按性价比+舒适度+避坑筛选最实惠方案（排除安全风险、舒适度<5、超预算方案）
    params:
      - name: plans
        type: list
        required: true
        description: 大交通方案列表
      - name: max_budget
        type: integer
        required: false
        description: 预算上限（元）
      - name: min_comfort
        type: integer
        required: false
        default: 5
        description: 最低舒适度（1-10）

  - name: query_intercity_travel
    module: skills.travel_avoid_pit.main
    function: query_intercity_travel
    description: 一站式跨城出行查询（查询+筛选+排除），输入出发地目的地即可
    params:
      - name: origin
        type: string
        required: true
      - name: destination
        type: string
        required: true
      - name: max_budget
        type: integer
        required: false
      - name: min_comfort
        type: integer
        required: false
        default: 5

  - name: format_intercity_output
    module: skills.travel_avoid_pit.main
    function: format_intercity_output
    description: 将大交通方案格式化为Markdown输出（含排除原因+性价比排序+最佳推荐）
    params:
      - name: result
        type: dict
        required: true

  - name: optimize_city_order
    module: skills.travel_avoid_pit.amap_tools
    function: optimize_city_order
    description: 优化多城市访问顺序（暴力搜索≤8城，贪心>8城），最小化总交通费
    params:
      - name: home
        type: string
        required: true
        description: 出发城市
      - name: cities
        type: list
        required: true
        description: 要去的城市列表
      - name: days_per_city
        type: dict
        required: false
        description: 每个城市停留天数

  - name: plan_multi_city_itinerary
    module: skills.travel_avoid_pit.amap_tools
    function: plan_multi_city_itinerary
    description: 一站式多城市行程规划（优化路线+选交通+排日期+算费用），输入出发地+城市+天数即可
    params:
      - name: home
        type: string
        required: true
        description: 出发城市
      - name: cities
        type: list
        required: true
        description: 要去的城市列表
      - name: depart_date
        type: string
        required: false
        description: 出发日期（如2026-07-01）
      - name: return_date
        type: string
        required: false
        description: 返回日期
      - name: days_per_city
        type: dict
        required: false
        description: 每个城市停留天数，如{"北京":3,"西安":2}
      - name: max_budget
        type: integer
        required: false
        description: 总预算上限（元）
      - name: min_comfort
        type: integer
        required: false
        default: 5
        description: 最低舒适度（1-10）

  - name: plan_trip
    module: skills.travel_avoid_pit.main
    function: plan_trip
    description: 多城市行程规划入口函数（封装plan_multi_city_itinerary）
    params:
      - name: home
        type: string
        required: true
      - name: cities
        type: list
        required: true
      - name: depart_date
        type: string
        required: false
      - name: return_date
        type: string
        required: false
      - name: days_per_city
        type: dict
        required: false
      - name: max_budget
        type: integer
        required: false
      - name: min_comfort
        type: integer
        required: false
        default: 5

  - name: format_trip_output
    module: skills.travel_avoid_pit.main
    function: format_trip_output
    description: 将多城市行程格式化为Markdown输出（逐日行程+交通日+游玩日+费用明细）
    params:
      - name: result
        type: dict
        required: true

  - name: predict_risk_trend
    module: skills.risk_calculator
    function: predict_risk_trend
    description: 预测商户风险趋势（6个月前瞻）
    params:
      - name: merchant_id
        type: integer
        required: true
      - name: database_path
        type: string
        required: false
      - name: months_ahead
        type: integer
        required: false
        default: 6
      - name: reference_date
        type: string
        required: false
        description: 参考日期（格式YYYY-MM-DD），用于确定性预测
```

## Mock Data Fallback
```yaml
mock_data:
  description: 无API Key时自动降级为本地Mock数据
  coverage:
    local_routes:
      - 12条长春主要路线对
      - 每条路线3套方案
      - 12条路线对的Mock路况数据
    intercity_routes:
      - 12条热门跨城线路（长春→北京/上海/广州/成都/三亚等）
      - 每条线路2-5种方案（高铁直达/飞机直达/高铁转飞机/普快/大巴）
      - 含舒适度评分、坑点标签、性价比计算
  note: Mock数据足以支撑完整演示
```

## Output Format
```yaml
output:
  local_travel:
    type: structured
    fields:
      - name: safe_routes
        description: 安全路线列表
      - name: excluded_routes
        description: 已排除路线及原因
  intercity_travel:
    type: structured
    fields:
      - name: economy_plans
        description: 经济实惠方案（按性价比排序）
      - name: excluded_plans
        description: 已排除方案及原因
      - name: best_recommendation
        description: 最佳推荐方案
  multi_city_trip:
    type: structured
    fields:
      - name: cities
        description: 优化后的城市访问顺序
      - name: legs
        description: 各段交通方案（含最佳+备选）
      - name: itinerary
        description: 逐日行程（交通日+游玩日）
      - name: total_cost
        description: 总交通费用
      - name: total_days
        description: 总行程天数
```

## Examples
```yaml
examples:
  - input: "从长春到北京怎么走最省钱最舒服"
    output: |
      🚄✈️ 长春 → 北京 省钱舒适出行方案

      ❌ 已排除 2 个不推荐方案：
      - ~~大巴直达~~（舒适度仅3分 + 存在安全风险）
      - ~~普快卧铺~~（舒适度仅5分）

      ✅ 最实惠最舒服的方案（按性价比排序）：
      | 方案 | 交通方式 | 耗时 | 费用 | 舒适度 | 性价比 | 注意事项 |
      | 高铁直达 | 高铁 | 5h10m | 435元 | ⭐⭐⭐⭐⭐⭐⭐⭐⭐ | 20.69 | 无 |
      | 高铁转飞机 | 高铁+飞机 | 4h40m | 580元 | ⭐⭐⭐⭐⭐⭐⭐ | 12.07 | 沈阳中转需3小时候机 |

      💡 最佳推荐：高铁直达 — 高铁，435元，舒适度9/10，性价比20.69

  - input: "从长春财经学院到桂林路怎么走安全不堵"
    output: |
      🚗 已为您备好出行避坑方案
      从长春财经学院出发，已避开：
      • 解放大路早高峰拥堵（拥堵概率85%）
      ✅ 推荐方案：地铁1号线直达，全程约25分钟，无堵车风险

  - input: "长春到三亚，预算1500"
    output: |
      🚄✈️ 长春 → 三亚 省钱舒适出行方案

      ❌ 已排除 1 个不推荐方案：
      - ~~飞机转飞机~~（超出预算(1450>1500) + 两次安检,中转耗时）

      ✅ 最实惠最舒服的方案（按性价比排序）：
      | 高铁转飞机 | 高铁+飞机 | 8h30m | 1280元 | ⭐⭐⭐⭐⭐⭐⭐ | 5.47 | 北京中转需3小时 |

      💡 最佳推荐：高铁转飞机 — 高铁+飞机，1280元，舒适度7/10，性价比5.47

  - input: "7月1号从长春出发去北京西安成都，北京待3天西安2天成都3天，预算5000"
    output: |
      🗺️ 长春出发 · 北京 → 成都 → 西安 · 返回长春

      📅 出发日期：2026-07-01
      ⏱️ 总行程：12天（含交通日）
      💰 总交通费：1811元 | 总交通时间：25h59m

      ---
      📋 逐日行程：

      🚀 Day 1 · 07月01日 — 交通日
        长春 → 北京
        ✅ 高铁直达（高铁）· 5h10m · 435元 · 舒适度⭐⭐⭐⭐⭐⭐⭐⭐⭐

      🏨 Day 1+ · 07月02日 - 07月04日 — 北京游玩
        停留 3 天

      🚀 Day 4 · 07月05日 — 交通日
        北京 → 成都
        ✅ 高铁直达（高铁）· 9h6m · 538元 · 舒适度⭐⭐⭐⭐⭐⭐⭐⭐⭐

      🏨 Day 4+ · 07月06日 - 07月08日 — 成都游玩
        停留 3 天

      🚀 Day 7 · 07月09日 — 交通日
        成都 → 西安
        ✅ 高铁直达（高铁）· 4h20m · 391元 · 舒适度⭐⭐⭐⭐⭐⭐⭐⭐⭐

      🏨 Day 7+ · 07月10日 - 07月11日 — 西安游玩
        停留 2 天

      🚀 Day 9 · 07月12日 — 交通日
        西安 → 长春
        ✅ 高铁直达（高铁）· 7h23m · 447元 · 舒适度⭐⭐⭐⭐⭐⭐⭐⭐⭐

      💰 交通总费用：1811元

      💬 想调整行程？回复「加1天北京」「预算3000元」「跳过成都」即可重新规划。
```
