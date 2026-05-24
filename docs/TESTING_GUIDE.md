# OpenClaw 全天候私人管家 — TenBox 虚拟机测试全流程

> 适用环境：TenBox VM + OpenClaw 2026.4.29 + 飞书(Lark)插件
> 前提：你已安装 OpenClaw 和飞书插件，但尚未配置共享文件夹

---

## 一、确认 API Key 不需要配置

**美团 API、高德 API 都不需要配置。**

原因：项目内置了完整的 Mock 数据降级机制：

| 模块 | 无 API Key 时的行为 |
|---|---|
| 高德地图（市内路线） | 12 条长春路线 × 3 套方案 + 12 组路况 Mock |
| 高德地图（跨城交通） | 12 条热门跨城线路（长春→北京/上海/三亚等） |
| 美团商家数据 | SQLite 本地数据库（656 条商户） |
| 风险评分 | 纯本地确定性计算，不依赖外部 API |
| 订座/打车 | Mock 司机池 + UUID 确认码 |

独立演示层（`python agent.py --demo`）可以**零依赖**完整运行。

---

## 二、把项目代码放入虚拟机

TenBox 默认宿主机和虚拟机之间没有共享文件夹，需要先配置。

### 方式 A：配置共享文件夹（推荐，一劳永逸）

1. **在 TenBox 中设置共享文件夹**
   - 打开 TenBox 虚拟机设置 → 共享文件夹
   - 添加宿主机路径：`E:\Claude code\openclaw-avoid-pit`
   - 挂载点设为：`/mnt/openclaw-avoid-pit`（或你喜欢的路径）
   - 勾选「自动挂载」和「永久分配」

2. **重启虚拟机后验证**
   ```bash
   ls /mnt/openclaw-avoid-pit/
   # 应该能看到：agent.py  gateway_config.yaml  skills/  data/  README.md
   ```

3. **复制到 OpenClaw 能访问的目录（可选但推荐）**
   ```bash
   cp -r /mnt/openclaw-avoid-pit ~/openclaw-avoid-pit
   ```

### 方式 B：用 scp/rsync 传文件（一次性）

如果共享文件夹暂时配不了，直接在宿主机打包传过去：

```bash
# 在宿主机（Windows）上打包
cd E:\Claude code
tar -czf openclaw-avoid-pit.tar.gz openclaw-avoid-pit/

# 在 TenBox 虚拟机中
scp user@宿主机IP:openclaw-avoid-pit.tar.gz ~/
tar -xzf openclaw-avoid-pit.tar.gz
```

---

## 三、虚拟机内环境准备

```bash
# 1. 进入项目目录
cd ~/openclaw-avoid-pit

# 2. 确认 Python 版本（需要 3.8+）
python3 --version

# 3. 安装依赖（只需 sqlite3，Python 自带）
# 可选：安装 requests 以启用高德 API（不装也能用 Mock）
pip install requests pyyaml

# 4. 验证独立演示层能跑通（关键！先确认代码没问题）
python3 agent.py --test
```

预期输出：
```
==================================================
OpenClaw 全天候私人管家 - 本地测试
==================================================

[1/10] 数据库初始化...
[2/10] 风险评分引擎...
[3/10] 风险趋势预测...
[4/10] 餐饮Skill...
[5/10] 出行Skill...
[6/10] 娱乐Skill...
[7/10] 酒店Skill...
[8/10] 订座Skill...
[9/10] 打车Skill...
[10/10] 主动推送...

全部测试通过
```

如果这步不通过，**先不要继续**，检查错误信息。

---

## 四、配置 OpenClaw Gateway

### 4.1 确认 gateway_config.yaml 路径正确

编辑 `~/openclaw-avoid-pit/gateway_config.yaml`，确认 `DB_PATH` 指向正确位置：

```yaml
env:
  AMAP_API_KEY: ""
  # 如果项目在 ~/openclaw-avoid-pit，用这个：
  DB_PATH: "/home/你的用户名/openclaw-avoid-pit/data/local_life.db"
```

> 注意：TenBox 中要用**绝对路径**，不要用 `./` 相对路径。

### 4.2 在项目目录启动 gateway

```bash
cd ~/openclaw-avoid-pit
openclaw gateway start --config gateway_config.yaml --port 18789
```

### 4.3 确认飞书插件配置

飞书插件需要以下配置（通常在 `openclaw.yaml` 或环境变量中）：

```yaml
plugins:
  - name: openclaw-lark
    config:
      app_id: "你的飞书应用ID"
      app_secret: "你的飞书应用密钥"
      verification_token: "你的飞书Verification Token"
```

