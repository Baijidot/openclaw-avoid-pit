---
name: hotel-avoid-pit
version: 1.0.0
description: 酒店住宿避坑反向筛选助手——帮用户避开预订后涨价、图片与实际不符、卫生差、退改困难的酒店，聚焦美团酒店核心业务场景
author: avoid-pit-team
categories: [本地生活, 酒店, 美团核心业务, 反向决策]
triggers:
  - "帮我找.*安全.*酒店|住宿|民宿"
  - "附近.*无坑.*酒店|民宿|快捷|商务"
  - "帮我避开.*涨价|不符|退改.*酒店"
  - "找.*安全.*住宿|酒店|民宿"
  - ".*酒店.*避坑"
  - "美团.*酒店.*靠谱"
  - "预订.*酒店.*不踩坑"
---

## Workflow
```yaml
workflow:
  steps:
    - id: load_user_blacklist
      tool: load_memory
      params:
        key: "user_reported_pit_shops"
      description: 从OpenClaw本地记忆库读取用户历史反馈的踩坑黑名单

    - id: query_hotels
      tool: query_hotels_db
      description: 根据位置、价格、酒店类型查询候选酒店

    - id: calculate_risks
      tool: calculate_risk_score
      description: 计算每家酒店的风险评分（含美团专属因子：刷单嫌疑/预订后涨价/图片与实际不符/退改困难/团购券限制）

    - id: filter_and_format
      action: filter
      condition: risk_score >= 0.6 排除，0.3 <= risk_score < 0.6 标为黄色提示，risk_score < 0.3 标为绿色安全
      description: 按风险等级过滤并格式化输出

    - id: save_to_memory
      tool: save_memory
      params:
        key: "user_reported_pit_shops"
      description: 将用户反馈的踩坑酒店存入本地记忆
```

## Tool Definitions
```yaml
tools:
  - name: load_memory
    type: native
    description: OpenClaw Memory API — 读取用户历史踩坑黑名单
    params:
      - name: key
        type: string
        required: true
        description: 记忆键名

  - name: save_memory
    type: native
    description: OpenClaw Memory API — 持久化用户反馈的踩坑信息
    params:
      - name: key
        type: string
        required: true
        description: 记忆键名
      - name: value
        type: string
        required: true
        description: 要写入的值

  - name: query_hotels_db
    module: skills.hotel_avoid_pit.main
    function: query_hotels_db
    description: 查询酒店数据库（按位置/价格/类型筛选）
    params:
      - name: location
        type: string
        required: false
        description: 位置关键词
      - name: max_price
        type: integer
        required: false
        description: 最高价格
      - name: hotel_type
        type: string
        required: false
        description: 酒店类型（快捷/商务/民宿）
      - name: database_path
        type: string
        required: false

  - name: calculate_risk_score
    module: skills.risk_calculator
    function: calculate_risk_score
    description: 计算单个商户的风险评分（确定性函数，含美团酒店专属因子）
    params:
      - name: merchant_id
        type: integer
        required: true
        description: 商户ID
      - name: database_path
        type: string
        required: false
        description: SQLite数据库文件路径
      - name: user_sensitivity
        type: float
        required: false
        default: 1.0
        description: 用户风险敏感度
      - name: user_avoid_tags
        type: list
        required: false
        default: []
        description: 用户规避标签列表
      - name: reference_date
        type: string
        required: false
        description: 参考日期（格式YYYY-MM-DD），用于确定性评分

  - name: batch_calculate_hotel_risks
    module: skills.hotel_avoid_pit.main
    function: batch_calculate_hotel_risks
    description: 批量计算酒店风险评分，遍历酒店列表逐一调用 calculate_risk_score
    params:
      - name: merchants
        type: list
        required: true
        description: 酒店商户列表
      - name: database_path
        type: string
        required: false
        description: SQLite数据库文件路径

  - name: query_hotel_avoid_pit
    module: skills.hotel_avoid_pit.main
    function: query_hotel_avoid_pit
    description: 一站式酒店避坑查询（查询+风险评分+过滤+格式化）
    params:
      - name: location
        type: string
        required: false
      - name: max_price
        type: integer
        required: false
      - name: hotel_type
        type: string
        required: false
      - name: database_path
        type: string
        required: false

  - name: format_hotel_output
    module: skills.hotel_avoid_pit.main
    function: format_hotel_output
    description: 将酒店避坑结果格式化为Markdown输出
    params:
      - name: result
        type: dict
        required: true
```

## Mock Data Fallback
```yaml
mock_data:
  description: 无API Key时自动降级为本地Mock数据
  hotel_data:
    - 30家酒店（快捷10+商务10+民宿10）
    - 含美团专属字段：刷单嫌疑评分、团购折扣、配送问题率
    - 含酒店特有坑点：预订后涨价、图片与实际不符、退改困难
```

## Output Format
```yaml
output:
  hotel_avoid_pit:
    type: structured
    fields:
      - name: safe_hotels
        description: 安全酒店列表（风险分<0.3）
      - name: excluded_hotels
        description: 已排除高风险酒店及原因
      - name: warning_hotels
        description: 需关注酒店（0.3-0.6）
      - name: meituan_insights
        description: 美团平台专属洞察（团购折扣/刷单嫌疑/预订后涨价标记）
```

## Examples
```yaml
examples:
  - input: "帮我找桂林路附近安全的酒店，预算300以内"
    output: |
      🏨 已为您排除2家高风险酒店，找到5家绿色安全酒店：

      ❌ 已排除的高风险酒店：
      | 酒店名 | 人均 | 排除原因 | 风险分 |
      | :--- | :--- | :--- | :--- |
      | 速8酒店（桂林路店） | 150元 | 美团平台标记: 预订后涨价；卫生差 | 0.65 |
      | 99旅馆（桂林路店） | 120元 | 刷单嫌疑评分 25%，评价可信度存疑 | 0.52 |

      ✅ 绿色安全酒店（可放心选择）：
      | 酒店名 | 评分 | 人均 | 安全原因 | 风险分 |
      | :--- | :--- | :--- | :--- | :--- |
      | 全季酒店（桂林路店） | 4.5 | 280元 | 无任何违规记录 美团团购85% | 0.0111 |
      | 汉庭酒店（桂林路店） | 4.2 | 180元 | 历史违规已完成整改 | 0.0823 |

      💬 想调整条件？回复「红旗街附近」「商务酒店」即可重新筛选。

  - input: "美团上订民宿不踩坑的有哪些"
    output: |
      🏨 已为您排除1家高风险民宿，找到4家绿色安全民宿：

      ❌ 已排除的高风险民宿：
      | 酒店名 | 人均 | 排除原因 | 风险分 |
      | :--- | :--- | :--- | :--- |
      | 隐居民宿（红旗街店） | 200元 | 美团平台标记: 图片与实际不符；退改困难 | 0.58 |

      ✅ 绿色安全民宿（可放心选择）：
      | 酒店名 | 评分 | 人均 | 安全原因 | 风险分 |
      | :--- | :--- | :--- | :--- | :--- |
      | 花筑民宿（净月大街店） | 4.6 | 280元 | 无任何违规记录 美团团购80% | 0.0089 |
```
