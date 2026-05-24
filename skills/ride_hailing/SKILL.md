---
name: ride-hailing
version: 1.0.0
description: 打车出行助手——一键叫车，模拟完整的网约车流程（预估→叫车→接单→行程中），全部使用 mock 数据
author: avoid-pit-team
categories: [本地生活, 出行, 打车, 正向服务]
triggers:
  - "帮我叫.*车|打车|出租车|网约车"
  - "叫.*车.*去|到"
  - "打车.*多少钱|多久|多长时间"
  - "帮我.*叫.*快车|专车|拼车|出租车"
  - "我要.*打车"
  - "hail.*ride|taxi|uber"
---

## Workflow
```yaml
workflow:
  steps:
    - id: estimate_ride
      tool: estimate_ride
      description: 根据起终点预估费用和等待时间

    - id: confirm_request
      tool: request_ride
      description: 用户确认后发起叫车，返回司机信息

    - id: monitor_status
      tool: get_ride_status
      description: 持续更新行程状态（等待接单→司机已接单→行程中→已到达）
```

## Tool Definitions
```yaml
tools:
  - name: estimate_ride
    module: skills.ride_hailing.main
    function: estimate_ride
    description: 预估打车费用和时间
    params:
      - origin: 起点地址
      - destination: 终点地址
      - ride_type: 车型（快车/专车/拼车/出租车，默认快车）

  - name: request_ride
    module: skills.ride_hailing.main
    function: request_ride
    description: 发起叫车请求
    params:
      - origin: 起点
      - destination: 终点
      - ride_type: 车型

  - name: cancel_ride
    module: skills.ride_hailing.main
    function: cancel_ride
    description: 取消叫车
    params:
      - ride_id: 行程ID

  - name: get_ride_status
    module: skills.ride_hailing.main
    function: get_ride_status
    description: 查询行程状态
    params:
      - ride_id: 行程ID
```
