"""
模块入口 - 检验召回遗漏证据缺口检测器
支持 python -m ordered_test_not_resulted_detector 运行
"""

import argparse
import sys
from pathlib import Path
from typing import Dict

# 添加项目根目录到 path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from dotenv import load_dotenv  # noqa: E402

from src.orchestrator import AnalysisConfig, run_analysis  # noqa: E402
from src.config import (  # noqa: E402
    DEFAULT_TIME_WINDOWS,
    DEFAULT_OUTPUT_DIR,
    __version__,
)


def parse_time_windows(value: str) -> Dict[str, int]:
    """解析时间窗口参数

    Args:
        value: 格式如 "ordered_not_performed:24,performed_not_returned:48,returned_not_recorded:24"

    Returns:
        Dict[str, int]: 时间窗口字典
    """
    result = {}
    pairs = value.split(",")
    for pair in pairs:
        if ":" in pair:
            key, val = pair.split(":", 1)
            result[key.strip()] = int(val.strip())
    return result


def load_env_config():
    """加载 .env 环境变量配置"""
    env_path = project_root / ".env"
    if env_path.exists():
        load_dotenv(env_path)
        return True
    return False


def create_parser() -> argparse.ArgumentParser:
    """创建命令行参数解析器"""
    parser = argparse.ArgumentParser(
        prog="ordered-test-not-resulted-detector",
        description="检验召回遗漏证据缺口检测器 - 自动检测检验医嘱发出但结果未返回病历的情况",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )

    # 必需参数：数据文件
    parser.add_argument(
        "--orders",
        required=True,
        help="医嘱数据文件路径 (CSV/Excel)",
    )
    parser.add_argument(
        "--results",
        required=True,
        help="检验结果数据文件路径 (CSV/Excel)",
    )
    parser.add_argument(
        "--notes",
        required=True,
        help="病历记录数据文件路径 (CSV/Excel)",
    )

    # 输出配置
    parser.add_argument(
        "--output",
        default=DEFAULT_OUTPUT_DIR,
        help=f"输出目录 (默认: {DEFAULT_OUTPUT_DIR})",
    )

    # 时间窗口配置
    parser.add_argument(
        "--time-window",
        type=parse_time_windows,
        metavar="KEY:HOURS,...",
        help="时间窗口配置，如 'ordered_not_performed:24,performed_not_returned:48,returned_not_recorded:24'",
    )

    # LLM 配置
    parser.add_argument(
        "--llm/--no-llm",
        dest="llm_enabled",
        action="store_true",
        default=True,
        help="启用/禁用 LLM 评估 (默认: 启用)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="dry-run 模式：不调用真实 LLM API",
    )

    # 调试选项
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="详细输出 (DEBUG 级别)",
    )

    return parser


def main():
    """主函数"""
    # 加载环境变量
    load_env_config()

    # 解析参数
    parser = create_parser()
    args = parser.parse_args()

    # 合并时间窗口配置
    time_windows = DEFAULT_TIME_WINDOWS.copy()
    if args.time_window:
        time_windows.update(args.time_window)

    # 创建分析配置
    config = AnalysisConfig(
        orders_file=args.orders,
        results_file=args.results,
        notes_file=args.notes,
        output_dir=args.output,
        time_windows=time_windows,
        llm_enabled=args.llm_enabled,
        dry_run=args.dry_run,
        verbose=args.verbose,
    )

    # 运行分析
    try:
        results = run_analysis(config)
        print(f"\n分析完成! 共处理 {len(results)} 位患者的缺口报告。")
        print(f"报告已输出到: {args.output}")
        sys.exit(0)
    except KeyboardInterrupt:
        print("\n分析被用户中断")
        sys.exit(130)
    except Exception as e:
        print(f"\n分析出错: {e}", file=sys.stderr)
        if args.verbose:
            import traceback
            traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
