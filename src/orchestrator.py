"""
主分析流程 orchestrator - 检验召回遗漏证据缺口检测器
串联：数据加载→时间轴构建→缺口检测→严重性评估→LLM评估→报告生成
"""

import signal
import sys
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Any

from loguru import logger

from src.data_loader import HisDataLoader
from src.data_models import (
    PatientOrder,
    LabResult,
    ClinicalNote,
    TimelineEvent,
    EvidenceGap,
    GapAnalysisReport,
    GapStatistics,
    GapType,
    Severity,
)
from src.timeline_builder import PatientTimelineBuilder
from src.gap_detector import GapDetector
from src.severity_assessor import SeverityAssessor
from src.llm_evaluator import LlmEvaluator
from src.report_generator import ReportGenerator


# 移除默认的 loguru handler，重新配置
logger.remove()
logger.add(
    sys.stderr,
    format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <level>{message}</level>",
    level="INFO",
)


@dataclass
class AnalysisConfig:
    """分析配置数据类"""
    orders_file: str = ""
    results_file: str = ""
    notes_file: str = ""
    output_dir: str = "./output"
    time_windows: Dict[str, int] = field(default_factory=lambda: {
        "ordered_not_performed": 24,
        "performed_not_returned": 48,
        "returned_not_recorded": 24,
    })
    llm_enabled: bool = True
    dry_run: bool = False
    verbose: bool = False

    def __post_init__(self):
        if self.verbose:
            logger.remove()
            logger.add(
                sys.stderr,
                format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <level>{message}</level>",
                level="DEBUG",
            )


class KeyboardInterruptError(Exception):
    """用户中断异常"""
    pass


