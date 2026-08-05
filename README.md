# 缠讯 ChanSignal

**A股缠论买卖点自动识别系统**

> 基于 K 线结构化分解（分型 → 笔 → 线段 → 中枢 → 背驰），自动标注一二三买卖点，支持全市场扫描。

---

## 项目简介

缠讯（ChanSignal）是一个基于 Python 的 A 股缠论分析工具。它将"缠中说禅"提出的缠论理论工程化实现，通过通达信（pytdx）数据源获取实时 K 线，自动完成以下分析链路：

```
K线数据 → 包含处理 → 分型识别 → 笔划分 → 线段划分 → 中枢识别 → MACD背驰 → 买卖点判定
```

### 核心能力

| 功能 | 说明 |
|------|------|
| 单股分析 | 输入股票代码，自动绘制 K 线并叠加笔、中枢、买卖点标注 |
| 全市场扫描 | 批量扫描全 A 股，筛出近期出现买卖点信号的个股 |
| 多周期支持 | 日线、周线、60 分钟、30 分钟自由切换 |
| 离线数据 | 已下载的 K 线缓存到本地，可离线复盘，可随程序打包迁移 |
| GUI 界面 | 基于 PyQt-Fluent-Widgets 的现代化深色主题界面 |

### 买卖点定义

| 信号 | 含义 | 图示 |
|------|------|------|
| 一买 | 下跌趋势最后一个中枢的底背驰点 | 底部抬高的底分型 |
| 二买 | 一买后第一次回调不破前低 | 回踩不创新低 |
| 三买 | 突破中枢后回调不进入中枢上沿 | 三买在中枢上方 |
| 一卖 | 上涨趋势最后一个中枢的顶背驰点 | 顶部降低的顶分型 |
| 二卖 | 一卖后第一次反弹不过前高 | 反弹不创新高 |
| 三卖 | 跌破中枢后反弹不进入中枢下沿 | 三卖在中枢下方 |

---

## 截图

### K 线分析界面

![K线分析](marketing/xianyu-analysis.png)

### 全市场扫描结果

![全市场扫描](marketing/xianyu-scan.png)

### 离线数据管理

![离线数据](marketing/xianyu-offline-data.png)

---

## 快速开始

### 环境要求

- Python ≥ 3.8
- Windows / macOS / Linux（GUI 需有桌面环境）

### 安装依赖

```bash
pip install pytdx pandas numpy pyqt5 pyqtgraph PyQt-Fluent-Widgets
```

### 运行

```bash
python main.py
```

启动后输入股票代码（如 `000001`、`600519`），选择周期，即可查看缠论分析结果。

### 打包为 EXE

```bash
python build.py
```

打包后生成 `dist/ChanSignal/ChanSignal.exe`，可脱离 Python 环境独立运行。

---

## 项目结构

```
ChanSignal/
├── main.py                    # 程序入口
├── config.py                  # 全局参数配置
├── build.py                   # PyInstaller 打包脚本
├── ChanSignal.spec            # PyInstaller spec 文件
│
├── data/
│   └── data_fetcher.py        # pytdx 数据获取封装（K线/股票列表）
│
├── engine/                     # 缠论计算引擎
│   ├── chan_engine.py         #   引擎编排入口
│   ├── preprocess.py          #   K线包含关系处理
│   ├── fractal.py             #   顶底分型识别
│   ├── bi.py                  #   笔划分
│   ├── xian_duan.py           #   线段划分（简化版）
│   ├── zhongshu.py            #   中枢识别
│   ├── signal.py              #   买卖点判定（MACD背驰）
│   └── scanner.py             #   全市场扫描辅助
│
├── ui/                         # PyQt5 界面层
│   ├── main_window.py         #   主窗口（FluentWindow）
│   ├── kline_widget.py        #   K线图组件（pyqtgraph）
│   ├── signal_table.py        #   买卖点信号表格
│   └── theme.py               #   主题辅助
│
├── tools/
│   └── generate_assets.py     # 图标资源生成工具
│
├── resources/
│   └── icons/                 # 应用图标
│
├── marketing/                  # 应用截图与宣传素材
│
└── 缠讯-ChanSignal-股票交易缠论买卖点识别系统开发说明书.md
```

