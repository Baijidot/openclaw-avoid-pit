---
name: restaurant-booking
version: 1.0.0
description: 餐厅订座助手——帮你一键预约心仪餐厅，模拟完整的订座流程（搜索→查空位→确认→出票），全部使用 mock 数据
author: avoid-pit-team
categories: [本地生活, 餐饮, 订座, 正向服务]
triggers:
  - "帮我订.*座|桌|位"
  - "预约.*餐厅|火锅|川菜|日料|烧烤"
  - "订.*今晚|明天|周末.*位"
  - "帮我.*订.*吃饭|晚餐|午餐"
  - "我要.*订.*座"
  - "book.*table|restaurant"
---

## Workflow
```yaml
workflow:
  steps:
    - id: search_restaurants
      tool: search_bookable_restaurants
      description: 根据用户指定的位置、品类、人均，搜索可订座餐厅

    - id: check_availability
      tool: check_availability
      description: 查询目标餐厅的可用时段和桌位类型

    - id: confirm_booking
      tool: create_booking
      description: 确认订座——提交时间、人数、联系方式，返回预约确认码

    - id: register_cancel_hook
      action: response_hook
      prompt: "如需取消，回复「取消预约 + 确认码」即可"
```

## Tool Definitions
```yaml
tools:
  - name: search_bookable_restaurants
    module: skills.restaurant_booking.main
    function: search_bookable_restaurants
    description: 搜索可订座的餐厅
    params:
      - location: 位置/商圈
      - category: 品类（可选）
      - max_price: 人均上限（可选）
      - database_path: 数据库路径

  - name: check_availability
    module: skills.restaurant_booking.main
    function: check_availability
    description: 查询餐厅可用时段
    params:
      - merchant_id: 商户ID
      - date: 日期（YYYY-MM-DD）
      - party_size: 用餐人数

  - name: create_booking
    module: skills.restaurant_booking.main
    function: create_booking
    description: 创建订座预约
    params:
      - merchant_id: 商户ID
      - date: 日期
      - time_slot: 时段（如"18:00"）
      - party_size: 人数
      - contact_name: 联系人
      - contact_phone: 联系电话

  - name: cancel_booking
    module: skills.restaurant_booking.main
    function: cancel_booking
    description: 取消预约
    params:
      - booking_id: 预约确认码

  - name: list_user_bookings
    module: skills.restaurant_booking.main
    function: list_user_bookings
    description: 列出所有有效预约
    params: []
```
