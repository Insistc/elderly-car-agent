# 智护伴 · 老人夜间看护智能体平台 (ElderCare Agent)

![Version](https://img.shields.io/badge/Version-V0.4-0f766e)
![Python](https://img.shields.io/badge/Python-3.12-3776ab)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688)
![Vue](https://img.shields.io/badge/Vue-3.5-42b883)
![Three.js](https://img.shields.io/badge/Three.js-0.180-111827)
![SQLite](https://img.shields.io/badge/SQLite-WAL-003b57)
![License](https://img.shields.io/badge/License-Apache--2.0-blue)

面向独居及高龄长者夜间居家安全监护的**双 Agent 协同与三维数字孪生原型系统**。  
系统在 45° 建筑剖切适老化一居室三维环境中推进连续仿真，通过**严格信息隔离的住户端 AI 与护理端 AI**，以模拟家居与物联网传感器为唯一中介完成感知、空间风险评估、低打扰照护、语音安抚与回床闭环核验，并支持动作分级触发与跨午夜历史巡检回溯。

---

## 核心特性

### 1. 适老化三维数字孪生与 10 类看护设施联动
- **9.6m × 7.2m 六区一居室**：涵盖卧室、卫生间、厨房、走廊、客餐厅与玄关，支持 `OrbitControls` 360° 拖拽旋转、滚轮缩放、平面俯视切换与动态背面墙隐藏。
- **设施实时联动**：真实建模**离床压力感应垫、毫米波睡眠雷达、跌倒检测雷达、人体存在传感器、4 盏走廊踢脚夜灯带、床底夜灯带、适老扶手、紧急拉绳/按钮、双房间智能音箱（带 3D 声波涟漪）、入户门磁与壁挂看护网关**，所有设施随实际监护事件与工具调用即时响应。

### 2. 多长者档案与程序化 3D 人物动画
- **三位内置典型长者 + 自定义增删改**：内置**张建国（E001 · 夜尿频繁/畏暗）**、**李桂兰（E002 · 轻度认知障碍/入户门防走失）**、**王秀英（E003 · 膝关节退变/起夜饮水坐歇）**。
- **差异化 3D 形象与睡姿翻身**：切换监护对象即时切换对应的服饰、发型/发髻、老花镜与体型比例；支持 **42 秒周期在床自然翻身睡姿**（仰卧与左右侧卧屈膝衔接）、三阶段坐起下床、扶杖慢走、饮水、如厕、沙发坐歇及门边张望。
- **360° 独立形象展台**：长者档案点击可进入详情页，内置可旋转全身 3D 展台（支持切换站立/行走/坐姿与手杖状态）与可视化基线指标。

### 3. 严格信息隔离的双 Agent 协同引擎
- **住户端 AI Agent（`resident_agent.py`）**：注入长者个体性格画像、生理需求演化（口渴、疲倦、不安、如厕需求）与最近 8 条短期情景记忆（`recent_memory`），自主决定夜间行动与路线偏好，并输出第一人称内心独白（`thought`）。
- **护理端 AI Agent（`llm_agent.py`）**：**严格不可窥探住户内心想法、生理数值与寻路目标**，仅基于传感器观测事实、近 7 夜历史基线与安全档案独立研判。
- **空间语义风险与安全护栏**：在 `demo-risk-v1` 规则基础上叠加玄关入户门防走失、卫生间久留与原地停滞加权；工具循环内置证据编号（`evidence_id`）强校验、分区开灯一致性校验、动作幂等去重、定制语音播报（`speech`）回传以及“真实回床 + 风险归零”终态核验，模型异常时明确提示并支持切换规则引擎兜底。

### 4. 分级巡检记录与跨午夜时段检索
- **动作等级驱动记录（`care_logs`）**：
  - `L0 常规巡检`：长者平稳在床或无新动作时，**每 2 模拟分钟**自动记录一次（零 LLM 消耗，不刷屏）。
  - `L1 日常行为`：离床、换区、厨房饮水、客厅坐歇、卫生间如厕、确认回床即时记录。
  - `L2 风险关注`：暗环境离床/移动、原地停滞 ≥20s、回床中断、开灯与首次提醒即时记录。
  - `L3 高危预警`：深夜靠近入户门、超时升级通知家属、设备模拟故障即时标红记录。
- **跨夜精准回溯**：支持按长者、日期、起止时间段（自动跨午夜查询，如 `22:00–06:00`）与 L0–L3 级别组合检索，并支持单次离床干预会话复盘与风险折线图回放。

### 5. 极简临床级实时监护工作台
- 浅色极简建筑外壳配合深色 3D 实景舞台，顶部一体化工具栏 + 4 格核心遥测条；
- 右侧双轨面板支持 **护理决策 / 住户动态 / 协同合流** 三轨切换、重复观察自动去噪，以及最新执行动态的浮动高亮标识。

---

## 界面预览

| 实时监护主工作台（王秀英起夜护航与语音播报联动） | 适老化一居室 3D 剖切与全屋设施标注（李桂兰在床翻身） |
| :---: | :---: |
| ![实时监护主工作台](docs/v2_assets/monitor_active.png) | ![适老化一居室设施标注](docs/v2_assets/monitor_liguilan.png) |

| 长者档案详情与 360° 三维形象展台 | 分级巡检时间线（支持跨午夜时段查询） |
| :---: | :---: |
| ![长者档案详情3D展台](docs/v2_assets/elder_detail_3d.png) | ![分级巡检时间线](docs/v2_assets/history_tiered.png) |

---

## 系统架构与双 Agent 数据流

核心设计原则：**老人 Agent 与护理 Agent 之间不直接聊天，双方以模拟家居环境（`World`）为唯一中介完成感知与反作用。**

| 总体分层架构 | 双 Agent 信息隔离与分级巡检闭环 |
| :---: | :---: |
| ![系统分层架构](docs/v2_assets/architecture_v04.png) | ![双Agent交互与分级巡检闭环](docs/v2_assets/dual_agent_flow_v04.png) |

1. **后端主控（`backend/app/main.py`）**：以 50ms 固定步长推进模拟世界时钟，并发调度护理与住户异步模型任务，并通过 `llm_generation` / `resident_generation` 与 `perception()` 快照比对防止在途过期响应污染最新状态。
2. **智能寻路（`backend/app/floorplan.py`）**：基于 `apartment.json` 的 21 个路点执行照明加权 Dijkstra 寻路，支持最短路（`direct`）、优先亮区（`prefer_lit`）与经客餐厅绕行（`via_living`）。
3. **前端同步（`prototype/api-client.js`）**：按运行状态自适应调整轮询频率（移动/推理中 250ms、静默等待 500ms、空闲 1500ms），基于 `seq` 增量拉取 `trace`，并通过 `epoch + version` 防止旧响应覆盖。

---

## 快速开始

### 环境要求
- **Python 3.12+**
- **Node.js 20+** 与 npm

### 1. 安装依赖

在项目根目录打开终端（PowerShell）：

```powershell
python -m venv backend/.venv
& ./backend/.venv/Scripts/python.exe -m pip install -r backend/requirements-lock.txt
npm --prefix prototype install
```

### 2. 配置模型接口（可选，安全提示）

如需启用 **LLM 护理 Agent** 或 **双 Agent 协同** 模式，先复制示例文件并填写自己的 OpenAI 兼容接口信息：

```powershell
Copy-Item backend/.env.example backend/.env
```

编辑 `backend/.env`：

```ini
LLM_BASE_URL=https://your-endpoint/compatible-mode/v1
LLM_API_KEY=your-api-key
LLM_MODEL=your-model
```

> **安全说明**
> - `backend/.env`、`backend/data/*.sqlite3*` 已加入 `.gitignore`，切勿将包含真实 API Key 的配置或本地数据库文件提交至公开仓库。
> - 也可在启动后通过页面「模型接入」在本机或 HTTPS 环境下安全配置与测试连接（API Key 仅服务端只写保存，不下发前端）。
> - 若暂不配置大模型，选择 **规则引擎** 模式即可完整运行全部三维仿真与看护闭环流程。

### 3. 启动本地服务

分别在两个终端运行：

```powershell
# 终端 1：启动 FastAPI 后端 (http://127.0.0.1:8000，接口文档 /docs)
./start-backend.ps1

# 终端 2：启动 Vite 前端工作台 (http://127.0.0.1:5173)
./start-frontend.ps1
```

> 若 PowerShell 执行策略限制脚本，可手动运行：  
> 后端：`cd backend; .\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000`  
> 前端：`cd prototype; npm run dev`

### 4. Docker Compose 部署

生产环境镜像构建与 Nginx 反向代理部署说明见 [deploy/README.md](deploy/README.md)，根目录提供 [compose.yaml](compose.yaml)：

```bash
docker compose up -d --build
```

---

## 项目目录结构

```text
elderly-care-agent/
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI 入口、50ms 仿真循环、双 Agent 调度与 REST API
│   │   ├── agent.py             # Run 核心协调器、L0 每 2 分钟心跳与 L1-L3 分级巡检记录
│   │   ├── simulation.py        # 模拟时钟、长者状态机、分区灯光与语音接收
│   │   ├── floorplan.py         # 路网解析与照明加权 Dijkstra 寻路
│   │   ├── apartment.json       # 9.6m×7.2m 六区适老化一居室布局与设备坐标契约
│   │   ├── observation.py       # 状态终态与跨区传感事件抽取
│   │   ├── elders.py            # 长者档案模型与内置三位长者画像
│   │   ├── resident.py          # 本地效用自主居民行为模型（utility 模式）
│   │   ├── resident_agent.py    # 住户端 AI Agent（画像、短期记忆、内心独白）
│   │   ├── llm_agent.py         # 护理端 AI Agent（观察摘要、护栏工具循环、定制播报）
│   │   ├── llm_client.py        # OpenAI 兼容异步调用与 SSRF 安全校验
│   │   ├── risk.py / policy.py  # demo-risk-v1 空间风险评分与规则兜底策略
│   │   ├── scenarios.py         # 内置与自定义演示场景定义
│   │   ├── service.py           # 多轮 Run 管理、重置与指令幂等
│   │   ├── storage.py           # SQLite WAL 存储、检查点恢复与跨午夜日志检索
│   │   └── tools.py             # 模拟灯光、语音音箱、家属通知适配器
│   ├── tests/                   # 7 个测试套件（共 47 项单元测试）
│   ├── .env.example             # 模型环境变量示例（不含密钥）
│   └── requirements-lock.txt    # 锁定后端依赖版本
├── prototype/
│   ├── components/
│   │   ├── apartmentScene.js    # Three.js 适老化一居室、家具与 10 类设施建模联动
│   │   ├── elderActor.js        # 程序化多长者形象、在床翻身与全身姿态动画
│   │   ├── ElderPortrait3D.vue  # 360° 独立长者 3D 形象展台
│   │   ├── RoomScene.vue        # 3D 视口、OrbitControls、动态剖切与 HUD 提醒
│   │   ├── AgentTrace.vue       # 护理决策 / 住户动态 / 协同合流三轨监控流
│   │   ├── ElderProfile.vue     # 长者档案列表与详情页
│   │   ├── HistoryRecords.vue   # L0-L3 分级巡检时间线与干预会话复盘
│   │   ├── ScenarioLibrary.vue  # 场景模板管理与导入导出
│   │   ├── ModelSettings.vue    # 大模型在线配置与工具调用连通性测试
│   │   └── RiskChart.vue        # ECharts 风险趋势图
│   ├── App.vue                  # 实时监护主工作台与导航编排
│   ├── api-client.js            # 自适应快照轮询与增量 Trace 同步客户端
│   ├── workbench.js             # 决策流加工、时间线与状态映射
│   └── *.test.js                # 24 项前端传输与展示单元测试
├── deploy/                      # Dockerfile、Nginx 配置与自动化发布脚本
├── docs/v2_assets/              # README 架构图与界面展示图
├── compose.yaml                 # Docker Compose 编排文件
└── LICENSE                      # Apache-2.0 开源协议
```

---

## 自动化测试与构建

```powershell
# 后端单元测试（47 项）
& ./backend/.venv/Scripts/python.exe -m unittest discover -s backend/tests -t backend -v

# 前端单元测试（24 项）
npm --prefix prototype test

# 前端生产构建
npm --prefix prototype run build
```

---

## 工程边界与协议

- **工程边界**：本项目为夜间看护智能体工程原型，三维人物行为、物联网传感器信号（离床垫/雷达/门磁）与设备控制均为软件仿真，风险评分采用可解释演示规则 `demo-risk-v1`，不用于真实临床医学诊断或真实监护替代。
- **开源协议**：本项目基于 [Apache-2.0 License](LICENSE) 开源。
