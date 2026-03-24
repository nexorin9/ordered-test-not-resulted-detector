"""
综合报告生成器 - 检验召回遗漏证据缺口检测器
生成 Markdown 格式和 JSON 格式的分析报告
"""

import json
from datetime import datetime
from typing import List, Dict

from src.data_models import GapAnalysisReport, GapStatistics, GapType, Severity


class ReportGenerator:
    """报告生成器类"""

    def __init__(self):
        self.gap_type_labels = {
            GapType.ORDERED_NOT_PERFORMED: "开了没做",
            GapType.PERFORMED_NOT_RETURNED: "做了没回",
            GapType.RETURNED_NOT_RECORDED: "回了没录",
        }
        self.severity_labels = {
            Severity.CRITICAL: "严重",
            Severity.MAJOR: "主要",
            Severity.MINOR: "轻微",
        }

    def generate_markdown_report(
        self, analyses: List[GapAnalysisReport], stats: GapStatistics
    ) -> str:
        """
        生成 Markdown 格式的报告

        Args:
            analyses: 患者缺口分析报告列表
            stats: 缺口统计数据

        Returns:
            Markdown 格式的报告字符串
        """
        lines = []

        # 标题
        lines.append("# 检验召回遗漏证据缺口分析报告")
        lines.append("")
        lines.append(f"**生成时间**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        lines.append("")

        # 执行摘要
        lines.append(self._generate_executive_summary(stats))
        lines.append("")

        # 缺口类型分布
        lines.append(self._generate_gap_type_distribution(stats))
        lines.append("")

        # 严重性分布
        lines.append(self._generate_severity_distribution(stats))
        lines.append("")

        # 按科室分类的缺口排名 TOP10
        lines.append(self._generate_dept_ranking(analyses))
        lines.append("")

        # 按检验项目分类的缺口排名 TOP10
        lines.append(self._generate_test_code_ranking(analyses))
        lines.append("")

        # 高危患者清单
        lines.append(self._generate_critical_patients(analyses))
        lines.append("")

        # 整改建议
        lines.append(self._generate_recommendations(stats, analyses))
        lines.append("")

        # 患者明细
        lines.append(self._generate_patient_details(analyses))

        return "\n".join(lines)

    def generate_json_report(
        self, analyses: List[GapAnalysisReport], stats: GapStatistics
    ) -> str:
        """
        生成 JSON 格式的报告

        Args:
            analyses: 患者缺口分析报告列表
            stats: 缺口统计数据

        Returns:
            JSON 格式的报告字符串
        """
        report_data = {
            "generated_at": datetime.now().isoformat(),
            "statistics": {
                "total_gaps": stats.total_gaps,
                "by_type": stats.by_type,
                "by_severity": stats.by_severity,
                "avg_impact_score": round(stats.avg_impact_score, 2),
                "affected_patients_count": stats.affected_patients_count,
                "critical_gaps_count": stats.critical_gaps_count,
                "major_gaps_count": stats.major_gaps_count,
                "minor_gaps_count": stats.minor_gaps_count,
            },
            "patients": [],
        }

        for analysis in analyses:
            patient_data = {
                "patient_id": analysis.patient_id,
                "patient_name": analysis.patient_name or "未知",
                "primary_diagnosis": analysis.primary_diagnosis or "未知",
                "admission_time": analysis.admission_time.isoformat() if analysis.admission_time else None,
                "discharge_time": analysis.discharge_time.isoformat() if analysis.discharge_time else None,
                "diagnosis_impact_score": round(analysis.diagnosis_impact_score, 2),
                "affected_diagnoses": analysis.affected_diagnoses,
                "gaps_count": len(analysis.gaps),
                "gaps": [
                    {
                        "gap_id": gap.gap_id,
                        "gap_type": gap.gap_type.value if isinstance(gap.gap_type, GapType) else gap.gap_type,
                        "gap_type_label": self.gap_type_labels.get(gap.gap_type, str(gap.gap_type)),
                        "test_code": gap.test_code or "未知",
                        "test_name": gap.test_name or "未知",
                        "order_time": gap.order_time.isoformat() if gap.order_time else None,
                        "expected_result_time": gap.expected_result_time.isoformat() if gap.expected_result_time else None,
                        "severity": gap.severity.value if isinstance(gap.severity, Severity) else gap.severity,
                        "severity_label": self.severity_labels.get(gap.severity, str(gap.severity)),
                        "dept_code": gap.dept_code or "未知",
                    }
                    for gap in analysis.gaps
                ],
                "recommendations": analysis.recommendations,
            }
            report_data["patients"].append(patient_data)

        return json.dumps(report_data, ensure_ascii=False, indent=2)

    def _generate_executive_summary(self, stats: GapStatistics) -> str:
        """生成执行摘要"""
        lines = []
        lines.append("## 执行摘要")
        lines.append("")

        # 整体统计
        lines.append(f"- **缺口总数**: {stats.total_gaps} 个")
        lines.append(f"- **受影响患者数**: {stats.affected_patients_count} 人")
        lines.append(f"- **平均诊断影响评分**: {stats.avg_impact_score:.2f}/10")
        lines.append("")

        # 严重性概览
        critical_pct = (
            f"{stats.critical_gaps_count / stats.total_gaps * 100:.1f}%"
            if stats.total_gaps > 0
            else "0%"
        )
        major_pct = (
            f"{stats.major_gaps_count / stats.total_gaps * 100:.1f}%"
            if stats.total_gaps > 0
            else "0%"
        )
        minor_pct = (
            f"{stats.minor_gaps_count / stats.total_gaps * 100:.1f}%"
            if stats.total_gaps > 0
            else "0%"
        )

        lines.append(f"- **严重缺口(critical)**: {stats.critical_gaps_count} 个 ({critical_pct})")
        lines.append(f"- **主要缺口(major)**: {stats.major_gaps_count} 个 ({major_pct})")
        lines.append(f"- **轻微缺口(minor)**: {stats.minor_gaps_count} 个 ({minor_pct})")

        return "\n".join(lines)

    def _generate_gap_type_distribution(self, stats: GapStatistics) -> str:
        """生成缺口类型分布（文字版柱状图）"""
        lines = []
        lines.append("## 缺口类型分布")
        lines.append("")

        gap_types = [
            (GapType.ORDERED_NOT_PERFORMED, "开了没做"),
            (GapType.PERFORMED_NOT_RETURNED, "做了没回"),
            (GapType.RETURNED_NOT_RECORDED, "回了没录"),
        ]

        max_count = max(stats.by_type.values()) if stats.by_type else 1

        for gap_type, label in gap_types:
            type_key = gap_type.value if isinstance(gap_type, GapType) else gap_type
            count = stats.by_type.get(type_key, 0)
            bar_length = int(count / max_count * 30) if max_count > 0 else 0
            bar = "█" * bar_length
            pct = f"{count / stats.total_gaps * 100:.1f}%" if stats.total_gaps > 0 else "0%"
            lines.append(f"- **{label}**: {count} 个 {bar} ({pct})")

        return "\n".join(lines)

    def _generate_severity_distribution(self, stats: GapStatistics) -> str:
        """生成严重性分布（文字版饼图）"""
        lines = []
        lines.append("## 严重性分布")
        lines.append("")

        severities = [
            (Severity.CRITICAL, "严重(critical)", "🔴"),
            (Severity.MAJOR, "主要(major)", "🟠"),
            (Severity.MINOR, "轻微(minor)", "🟡"),
        ]

        if stats.total_gaps > 0:
            for severity, label, emoji in severities:
                severity_key = severity.value if isinstance(severity, Severity) else severity
                count = stats.by_severity.get(severity_key, 0)
                pct = count / stats.total_gaps * 100
                bar_length = int(pct / 10)
                bar = "▓" * bar_length + "░" * (10 - bar_length)
                lines.append(f"- {emoji} **{label}**: {count} 个 [{bar}] {pct:.1f}%")
        else:
            lines.append("* 无缺口记录 *")

        return "\n".join(lines)

    def _generate_dept_ranking(self, analyses: List[GapAnalysisReport]) -> str:
        """生成按科室分类的缺口排名 TOP10"""
        lines = []
        lines.append("## 按科室分类的缺口排名 TOP10")
        lines.append("")

        # 统计各科室缺口数
        dept_counts: Dict[str, int] = {}
        for analysis in analyses:
            for gap in analysis.gaps:
                dept = gap.dept_code or "未知科室"
                dept_counts[dept] = dept_counts.get(dept, 0) + 1

        # 排序并取 TOP10
        sorted_depts = sorted(dept_counts.items(), key=lambda x: x[1], reverse=True)[:10]

        if sorted_depts:
            lines.append("| 排名 | 科室代码 | 缺口数 |")
            lines.append("|------|----------|--------|")
            for i, (dept, count) in enumerate(sorted_depts, 1):
                lines.append(f"| {i} | {dept} | {count} |")
        else:
            lines.append("* 无科室数据 *")

        return "\n".join(lines)

    def _generate_test_code_ranking(self, analyses: List[GapAnalysisReport]) -> str:
        """生成按检验项目分类的缺口排名 TOP10"""
        lines = []
        lines.append("## 按检验项目分类的缺口排名 TOP10")
        lines.append("")

        # 统计各检验项目缺口数
        test_counts: Dict[str, Dict[str, int]] = {}
        for analysis in analyses:
            for gap in analysis.gaps:
                test_code = gap.test_code or "未知"
                test_name = gap.test_name or "未知"
                if test_code not in test_counts:
                    test_counts[test_code] = {"name": test_name, "count": 0}
                test_counts[test_code]["count"] += 1

        # 排序并取 TOP10
        sorted_tests = sorted(test_counts.items(), key=lambda x: x[1]["count"], reverse=True)[:10]

        if sorted_tests:
            lines.append("| 排名 | 检验项目代码 | 检验项目名称 | 缺口数 |")
            lines.append("|------|--------------|--------------|--------|")
            for i, (test_code, info) in enumerate(sorted_tests, 1):
                lines.append(f"| {i} | {test_code} | {info['name']} | {info['count']} |")
        else:
            lines.append("* 无检验项目数据 *")

        return "\n".join(lines)

    def _generate_critical_patients(self, analyses: List[GapAnalysisReport]) -> str:
        """生成高危患者清单"""
        lines = []
        lines.append("## 高危患者清单（critical 缺口）")
        lines.append("")

        # 筛选有 critical 缺口的患者
        critical_patients = []
        for analysis in analyses:
            critical_gaps = [g for g in analysis.gaps if g.severity == Severity.CRITICAL]
            if critical_gaps:
                critical_patients.append((analysis, critical_gaps))

        # 按 critical 缺口数排序
        critical_patients.sort(key=lambda x: len(x[1]), reverse=True)

        if critical_patients:
            lines.append("| 患者ID | 患者姓名 | 主要诊断 | critical缺口数 | 诊断影响评分 |")
            lines.append("|--------|----------|----------|---------------|--------------|")
            for analysis, gaps in critical_patients:
                lines.append(
                    f"| {analysis.patient_id} | {analysis.patient_name or '未知'} | "
                    f"{analysis.primary_diagnosis or '未知'} | {len(gaps)} | "
                    f"{analysis.diagnosis_impact_score:.1f} |"
                )
            lines.append("")
            lines.append("**建议**: 以上患者存在 critical 级别缺口，建议优先处理并复核病历记录。")
        else:
            lines.append("* 无 critical 级别缺口 *")

        return "\n".join(lines)

    def _generate_recommendations(
        self, stats: GapStatistics, analyses: List[GapAnalysisReport]
    ) -> str:
        """生成整改建议"""
        lines = []
        lines.append("## 整改建议")
        lines.append("")

        recommendations = []

        # 基于缺口的总体情况
        if stats.critical_gaps_count > 0:
            recommendations.append(
                f"1. **优先处理 critical 级别缺口**: 现有 {stats.critical_gaps_count} 个严重缺口，"
                "涉及患者诊断证据链完整性，建议医务科优先复核。",
            )

        if stats.major_gaps_count > 5:
            recommendations.append(
                f"2. **关注主要级别缺口**: 现有 {stats.major_gaps_count} 个主要缺口，"
                "建议相关科室核查检验流程是否存在瓶颈。",
            )

        # 基于缺口类型
        ordered_not_performed_count = stats.by_type.get(
            GapType.ORDERED_NOT_PERFORMED.value
            if isinstance(GapType.ORDERED_NOT_PERFORMED, GapType)
            else "ordered_not_performed",
            0,
        )
        performed_not_returned_count = stats.by_type.get(
            GapType.PERFORMED_NOT_RETURNED.value
            if isinstance(GapType.PERFORMED_NOT_RETURNED, GapType)
            else "performed_not_returned",
            0,
        )
        returned_not_recorded_count = stats.by_type.get(
            GapType.RETURNED_NOT_RECORDED.value
            if isinstance(GapType.RETURNED_NOT_RECORDED, GapType)
            else "returned_not_recorded",
            0,
        )

        if ordered_not_performed_count > 0:
            recommendations.append(
                f"3. **核查'开了没做'情况**: {ordered_not_performed_count} 个医嘱未执行，"
                "建议核查科室是否已执行医嘱或已取消。",
            )

        if performed_not_returned_count > 0:
            recommendations.append(
                f"4. **跟进'做了没回'检验**: {performed_not_returned_count} 个检验已执行但结果未返回，"
                "建议联系检验科查明确认结果状态。",
            )

        if returned_not_recorded_count > 0:
            recommendations.append(
                f"5. **完善'回了没录'病历**: {returned_not_recorded_count} 个检验结果已返回但未录入病历，"
                "建议相关科室补录检验结果。",
            )

        # 基于高危科室
        dept_gaps: Dict[str, int] = {}
        for analysis in analyses:
            for gap in analysis.gaps:
                dept = gap.dept_code or "未知"
                dept_gaps[dept] = dept_gaps.get(dept, 0) + 1

        if dept_gaps:
            top_dept = max(dept_gaps.items(), key=lambda x: x[1])
            if top_dept[1] >= 3:
                recommendations.append(
                    f"6. **重点关注科室 {top_dept[0]}**: 该科室缺口数 ({top_dept[1]}) 最多，"
                    "建议科室质控员核查检验流程。",
                )

        # 通用建议
        if stats.total_gaps > 10:
            recommendations.append(
                "7. **建议建立长效机制**: 缺口总数较多，建议医务科建立检验召回定期巡查机制，"
                "减少类似情况发生。",
            )

        if not recommendations:
            recommendations.append("* 当前缺口情况总体可控，建议持续监测。*")

        lines.extend(recommendations)
        return "\n".join(lines)

    def _generate_patient_details(self, analyses: List[GapAnalysisReport]) -> str:
        """生成患者明细"""
        lines = []
        lines.append("## 患者明细")
        lines.append("")

        if not analyses:
            lines.append("* 无患者数据 *")
            return "\n".join(lines)

        for analysis in analyses:
            lines.append(f"### 患者: {analysis.patient_id}")
            if analysis.patient_name:
                lines.append(f"- **姓名**: {analysis.patient_name}")
            if analysis.primary_diagnosis:
                lines.append(f"- **主要诊断**: {analysis.primary_diagnosis}")
            if analysis.admission_time:
                lines.append(f"- **入院时间**: {analysis.admission_time.strftime('%Y-%m-%d %H:%M')}")
            if analysis.discharge_time:
                lines.append(f"- **出院时间**: {analysis.discharge_time.strftime('%Y-%m-%d %H:%M')}")
            lines.append(f"- **诊断影响评分**: {analysis.diagnosis_impact_score:.1f}/10")
            lines.append(f"- **缺口数量**: {len(analysis.gaps)} 个")
            lines.append("")

            if analysis.gaps:
                lines.append("**缺口明细**:")
                lines.append("")
                lines.append(
                    "| 类型 | 检验项目 | 严重性 | 开单时间 | 科室 |"
                )
                lines.append(
                    "|------|----------|--------|----------|------|"
                )
                for gap in analysis.gaps:
                    gap_type_label = self.gap_type_labels.get(gap.gap_type, str(gap.gap_type))
                    severity_label = self.severity_labels.get(gap.severity, str(gap.severity))
                    order_time = gap.order_time.strftime("%m-%d %H:%M") if gap.order_time else "未知"
                    test_name = gap.test_name or gap.test_code or "未知"
                    dept = gap.dept_code or "未知"
                    lines.append(
                        f"| {gap_type_label} | {test_name} | {severity_label} | {order_time} | {dept} |"
                    )
                lines.append("")
            else:
                lines.append("* 该患者无证据缺口 *")
                lines.append("")

            if analysis.recommendations:
                lines.append("**整改建议**:")
                for rec in analysis.recommendations:
                    lines.append(f"- {rec}")
                lines.append("")

            lines.append("---")
            lines.append("")

        return "\n".join(lines)
