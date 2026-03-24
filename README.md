# 检验召回遗漏证据缺口检测器

## 项目简介

**ordered-test-not-resulted-detector** 是一款用于检测「检验医嘱发出但结果未返回病历」情况的工具，帮助医务科和质控科发现漏诊隐患。

系统自动区分三类证据缺口：
- **开了没做**：医嘱发出后超时未执行（默认 24 小时超时）
- **做了没回**：检验执行后超时未返回结果（默认 48 小时超时）
- **回了没录**：结果返回后超时未录入病历（默认 24 小时超时）

## 核心功能

- 导入 HIS 系统医嘱、检验结果、病历记录数据（支持 Excel/CSV）
- 构建患者事件时间轴，按时间顺序合并多源事件
- 自动检测三类证据缺口
- 评估缺口严重性等级（critical/major/minor）
- LLM 辅助评估缺口对最终诊断的影响权重
- 生成「诊断证据充分性审计报告」（Markdown + JSON 双格式）

## 技术栈

- **Python**：数据处理、规则引擎、LLM 评估
- **TypeScript/Node.js**：CLI 交互界面

## 目录结构

```
ordered-test-not-resulted-detector/
├── src/
│   ├── __init__.py
│   ├── __main__.py              # Python 模块入口
│   ├── config.py                # 配置管理
│   ├── data_models.py           # Pydantic 数据模型
│   ├── data_loader.py           # HIS 数据读取器
│   ├── timeline_builder.py      # 患者时间轴构建器
│   ├── gap_detector.py          # 证据缺口检测引擎
│   ├── severity_assessor.py      # 缺口严重性评估器
│   ├── llm_evaluator.py         # LLM 证据影响评估器
│   ├── report_generator.py       # 综合报告生成器
│   ├── orchestrator.py          # 主分析流程编排器
│   └── cli/
│       ├── index.ts             # CLI 入口
│       ├── formatter.ts         # 结果展示格式化
│       ├── spawner.ts          # Python 进程桥接
│       └── commands/
│           ├── analyze.ts       # analyze 命令
│           └── stats.ts         # stats 命令
├── data/
│   ├── sample_orders.csv         # 示例医嘱数据
│   ├── sample_results.csv       # 示例检验结果
│   └── sample_notes.csv         # 示例病历记录
├── tests/                       # 测试文件
├── buymeacoffee.png             # 打赏二维码
├── .gitignore
├── .env.example                 # 环境变量示例
├── requirements.txt             # Python 依赖
├── pyproject.toml               # Python 项目配置
├── package.json                 # Node.js 项目配置
├── tsconfig.json                # TypeScript 配置
└── README.md
```

## 安装

### 环境要求

- Python 3.10+
- Node.js 18+

### 安装步骤

```bash
# 1. 克隆项目
git clone <repository-url>
cd ordered-test-not-resulted-detector

# 2. 安装 Python 依赖
pip install -r requirements.txt

# 3. 安装 Node.js 依赖
npm install

# 4. 编译 TypeScript
npm run build
```

### 配置 LLM（可选）

如需使用 LLM 评估功能，需配置 API key：

```bash
# 复制环境变量示例文件
cp .env.example .env

# 编辑 .env 填入您的 API key
# OPENAI_API_KEY=sk-your-api-key
# OPENAI_BASE_URL=https://api.openai.com/v1
# MODEL=gpt-4o-mini
```

**注意**：如不配置 LLM，仍可使用 `--dry-run` 模式进行本地分析（使用模拟评估结果）。

## 快速开始

### 1. 准备数据文件

准备三个 CSV/Excel 文件：
- **医嘱文件** (`sample_orders.csv`)：包含 patient_id, order_id, order_time, test_code, test_name, order_status, dept_code, doctor_id
- **检验结果文件** (`sample_results.csv`)：包含 patient_id, result_id, order_id, result_time, result_status, result_value, result_unit, result_text, reference_range
- **病历文件** (`sample_notes.csv`)：包含 patient_id, note_id, note_time, note_type, content, admission_time, discharge_time, primary_diagnosis, secondary_diagnoses

### 2. 运行分析

```bash
# 使用 npm 运行
npm run start -- analyze --orders data/sample_orders.csv --results data/sample_results.csv --notes data/sample_notes.csv --output ./output

# 或使用编译后的 CLI
./dist/cli/index.js analyze --orders data/sample_orders.csv --results data/sample_results.csv --notes data/sample_notes.csv --output ./output

# 使用 dry-run 模式（不调用 LLM API）
npm run start -- analyze --orders data/sample_orders.csv --results data/sample_results.csv --notes data/sample_notes.csv --dry-run
```

### 3. 查看报告

