# Test Order Resulted Evidence Gap Detector

## Project Overview

**ordered-test-not-resulted-detector** is a tool for detecting cases where laboratory tests are ordered but results are not returned to the medical record, helping the medical affairs department and quality control department identify potential missed diagnosis risks.

The system automatically distinguishes three types of evidence gaps:
- **Ordered but not performed**: Test orders that exceed the timeout without being executed (default: 24-hour timeout)
- **Performed but not returned**: Test executions that exceed the timeout without results returned (default: 48-hour timeout)
- **Returned but not recorded**: Results that exceed the timeout without being entered into the medical record (default: 24-hour timeout)

## Core Features

- Import HIS system order, test result, and medical record data (supports Excel/CSV)
- Build patient event timelines, merging multi-source events in chronological order
- Automatically detect three types of evidence gaps
- Assess gap severity levels (critical/major/minor)
- LLM-assisted assessment of gap impact on final diagnosis
- Generate "Diagnostic Evidence Completeness Audit Report" (Markdown + JSON dual format)

## Tech Stack

- **Python**: Data processing, rule engine, LLM evaluation
- **TypeScript/Node.js**: CLI interactive interface

## Directory Structure

```
ordered-test-not-resulted-detector/
├── src/
│   ├── __init__.py
│   ├── __main__.py              # Python module entry
│   ├── config.py                # Configuration management
│   ├── data_models.py           # Pydantic data models
│   ├── data_loader.py           # HIS data reader
│   ├── timeline_builder.py      # Patient timeline builder
│   ├── gap_detector.py          # Evidence gap detection engine
│   ├── severity_assessor.py      # Gap severity assessor
│   ├── llm_evaluator.py         # LLM evidence impact evaluator
│   ├── report_generator.py       # Comprehensive report generator
│   ├── orchestrator.py          # Main analysis orchestrator
│   └── cli/
│       ├── index.ts             # CLI entry
│       ├── formatter.ts         # Result display formatter
│       ├── spawner.ts          # Python process bridge
│       └── commands/
│           ├── analyze.ts       # analyze command
│           └── stats.ts         # stats command
├── data/
│   ├── sample_orders.csv         # Sample order data
│   ├── sample_results.csv       # Sample test results
│   └── sample_notes.csv         # Sample medical records
├── tests/                       # Test files
├── buymeacoffee.png             # Donation QR code
├── .gitignore
├── .env.example                 # Environment variable example
├── requirements.txt             # Python dependencies
├── pyproject.toml               # Python project configuration
├── package.json                 # Node.js project configuration
├── tsconfig.json                # TypeScript configuration
└── README.md
```

## Installation

### Environment Requirements

- Python 3.10+
- Node.js 18+

### Installation Steps

```bash
# 1. Clone the project
git clone <repository-url>
cd ordered-test-not-resulted-detector

# 2. Install Python dependencies
pip install -r requirements.txt

# 3. Install Node.js dependencies
npm install

# 4. Compile TypeScript
npm run build
```

### LLM Configuration (Optional)

To use the LLM evaluation feature, you need to configure the API key:

```bash
# Copy the environment variable example file
cp .env.example .env

# Edit .env and fill in your API key
# OPENAI_API_KEY=sk-your-api-key
# OPENAI_BASE_URL=https://api.openai.com/v1
# MODEL=gpt-4o-mini
```

**Note**: If LLM is not configured, you can still use `--dry-run` mode for local analysis (using simulated evaluation results).

## Quick Start

### 1. Prepare Data Files

Prepare three CSV/Excel files:
- **Order file** (`sample_orders.csv`): Contains patient_id, order_id, order_time, test_code, test_name, order_status, dept_code, doctor_id
- **Test results file** (`sample_results.csv`): Contains patient_id, result_id, order_id, result_time, result_status, result_value, result_unit, result_text, reference_range
- **Medical record file** (`sample_notes.csv`): Contains patient_id, note_id, note_time, note_type, content, admission_time, discharge_time, primary_diagnosis, secondary_diagnoses

### 2. Run Analysis

```bash
# Using npm
npm run start -- analyze --orders data/sample_orders.csv --results data/sample_results.csv --notes data/sample_notes.csv --output ./output

# Or using the compiled CLI
./dist/cli/index.js analyze --orders data/sample_orders.csv --results data/sample_results.csv --notes data/sample_notes.csv --output ./output

# Using dry-run mode (no LLM API calls)
npm run start -- analyze --orders data/sample_orders.csv --results data/sample_results.csv --notes data/sample_notes.csv --dry-run
```