---

## 技术架构

系统采用三层分离架构：

```
┌─────────────────────────────────────────────┐
│              表现层 (UI)                      │
│  PyQt-Fluent-Widgets + pyqtgraph            │
│  股票搜索 · K线图 · 信号表格 · 参数面板      │
└──────────────────┬──────────────────────────┘
                   │
┌──────────────────▼──────────────────────────┐
│            业务逻辑层 (Engine)               │
│  缠论计算引擎                               │
│  包含处理 → 分型 → 笔 → 线段 → 中枢 → 信号  │
└──────────────────┬──────────────────────────┘
                   │
┌──────────────────▼──────────────────────────┐
│            数据访问层 (Data)                 │
│  pytdx 通达信接口                           │
│  TCP连接 · K线获取 · 股票列表 · 本地缓存    │
└─────────────────────────────────────────────┘
```

### 缠论算法实现

| 模块 | 核心逻辑 |
|------|---------|
| `preprocess.py` | 相邻 K 线包含关系合并，上升趋势取高高，下降趋势取低低 |
| `fractal.py` | 顶分型（中间 K 线最高）、底分型（中间 K 线最低） |
| `bi.py` | 连接相邻顶底分型，要求交替且最少跨越 4 根 K 线 |
| `xian_duan.py` | 连续同向笔构成线段（工程简化版） |
| `zhongshu.py` | 贪婪扫描笔序列，寻找连续三段走势的重叠区间 |
| `signal.py` | 基于 MACD 面积背驰判定一买/一卖；回调不破前低/高判定二买/二卖；中枢突破/跌破判定三买/三卖 |

### 可调参数

| 参数 | 默认值 | 说明 |
|------|--------|------|
| `ENABLE_INCLUSION` | `True` | 是否进行 K 线包含处理 |
| `MIN_BI_LENGTH` | `4` | 构成一笔的最少 K 线数 |
| `ZHONGSHU_TOLERANCE` | `0.01` | 中枢区间重合容忍度 |
| `BECHI_INDICATOR` | `"macd"` | 背驰判断指标 |
| `KLINE_COUNT` | `500` | 每次获取 K 线根数 |

均在 `config.py` 中可调。

---

## 数据源说明

本项目使用 [pytdx](https://github.com/rainx/pytdx) 连接通达信行情服务器获取 A 股数据，无需注册 API Key。

- 默认服务器：`119.6.200.40:7709`（可在 `config.py` 修改）
- 支持周期：日线(9)、周线(7)、60分钟(6)、30分钟(5)
- 已下载数据缓存到 `offline_data/` 目录，可离线复盘

---

## 技术栈

| 组件 | 用途 |
|------|------|
| Python ≥ 3.8 | 编程语言 |
| pytdx | 通达信行情数据接口 |
| PyQt5 + PyQt-Fluent-Widgets | GUI 框架 |
| pyqtgraph | K 线图表绘制 |
| NumPy / Pandas | 数据处理 |
| PyInstaller | EXE 打包 |

---

## 免责声明

本项目仅供技术分析学习、复盘研究和辅助筛查使用，**不构成任何投资建议**，不承诺任何收益。缠论信号需结合市场环境、成交量、基本面和个人交易体系综合判断。使用者需自行承担一切交易风险。

---

## License

MIT License — 自由使用、修改和分发，但需保留版权声明。

---

## 致谢

- 缠论理论原创者：缠中说禅
- [pytdx](https://github.com/rainx/pytdx) — 通达信数据接口
- [PyQt-Fluent-Widgets](https://github.com/zhiyiYo/PyQt-Fluent-Widgets) — Fluent Design 组件库
