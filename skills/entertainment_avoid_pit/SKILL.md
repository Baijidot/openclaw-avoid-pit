---
name: entertainment-avoid-pit
version: 1.1.0
description: 娱乐避坑反向推荐助手——聚焦美团休闲娱乐核心场景，通过OpenClaw原生Memory机制读取用户历史黑名单，帮用户避开盗版剧本、DM差评高、隐性消费的娱乐门店，含美团团购券陷阱识别
author: avoid-pit-team
categories: [本地生活, 娱乐, 美团核心业务, 团购, 反向决策]
triggers:
  - "帮我找.*安全.*剧本杀|密室|KTV|娱乐"
  - "附近.*无坑.*剧本杀|密室|桌游|KTV"
  - "帮我避开.*盗版|差评.*剧本杀|密室"
  - "找.*安全.*娱乐|密室|剧本|KTV"
  - "周末.*人均.*以内.*剧本杀|密室"
  - "美团.*团购.*避坑|限制"
  - "团购券.*坑|不能用|限制多"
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
        
    - id: query_entertainment
      tool: query_entertainment_db
      description: 查询目的地周边娱乐场所，排除已在用户黑名单中的门店
      
    - id: calculate_risks
      tool: calculate_risk_score
      description: 对候选娱乐门店逐一计算风险评分
      
    - id: filter_results
      action: filter
      condition: risk_score >= 0.6 排除，0.3 <= risk_score < 0.6 黄色提示，< 0.3 绿色安全
      
    - id: register_feedback_hook
      action: response_hook
      description: >-
        在输出末尾附带反馈入口。
        用户回复格式："踩坑了+店名"，
        系统自动从回复中提取门店名，
        将该门店加入OpenClaw记忆库的 user_reported_pit_shops 键中，
        下次查询时自动排除。
```

## Tool Definitions
```yaml
tools:
  - name: load_memory
    type: native
    description: OpenClaw原生Memory API，读取用户历史踩坑黑名单
    params:
      - name: key
        type: string
        required: true
        description: 记忆键名（如"user_reported_pit_shops"）

  - name: save_memory
    type: native
    description: OpenClaw Memory API — 持久化用户反馈的踩坑信息。用户回复「踩坑了+店名」后自动写入黑名单
    params:
      - name: key
        type: string
        required: true
        description: 记忆键名
      - name: value
        type: string
        required: true
        description: 要写入的值（门店名）

  - name: query_entertainment_db
    module: skills.entertainment_avoid_pit.main
    function: query_entertainment_db
    description: 查询符合条件的娱乐场所
    params:
      - name: location
        type: string
        required: false
        description: 位置关键词
      - name: max_price
        type: integer
        required: false
        description: 人均价格上限
      - name: entertainment_type
        type: string
        required: false
        description: 娱乐类型（如"剧本杀"、"密室"、"KTV"）
      - name: user_blacklist
        type: list
        required: false
        default: []
        description: 用户踩坑黑名单（从Memory读取）
      - name: database_path
        type: string
        required: false
        description: SQLite数据库文件路径

  - name: batch_calculate_entertainment_risks
    module: skills.entertainment_avoid_pit.main
    function: batch_calculate_entertainment_risks
    description: 批量计算娱乐场所风险评分，遍历候选列表逐一调用 calculate_risk_score
    params:
      - name: merchants
        type: list
        required: true
        description: 娱乐商户列表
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

  - name: format_entertainment_output
    module: skills.entertainment_avoid_pit.main
    function: format_entertainment_output
    description: 将娱乐避坑结果格式化为Markdown输出（含排除列表+警告列表+安全列表+美团洞察+反馈入口）
    params:
      - name: merchants_with_risks
        type: list
        required: true
        description: 已完成风险评分的娱乐商户列表（batch_calculate_entertainment_risks 的返回值）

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
        description: 参考日期（格式YYYY-MM-DD），用于确定性预测
```

## Memory Configuration
```yaml
memory:
  - key: user_reported_pit_shops
    type: list
    description: 用户历史踩坑黑名单（门店名列表）
    default: []
    lifecycle: persistent
    write_trigger: response_hook
    write_format: "踩坑了+{门店名}"
    
  - key: user_sensitivity
    type: float
    description: 用户风险敏感度（0.5=冒险型, 1.0=标准, 1.5=保守型）
    default: 1.0
    lifecycle: persistent
```

## Output Format
```yaml
output:
  type: structured
  fields:
    - name: safe_venues
      description: 绿色安全娱乐场所列表（risk_score < 0.3）
    - name: warning_venues
      description: 黄色提示场所列表（0.3 <= risk_score < 0.6）
    - name: excluded_venues
      description: 已排除的高风险场所列表（risk_score >= 0.6）
    - name: blacklist_excluded
      description: 因用户历史黑名单而排除的场所
    - name: meituan_insights
      description: 美团平台专属洞察（团购折扣/刷单嫌疑/平台标记坑型）
  feedback_hook:
    prompt: "如果体验后踩坑了，回复「踩坑了+店名」，下次自动排除"
    action: save_feedback_hook
```

## Examples
```yaml
examples:
  - input: "帮我找桂林路安全的剧本杀"
    output: |
      🎮 已为您筛选2家低风险剧本杀门店：
      ✅ 迷之城剧本杀 | 88元 | 🟢 无盗版投诉、DM好评率92%、无隐性消费
      ✅ 极限密室逃脱 | 120元 | 🟢 无强制加时、无跑路记录
      ❌ 星聚汇剧本杀 | 65元 | 🔴 盗版剧本投诉+DM差评率高 → 已排除
      💬 如果体验后踩坑了，回复「踩坑了+店名」，下次自动排除
      
  - input: "附近无坑的密室逃脱"
    output: |
      🎮 已为您筛选1家低风险密室门店：
      ✅ 极限密室逃脱（桂林路店）| 120元 | 🟢 无强制加时、无跑路记录
      ⚠️ 密室大逃脱（红旗街店）| 95元 | 🟡 差评率偏高(18%)，建议谨慎
      ❌ 黑暗密室（重庆路店）| 80元 | 🔴 严重违规(隐性消费) → 已排除
      💬 如果体验后踩坑了，回复「踩坑了+店名」，下次自动排除
```