### 3. View Reports

After analysis completes, reports are output to the specified directory:
- `report.md`: Human-readable audit report
- `report.json`: Structured analysis results (for other system integration)

## Command Line Interface

### Global Options

| Option | Description |
|--------|-------------|
| `-v, --verbose` | Output detailed debug information |
| `-q, --quiet` | Quiet mode, only output errors |
| `--version` | Display version number |
| `--help` | Display help information |

### analyze Command

Main analysis command, performs evidence gap detection.

```bash
ordered-test-not-resulted-detector analyze [options]
```

**Required Parameters**:

| Parameter | Description |
|-----------|-------------|
| `--orders <path>` | Order data file path (.xlsx/.csv) |
| `--results <path>` | Test results data file path (.xlsx/.csv) |
| `--notes <path>` | Medical record data file path (.xlsx/.csv) |

**Optional Parameters**:

| Parameter | Default | Description |
|-----------|---------|-------------|
| `--output <path>` | `./output/YYYYMMDD_HHMMSS/` | Output directory path |
| `--[no-]llm` | `true` | Enable/disable LLM evaluation |
| `--dry-run` | `false` | Dry-run mode (no LLM API calls) |
| `--time-window <hours>` | `48` | Default time window (hours) |

**Examples**:

```bash
# Basic usage
npm run start -- analyze --orders data/sample_orders.csv --results data/sample_results.csv --notes data/sample_notes.csv

# Specify output directory
npm run start -- analyze --orders data/sample_orders.csv --results data/sample_results.csv --notes data/sample_notes.csv --output ./my_output

# Disable LLM evaluation
npm run start -- analyze --orders data/sample_orders.csv --results data/sample_results.csv --notes data/sample_notes.csv --no-llm

# Custom time window
npm run start -- analyze --orders data/sample_orders.csv --results data/sample_results.csv --notes data/sample_notes.csv --time-window 24
```

### stats Command

Output statistical summary from existing JSON reports.

```bash
ordered-test-not-resulted-detector stats <report.json>
```

**Example**:

```bash
npm run start -- stats ./output/report.json
```

### config Command

View or set configuration.

```bash
ordered-test-not-resulted-detector config [options]
```

**Options**:

| Option | Description |
|--------|-------------|
| `--view` | View current configuration |
| `--set <key=value>` | Set configuration item |

**Examples**:

```bash
# View current configuration
npm run start -- config --view

# Set configuration item
npm run start -- config --set time_window.default=48
```

## Output Files

### report.md

Markdown format human-readable report, containing:

- **Executive Summary**: Overview of analysis results
- **Gap Type Distribution**: Statistics on the three types of gaps
- **Severity Distribution**: Distribution of critical/major/minor levels
- **High-Risk Patient List**: List of patients with critical gaps
- **Improvement Suggestions**: Recommendations for addressing identified gaps

### report.json

Structured JSON format results for system integration:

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
      "affected_diagnoses": ["Pneumonia", "Electrolyte imbalance"],
      "recommendations": ["Recommend immediate blood routine recheck", "..."]
    }
  ]
}
```

## Configuration

### Time Window Configuration

The system uses time windows to determine if gaps have timed out. You can modify defaults in `src/config.py`:

```python
DEFAULT_TIME_WINDOWS = {
    "ordered_not_performed": 24,   # Ordered but not performed: 24-hour timeout
    "performed_not_returned": 48,  # Performed but not returned: 48-hour timeout
    "returned_not_recorded": 24,   # Returned but not recorded: 24-hour timeout
}
```

### LLM Model Configuration

Configure LLM in the `.env` file:

```env
OPENAI_API_KEY=sk-your-api-key
OPENAI_BASE_URL=https://api.openai.com/v1
MODEL=gpt-4o-mini
```

### Severity Classification

Test items are classified by importance, affecting gap severity assessment:

- **CRITICAL_TESTS**: Cardiac markers, coagulation function, blood glucose and other emergency indicators
- **MAJOR_TESTS**: Liver and kidney function, blood lipids and other important routine indicators
- **ROUTINE_TESTS**: Blood routine, urine routine and other routine indicators