如果你已经安装过飞书插件，这些应该已经配好了。**不需要额外修改。**

---

## 五、启动并测试

### 5.1 启动 OpenClaw Gateway

```bash
cd ~/openclaw-avoid-pit
openclaw gateway start --config gateway_config.yaml --port 18789
```

观察启动日志，确认：
- `[Gateway] Listening on 0.0.0.0:18789`
- `[Plugin] openclaw-lark loaded`
- 6 个 Skill 全部加载
- 没有 ERROR 级别的日志

### 5.2 用飞书测试

在飞书客户端中，向你的机器人发送以下消息：

**测试 1：餐饮避坑**
```
帮我找桂林路人均80以内安全的火锅店，避开所有坑
```
预期收到排除/保留表格 + 出行/娱乐并行预判提示。

**测试 2：出行避坑**
```
从长春财经学院到桂林路怎么走安全不堵
```
预期收到排除拥堵路线 + 推荐路线方案。

**测试 3：跨城大交通**
```
从长春到北京怎么走最省钱最舒服
```
预期收到高铁/飞机对比表格。

**测试 4：多城市行程规划**
```
7月1号从长春出发去北京西安成都，北京待3天西安2天成都3天，预算5000
```
预期收到逐日行程表 + 费用明细。

**测试 5：Memory 踩坑反馈**
```
踩坑了 + 某个店名
```
预期收到确认，且下次查询时该店被排除。

**测试 6：避坑→订座**
```
帮我订第一家，今晚7点，2位
```
预期收到预订确认码。

**测试 7：一键叫车**
```
帮我叫个快车
```
预期收到司机信息 + 预估到达时间。

---

## 六、常见问题排查

### Q1：飞书收不到机器人回复

1. 确认 gateway 在运行：`curl http://localhost:18789/health`（如果有 health endpoint）
2. 检查飞书应用的事件订阅 URL 是否指向 `http://你的VM_IP:18789/lark/events`
3. 查看 gateway 日志中是否有飞书推送错误
4. 确认 VM 的 18789 端口对飞书服务器可达

### Q2：独立演示能跑，但 Gateway 加载 Skill 失败

检查 `gateway_config.yaml` 中的路径是否都是**绝对路径**。`module` 字段如 `skills.food_avoid_pit.main` 需要 Python 能 import 到——确保项目根目录在 `PYTHONPATH` 中：

```bash
export PYTHONPATH=/home/你的用户名/openclaw-avoid-pit:$PYTHONPATH
```

### Q3：数据库找不到

确认 `DB_PATH` 指向的路径实际存在。初始化数据库：

```bash
cd ~/openclaw-avoid-pit
python3 -c "from skills.food_avoid_pit.main import query_merchants_db; print('DB OK')"
```

### Q4：飞书插件加载失败

检查飞书插件是否正确安装：

```bash
openclaw plugin list
# 应该能看到 openclaw-lark
```

---

## 七、快速验证清单

在虚拟机中按顺序执行，全部打勾才算就绪：

- [ ] `python3 agent.py --test` → "全部 10 步测试通过"
- [ ] `python3 agent.py --integration` → "8/8 通过"
- [ ] `python3 agent.py --demo` → 三个场景正常输出
- [ ] `python3 agent.py --push` → 主动推送正常
- [ ] `gateway_config.yaml` 中 `DB_PATH` 改为绝对路径
- [ ] OpenClaw Gateway 能启动（`openclaw gateway start --config gateway_config.yaml --port 18789`）
- [ ] Gateway 日志显示 6 个 Skill 加载成功
- [ ] 飞书发消息 → 收到机器人回复
- [ ] Memory 踩坑反馈能记录（回复"踩坑了+店名"后再次查询该店被排除）

---

## 八、与生产环境的差异

当前测试使用的是**独立演示层**，以下能力在接入 OpenClaw 生产运行时表现不同：

| 能力 | 独立演示层 | OpenClaw 生产环境 |
|---|---|---|
| Subagent 并行调度 | 顺序执行 | `async: true` 原生并行 |
| Memory 持久化 | JSON 文件（5 keys） | OpenClaw Memory API |
| 飞书消息 | 不支持 | openclaw-lark 插件 |
| Tool 注册 | agent.py TOOL_REGISTRY（41 tools） | gateway_config.yaml 自动注册（47 tools） |
| 高德 API | Mock 数据 | 配置 Key 后真实调用 |
| 订座/打车 | Mock 数据（UUID + 司机池） | 对接真实 API |

---

有任何问题，先运行 `python3 agent.py --test` 确认独立演示层正常，再排查 Gateway 层。