分析完成后，报告输出到指定目录：
- `report.md`：人类可读的审计报告
- `report.json`：结构化的分析结果（供其他系统集成）

## 命令行接口

### 全局选项

| 选项 | 说明 |
|------|------|
| `-v, --verbose` | 输出详细调试信息 |
| `-q, --quiet` | 静默模式，仅输出错误信息 |
| `--version` | 显示版本号 |
| `--help` | 显示帮助信息 |

### analyze 命令

主分析命令，执行证据缺口检测。

```bash
ordered-test-not-resulted-detector analyze [options]
```

**必需参数**：

| 参数 | 说明 |
|------|------|
| `--orders <path>` | 医嘱数据文件路径 (.xlsx/.csv) |
| `--results <path>` | 检验结果数据文件路径 (.xlsx/.csv) |
| `--notes <path>` | 病历记录数据文件路径 (.xlsx/.csv) |

**可选参数**：

| 参数 | 默认值 | 说明 |
|------|--------|------|
| `--output <path>` | `./output/YYYYMMDD_HHMMSS/` | 输出目录路径 |
| `--[no-]llm` | `true` | 启用/禁用 LLM 评估 |
| `--dry-run` | `false` | dry-run 模式（不调用 LLM API） |
| `--time-window <hours>` | `48` | 默认时间窗口（小时） |

**示例**：

```bash
# 基本用法
npm run start -- analyze --orders data/sample_orders.csv --results data/sample_results.csv --notes data/sample_notes.csv

# 指定输出目录
npm run start -- analyze --orders data/sample_orders.csv --results data/sample_results.csv --notes data/sample_notes.csv --output ./my_output

# 禁用 LLM 评估
npm run start -- analyze --orders data/sample_orders.csv --results data/sample_results.csv --notes data/sample_notes.csv --no-llm

# 自定义时间窗口
npm run start -- analyze --orders data/sample_orders.csv --results data/sample_results.csv --notes data/sample_notes.csv --time-window 24
```

### stats 命令

从已有 JSON 报告输出统计摘要。

```bash
ordered-test-not-resulted-detector stats <report.json>
```

**示例**：

```bash
npm run start -- stats ./output/report.json
```

### config 命令

查看或设置配置。

```bash
ordered-test-not-resulted-detector config [options]
```

**选项**：

| 选项 | 说明 |
|------|------|
| `--view` | 查看当前配置 |
| `--set <key=value>` | 设置配置项 |

**示例**：

```bash
# 查看当前配置
npm run start -- config --view

# 设置配置项
npm run start -- config --set time_window.default=48
```

## 输出文件

### report.md

Markdown 格式的人类可读报告，包含：

- **执行摘要**：总览分析结果
- **缺口类型分布**：三类缺口的数量统计
- **严重性分布**：critical/major/minor 等级分布
- **高危患者清单**：critical 缺口患者列表
- **整改建议**：针对发现的缺口提出改进建议

### report.json

结构化的 JSON 格式结果，便于系统集成：

```json
{
  "report_id": "string",
  "generated_at": "ISO8601 timestamp",
  "config": {
    "time_windows": {},
    "llm_enabled": true
  },
  "statistics": {
    "total_gaps": 10,
    "by_type": {
      "ordered_not_performed": 3,
      "performed_not_returned": 5,
      "returned_not_recorded": 2
    },
    "by_severity": {
      "critical": 2,
      "major": 5,
      "minor": 3
    },
    "avg_impact_score": 6.5,
    "affected_patients_count": 8
  },
  "patients": [
    {
      "patient_id": "P001",
      "gaps": [...],
      "diagnosis_impact_score": 7.2,
      "affected_diagnoses": ["肺炎", "电解质紊乱"],
      "recommendations": ["建议立即复查血常规", "..."]
    }
  ]
}
```

## 配置

### 时间窗口配置

系统使用时间窗口判断缺口是否超时。可在 `src/config.py` 中修改默认值：

```python
DEFAULT_TIME_WINDOWS = {
    "ordered_not_performed": 24,   # 开了没做：24小时超时
    "performed_not_returned": 48,  # 做了没回：48小时超时
    "returned_not_recorded": 24,   # 回了没录：24小时超时
}
```

### LLM 模型配置

在 `.env` 文件中配置 LLM：

```env
OPENAI_API_KEY=sk-your-api-key
OPENAI_BASE_URL=https://api.openai.com/v1
MODEL=gpt-4o-mini
```

### 严重性分类

检验项目按重要程度分类，影响缺口严重性评估：

- **CRITICAL_TESTS**：心肌标志物、凝血功能、血糖等急诊指标
- **MAJOR_TESTS**：肝肾功能、血脂等重要常规指标
- **ROUTINE_TESTS**：血常规、尿常规等常规指标

---

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
