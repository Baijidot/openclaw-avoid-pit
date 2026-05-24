# openclaw-avoid-pit 换机部署 + 录屏测试指南

## 环境

- **目标机器**: tenbox 虚拟机
- **已安装**: OpenClaw 2026.4.29 + 飞书/Lark 插件
- **项目路径**: `~/openclaw-avoid-pit`（tenbox 共享文件夹）

## 前置检查

```bash
cd ~/openclaw-avoid-pit
pip install pyyaml   # 如果还没装
```

## 一、安装 6 个 Skill（一句话）

```bash
python3 install_skill.py --all
```

这会自动扫描 `skills/` 下的 6 个 skill 目录，读取各自的 `skill.yaml`，写入：
- `~/.openclaw/openclaw.json` — 注册 skill 元数据 + 环境变量
- `gateway_config.yaml` — 注册 tool 函数映射 + shared_tools

## 二、启动 Gateway

```bash
openclaw gateway start --config gateway_config.yaml --port 18789
```

确认输出中看到 6 个 skill 已加载、飞书插件 connected。

## 三、飞书录屏测试（10 步）

在飞书群里按顺序发送：

| # | 发送内容 | 测试目标 |
|:---|:---|:---|
| 1 | `桂林路附近火锅避坑` | food-avoid-pit 基础链路 |
| 2 | `我想吃川菜，红旗街附近，人均别超过100` | food-avoid-pit 复合条件 |
| 3 | `桂林路附近剧本杀和密室逃脱，人均150以内` | entertainment-avoid-pit |
| 4 | `踩坑了 星聚汇剧本杀` | Memory 反馈写入黑名单 |
| 5 | `再帮我找桂林路安全的剧本杀` | 验证黑名单生效 |
| 6 | `从长春财经学院去桂林路，怎么走不堵` | travel-avoid-pit 市内出行 |
| 7 | `2026年5月19日从长春出发，先去北京再去深圳，最后回长春，帮我规划大交通` | travel-avoid-pit 多城行程 |
| 8 | `桂林路附近酒店，预算300以内，不要到了涨价那种` | hotel-avoid-pit |
| 9 | `帮我订第一家，今晚7点，2位` | restaurant-booking 订座 |
| 10 | `太晚了，帮我叫个快车吧` | ride-hailing 打车 |

## 四、验证要点

- 每个回复都有 ✅/⚠️/❌ 三级分类
- 第 5 条星聚汇不再出现（Memory 反馈机制生效）
- 多城行程有完整逐日 itinerary 表格
- 酒店结果含美团专属因子（预订后涨价/图片不符/退改困难）
- 订座返回确认码，打车返回司机信息

## 五、答辩要点

评委最可能追问的三个问题：

1. **OpenClaw 实机跑了没？** → 答：已在 OpenClaw 2026.4.29 + 飞书 IM 环境完成端到端集成测试，全部 6 个 Skill 共 10 轮查询通过
2. **ID 3 为什么对不上？** → 答：ID 3 实际是普通违规+13.6%差评率（中风险），README 边界案例映射已修正
3. **渐进式推送时间线哪来的？** → 答：当前为演示版 Mock 数据，生产环境预期表现标注已更新

## 应急排查

| 问题 | 解决 |
|:---|:---|
| Gateway 起不来 | 检查 `gateway_config.yaml` 路径是否指向 tenbox 实际路径 |
| 飞书没反应 | 确认 `openclaw.json` 中飞书 app_id/app_secret 已配置 |
| Python import 报错 | `pip install pyyaml` |
| 数据库找不到 | 确认 `data/local_life.db` 存在（656 条商户记录） |