class AnalyzerOrchestrator:
    """主分析流程 orchestrator"""

    def __init__(self, config: AnalysisConfig):
        """
        初始化 orchestrator

        Args:
            config: 分析配置
        """
        self.config = config
        self._interrupted = False

        # 注册信号处理器（用于 Ctrl+C 中断）
        self._setup_signal_handler()

        # 初始化各组件
        self.data_loader = HisDataLoader()
        self.timeline_builder = PatientTimelineBuilder()
        self.gap_detector = GapDetector(time_windows=config.time_windows)
        self.severity_assessor = SeverityAssessor()
        self.llm_evaluator = LlmEvaluator(dry_run=config.dry_run) if config.llm_enabled else None
        self.report_generator = ReportGenerator()

        # 中间结果存储
        self.orders: List[PatientOrder] = []
        self.results: List[LabResult] = []
        self.notes: List[ClinicalNote] = []
        self.timelines: Dict[str, List[TimelineEvent]] = {}
        self.all_gaps: List[EvidenceGap] = []
        self.analyses: List[GapAnalysisReport] = []
        self.stats: Optional[GapStatistics] = None

    def _setup_signal_handler(self):
        """设置信号处理器"""
        def signal_handler(signum, frame):
            self._interrupted = True
            logger.warning("检测到中断信号，正在清理...")
            raise KeyboardInterruptError("用户中断分析流程")

        signal.signal(signal.SIGINT, signal_handler)
        if sys.platform != "win32":
            signal.signal(signal.SIGTERM, signal_handler)

    def run(self) -> List[GapAnalysisReport]:
        """
        运行完整分析流程

        Returns:
            List[GapAnalysisReport]: 患者缺口分析报告列表
        """
        try:
            logger.info("=" * 60)
            logger.info("检验召回遗漏证据缺口分析 - 开始")
            logger.info("=" * 60)

            # 阶段1：数据加载
            logger.info("【阶段1/6】加载数据...")
            self._load_data()
            logger.info(f"  - 医嘱记录: {len(self.orders)} 条")
            logger.info(f"  - 检验结果: {len(self.results)} 条")
            logger.info(f"  - 病历记录: {len(self.notes)} 条")

            if self._interrupted:
                raise KeyboardInterruptError()

            # 阶段2：构建时间轴
            logger.info("【阶段2/6】构建患者时间轴...")
            self._build_timelines()
            logger.info(f"  - 构建时间轴患者数: {len(self.timelines)}")

            if self._interrupted:
                raise KeyboardInterruptError()

            # 阶段3：检测缺口
            logger.info("【阶段3/6】检测证据缺口...")
            self._detect_gaps()
            logger.info(f"  - 检测到缺口总数: {len(self.all_gaps)}")

            if self._interrupted:
                raise KeyboardInterruptError()

            # 阶段4：评估严重性
            logger.info("【阶段4/6】评估缺口严重性...")
            self._assess_severity()
            severity_summary = self.severity_assessor.get_severity_summary(self.all_gaps)
            logger.info(f"  - critical: {severity_summary.get('critical', 0)}")
            logger.info(f"  - major: {severity_summary.get('major', 0)}")
            logger.info(f"  - minor: {severity_summary.get('minor', 0)}")

            if self._interrupted:
                raise KeyboardInterruptError()

            # 阶段5：LLM评估
            if self.config.llm_enabled:
                logger.info("【阶段5/6】LLM评估缺口影响...")
                if self.config.dry_run:
                    logger.info("  - dry_run 模式，跳过真实 LLM 调用")
                self._evaluate_impact()
            else:
                logger.info("【阶段5/6】跳过 LLM 评估（已禁用）")

            if self._interrupted:
                raise KeyboardInterruptError()

            # 阶段6：生成报告
            logger.info("【阶段6/6】生成分析报告...")
            self._generate_reports()

            logger.info("=" * 60)
            logger.info("分析完成!")
            logger.info("=" * 60)

            return self.analyses

        except KeyboardInterruptError:
            logger.warning("分析流程被用户中断")
            raise
        except Exception as e:
            logger.error(f"分析流程出错: {e}")
            raise

    def _load_data(self):
        """加载数据"""
        # HisDataLoader 初始化时不设置 base_path，让相对路径相对于 cwd 解析
        self.data_loader = HisDataLoader()

        self.orders = self.data_loader.load_orders(self.config.orders_file)
        self.results = self.data_loader.load_results(self.config.results_file)
        self.notes = self.data_loader.load_clinical_notes(self.config.notes_file)

    def _build_timelines(self):
        """构建所有患者的时间轴"""
        self.timelines = self.timeline_builder.build_all_timelines(
            self.orders, self.results, self.notes
        )

    def _detect_gaps(self):
        """检测所有患者的证据缺口"""
        self.all_gaps = []

        for patient_id, timeline in self.timelines.items():
            gaps = self.gap_detector.detect_gaps(timeline)
            self.all_gaps.extend(gaps)

        logger.debug(f"检测到 {len(self.all_gaps)} 个缺口")

    def _assess_severity(self):
        """评估缺口严重性"""
        # 构建患者ID到病历内容的映射
        clinical_notes_map: Dict[str, str] = {}
        for note in self.notes:
            if note.patient_id not in clinical_notes_map:
                clinical_notes_map[note.patient_id] = ""
            clinical_notes_map[note.patient_id] += f"\n{note.content}"

        # 批量评估严重性
        self.all_gaps = self.severity_assessor.assess_batch(
            self.all_gaps, clinical_notes_map
        )

    def _evaluate_impact(self):
        """使用 LLM 评估缺口影响"""
        if not self.llm_evaluator:
            return

        # 构建患者ID到病历内容的映射
        clinical_notes_map: Dict[str, str] = {}
        for note in self.notes:
            if note.patient_id not in clinical_notes_map:
                clinical_notes_map[note.patient_id] = ""
            clinical_notes_map[note.patient_id] += f"\n{note.content}"

        # 构建每个患者的缺口列表和病历摘要
        patient_gaps: Dict[str, List[EvidenceGap]] = {}
        patient_notes: Dict[str, str] = {}
        patient_info: Dict[str, Dict[str, Any]] = {}

        for gap in self.all_gaps:
            if gap.patient_id not in patient_gaps:
                patient_gaps[gap.patient_id] = []
                patient_notes[gap.patient_id] = clinical_notes_map.get(gap.patient_id, "")
            patient_gaps[gap.patient_id].append(gap)

        # 获取患者基本信息（从病历）
        for note in self.notes:
            if note.patient_id not in patient_info:
                patient_info[note.patient_id] = {
                    "patient_name": None,
                    "admission_time": note.admission_time,
                    "discharge_time": note.discharge_time,
                    "primary_diagnosis": note.primary_diagnosis,
                }

        # 批量评估
        all_gap_ids = [gap.gap_id for gap in self.all_gaps]
        total = len(all_gap_ids)

        def progress_callback(current: int, total: int, message: str):
            logger.info(f"  - 评估进度: {current}/{total} - {message}")

        evaluations = self.llm_evaluator.evaluate_batch(
            self.all_gaps,
            clinical_notes_map,
            progress_callback=progress_callback if total > 0 else None,
        )

        # 按患者分组生成报告
        self.analyses = []
        gap_idx = 0

        for patient_id, gaps in patient_gaps.items():
            _patient_note = patient_notes.get(patient_id, "")
            info = patient_info.get(patient_id, {})

            # 收集该患者的评估结果
            patient_evaluations = evaluations[gap_idx:gap_idx + len(gaps)]
            gap_idx += len(gaps)

            # 计算该患者的平均影响评分
            if patient_evaluations:
                avg_score = sum(
                    e.impact_score for e in patient_evaluations
                ) / len(patient_evaluations)
                all_recommendations = []
                all_affected_diagnoses = set()
                for e in patient_evaluations:
                    all_affected_diagnoses.update(e.affected_diagnoses)
                    all_recommendations.extend(e.recommendations)
            else:
                avg_score = 0.0
                all_recommendations = []
                all_affected_diagnoses = set()

            # 生成该患者的报告
            report = GapAnalysisReport(
                report_id=f"rpt_{uuid.uuid4().hex[:12]}",
                patient_id=patient_id,
                gaps=gaps,
                diagnosis_impact_score=avg_score,
                affected_diagnoses=list(all_affected_diagnoses),
                recommendations=list(set(all_recommendations)),  # 去重
                patient_name=info.get("patient_name"),
                admission_time=info.get("admission_time"),
                discharge_time=info.get("discharge_time"),
                primary_diagnosis=info.get("primary_diagnosis"),
            )
            self.analyses.append(report)

        # 计算统计数据
        self._calculate_statistics()

    def _calculate_statistics(self):
        """计算统计数据"""
        if not self.all_gaps:
            self.stats = GapStatistics(
                total_gaps=0,
                by_type={},
                by_severity={},
                avg_impact_score=0.0,
                affected_patients_count=len(self.analyses),
            )
            return

        # 按类型统计
        by_type: Dict[str, int] = {}
        for gap in self.all_gaps:
            type_key = gap.gap_type.value if isinstance(gap.gap_type, GapType) else str(gap.gap_type)
            by_type[type_key] = by_type.get(type_key, 0) + 1

        # 按严重性统计
        by_severity: Dict[str, int] = {}
        for gap in self.all_gaps:
            sev_key = gap.severity.value if isinstance(gap.severity, Severity) else str(gap.severity)
            by_severity[sev_key] = by_severity.get(sev_key, 0) + 1

        # 计算平均影响评分
        avg_impact = sum(a.diagnosis_impact_score for a in self.analyses) / len(self.analyses) if self.analyses else 0.0

        self.stats = GapStatistics(
            total_gaps=len(self.all_gaps),
            by_type=by_type,
            by_severity=by_severity,
            avg_impact_score=avg_impact,
            affected_patients_count=len(self.analyses),
            critical_gaps_count=by_severity.get("critical", 0),
            major_gaps_count=by_severity.get("major", 0),
            minor_gaps_count=by_severity.get("minor", 0),
        )

    def _generate_reports(self):
        """生成报告文件"""
        # 确保输出目录存在
        output_path = Path(self.config.output_dir)
        output_path.mkdir(parents=True, exist_ok=True)

        # 计算统计数据
        self._calculate_statistics()

        # 生成 Markdown 报告
        md_report = self.report_generator.generate_markdown_report(
            self.analyses, self.stats
        )
        md_path = output_path / "report.md"
        with open(md_path, "w", encoding="utf-8") as f:
            f.write(md_report)
        logger.info(f"  - Markdown 报告已生成: {md_path}")

        # 生成 JSON 报告
        json_report = self.report_generator.generate_json_report(
            self.analyses, self.stats
        )
        json_path = output_path / "report.json"
        with open(json_path, "w", encoding="utf-8") as f:
            f.write(json_report)
        logger.info(f"  - JSON 报告已生成: {json_path}")

    def get_statistics(self) -> GapStatistics:
        """获取统计数据"""
        if self.stats is None:
            self._calculate_statistics()
        return self.stats


def run_analysis(config: AnalysisConfig) -> List[GapAnalysisReport]:
    """
    运行分析的便捷函数

    Args:
        config: 分析配置

    Returns:
        List[GapAnalysisReport]: 患者缺口分析报告列表
    """
    orchestrator = AnalyzerOrchestrator(config)
    return orchestrator.run()
