---
name: food-avoid-pit
version: 2.0.0
description: 餐饮避坑反向筛选助手——聚焦美团外卖/到店核心场景，通过"劣迹指纹"风险评分模型+美团专属因子（刷单嫌疑/团购券陷阱/配送问题），帮用户排除有食品安全红线、高差评率、隐性消费等坑点的餐饮门店
author: avoid-pit-team
categories: [本地生活, 餐饮, 美团核心业务, 外卖, 到店, 反向决策]
triggers:
  - "帮我找.*安全的.*火锅|川菜|日料|烧烤|东北菜|饺子"
  - "帮我避开所有坑.*火锅|川菜|日料|烤肉|饺子"
  - "附近.*人均.*以内.*安全.*餐厅"
  - "找.*无坑.*餐厅|火锅|川菜|日料|烧烤"
  - "帮我筛选.*安全.*餐饮|吃饭|火锅|川菜"
  - "美团.*外卖.*避坑|安全|靠谱"
  - "外卖.*不踩坑|不翻车"
  - "团购.*券.*坑|限制"
  - "到店.*吃.*避坑|安全"
---

## Workflow
```yaml
workflow:
  steps:
    - id: query_merchants
      tool: query_merchants_db
      description: 根据用户输入的位置、人均、品类，查询SQLite数据库获取候选门店列表
      
    - id: calculate_risks
      tool: batch_calculate_risks
      description: 遍历候选门店，调用风险评分函数，计算每个门店的风险总分及等级
      
    - id: filter_and_format
      action: filter
      condition: risk_score >= 0.6 排除，0.3 <= risk_score < 0.6 标为黄色提示，risk_score < 0.3 标为绿色安全
      description: 按风险等级过滤并格式化输出
      
    - id: pre_calculate_travel
      subagent: travel_avoid_pit
      trigger: after_filter_results
      async: true
      description: 并行预计算从用户常用地址到目的地的避坑出行路线
      params:
        destination: "从用户输入解析的目的地区域"
        
    - id: pre_calculate_entertainment
      subagent: entertainment_avoid_pit
      trigger: after_filter_results
      async: true
      description: 并行预查询目的地周边安全娱乐场所
      params:
        area: "从用户输入解析的目的地区域"
```

## Tool Definitions
```yaml
tools:
  - name: query_merchants_db
    module: skills.food_avoid_pit.main
    function: query_merchants_db
    description: 查询符合条件的餐饮商户
    params:
      - name: location
        type: string
        required: false
        description: 位置关键词（如"桂林路"）
      - name: max_price
        type: integer
        required: false
        description: 人均价格上限
      - name: category
        type: string
        required: false
        description: 餐饮品类（如"火锅"、"川菜"）
      - name: database_path
        type: string
        required: false
        description: SQLite数据库文件路径

  - name: batch_calculate_risks
    module: skills.food_avoid_pit.main
    function: batch_calculate_risks
    description: 批量计算商户风险评分，遍历候选列表逐一调用 calculate_risk_score
    params:
      - name: merchants
        type: list
        required: true
        description: 商户列表（每个元素为 dict）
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
      - name: database_path
        type: string
        required: false
        description: SQLite数据库文件路径

  - name: calculate_risk_score
    module: skills.risk_calculator
    function: calculate_risk_score
    description: 计算单个商户的风险评分（确定性函数，非LLM推理）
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
        description: 用户风险敏感度（0.5=冒险型, 1.0=标准, 1.5=保守型）
      - name: user_avoid_tags
        type: list
        required: false
        default: []
        description: 用户规避标签列表
      - name: reference_date
        type: string
        required: false
        description: 参考日期（格式YYYY-MM-DD），用于确定性评分。不传则使用当前日期。

  - name: predict_risk_trend
    module: skills.risk_calculator
    function: predict_risk_trend
    description: 预测商户风险趋势（6个月前瞻），从静态评分升级为动态预警
    params:
      - name: merchant_id
        type: integer
        required: true
        description: 商户ID
      - name: database_path
        type: string
        required: false
        description: SQLite数据库文件路径
      - name: months_ahead
        type: integer
        required: false
        default: 6
        description: 预测窗口（月数）
      - name: reference_date
        type: string
        required: false
        description: 参考日期（格式YYYY-MM-DD），用于确定性预测。不传则使用当前日期。
```

## Output Format
```yaml
output:
  type: structured
  fields:
    - name: excluded_count
      description: 已排除的高风险门店数量
    - name: safe_merchants
      description: 绿色安全门店列表（risk_score < 0.3）
    - name: warning_merchants
      description: 黄色提示门店列表（0.3 <= risk_score < 0.6）
    - name: excluded_merchants
      description: 已排除的高风险门店列表（risk_score >= 0.6），含排除原因
    - name: meituan_insights
      description: 美团平台专属洞察（刷单嫌疑/团购券限制/配送问题率/隐性消费标记）
  subagent_results:
    - subagent: travel_avoid_pit
      async: true
      description: 出行避坑路线方案
    - subagent: entertainment_avoid_pit
      async: true
      description: 周边安全娱乐场所
```

## Examples
```yaml
examples:
  - input: "帮我找桂林路人均80以内安全的火锅"
    output: |
      🍲 已为您排除2家高风险门店，找到2家绿色安全火锅店：
      ✅ 张记老火锅（桂林路总店）| 72元 | 🟢 绿色安全
      ✅ 东北人家饺子馆（桂林路店）| 38元 | 🟢 绿色安全
      ❌ 鲜の道日料 | 128元 | 🔴 红线违规未整改 → 已排除
      ❌ 天府之国 | 95元 | 🔴 严重违规未整改 → 已排除
      
      🔄 管家正在为您规划到店避坑路线及周边安全娱乐...
      
  - input: "附近安全的川菜，避开所有坑"
    output: |
      🍲 已为您排除1家高风险门店，找到3家绿色安全川菜馆：
      ✅ 蜀香园（前进大街店）| 65元 | 🟢 绿色安全
      ✅ 川味坊（桂林路店）| 55元 | 🟢 绿色安全
      ✅ 老四川（红旗街店）| 78元 | 🟢 绿色安全
      ❌ 辣妹子（重庆路店）| 45元 | 🔴 严重违规未整改 → 已排除
```
