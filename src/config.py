"""
配置模块 - 检验召回遗漏证据缺口检测器
定义默认配置和配置常量
"""

from pathlib import Path
from typing import Dict, Any


# 项目根目录
PROJECT_ROOT = Path(__file__).parent.parent


# 默认时间窗口配置（小时）
DEFAULT_TIME_WINDOWS: Dict[str, int] = {
    "ordered_not_performed": 24,   # 开了没做：24小时超时
    "performed_not_returned": 48, # 做了没回：48小时超时
    "returned_not_recorded": 24,    # 回了没录：24小时超时
}


# 默认 LLM 配置
DEFAULT_LLM_CONFIG: Dict[str, Any] = {
    "model": "gpt-4o-mini",
    "base_url": "https://api.openai.com/v1",
    "api_key_env": "OPENAI_API_KEY",  # 环境变量名
    "temperature": 0.1,
    "max_tokens": 2048,
    "timeout": 120,  # 秒
}


# 默认输出目录
DEFAULT_OUTPUT_DIR = str(PROJECT_ROOT / "output")


# 默认数据目录
DEFAULT_DATA_DIR = str(PROJECT_ROOT / "data")


# 日志配置
LOG_CONFIG = {
    "level": "INFO",
    "format": "<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <level>{message}</level>",
}


# 版本信息
__version__ = "0.1.0"
