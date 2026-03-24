"""
端到端测试：报告生成器
测试 report_generator.py 的 Markdown 和 JSON 报告生成功能
"""

import sys
import json
from pathlib import Path
from datetime import datetime, timedelta

import pytest

# 添加 src 目录到 Python 路径
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from report_generator import ReportGenerator
from data_models import (
    EvidenceGap,
    GapAnalysisReport,
    GapStatistics,
    GapType,
    Severity,
)


# ==================== 共享 Fixture ====================

@pytest.fixture
def generator():
    """创建报告生成器实例"""
    return ReportGenerator()


@pytest.fixture
def sample_gaps():
    """创建示例缺口列表"""
    return [
        EvidenceGap(
            gap_id="GAP_001",
            patient_id="P001",
            order_id="ORD_001",
            gap_type=GapType.ORDERED_NOT_PERFORMED,
            order_time=datetime.now() - timedelta(hours=48),
            expected_result_time=None,
            severity=Severity.CRITICAL,
            test_code="TNT",
            test_name="肌钙蛋白I",
            dept_code="ICU01",
        ),
        EvidenceGap(
            gap_id="GAP_002",
            patient_id="P001",
            order_id="ORD_002",
            gap_type=GapType.PERFORMED_NOT_RETURNED,
            order_time=datetime.now() - timedelta(hours=72),
            expected_result_time=datetime.now() - timedelta(hours=24),
            severity=Severity.MAJOR,
            test_code="AFP",
            test_name="甲胎蛋白",
            dept_code="ICU01",
        ),
        EvidenceGap(
            gap_id="GAP_003",
            patient_id="P002",
            order_id="ORD_003",
            gap_type=GapType.RETURNED_NOT_RECORDED,
            order_time=datetime.now() - timedelta(hours=96),
            expected_result_time=datetime.now() - timedelta(hours=48),
            severity=Severity.MINOR,
            test_code="RBC",
            test_name="红细胞计数",
            dept_code="CARD01",
        ),
        EvidenceGap(
            gap_id="GAP_004",
            patient_id="P002",
            order_id="ORD_004",
            gap_type=GapType.ORDERED_NOT_PERFORMED,
            order_time=datetime.now() - timedelta(hours=36),
            severity=Severity.MAJOR,
            test_code="ALT",
            test_name="谷丙转氨酶",
            dept_code="CARD01",
        ),
        EvidenceGap(
            gap_id="GAP_005",
            patient_id="P003",
            order_id="ORD_005",
            gap_type=GapType.PERFORMED_NOT_RETURNED,
            order_time=datetime.now() - timedelta(hours=96),
            expected_result_time=datetime.now() - timedelta(hours=48),
            severity=Severity.CRITICAL,
            test_code="DDI",
            test_name="D-二聚体",
            dept_code="NEURO01",
        ),
    ]


@pytest.fixture
def sample_analyses(sample_gaps):
    """创建示例分析报告列表"""
    return [
        GapAnalysisReport(
            report_id="RPT_001",
            patient_id="P001",
            gaps=[g for g in sample_gaps if g.patient_id == "P001"],
            diagnosis_impact_score=8.5,
            affected_diagnoses=["急性冠脉综合征", "肝功能异常"],
            recommendations=[
                "立即完善心肌标志物复查",
                "追踪AFP结果回报",
            ],
            patient_name="患者A",
            admission_time=datetime.now() - timedelta(days=7),
            discharge_time=None,
            primary_diagnosis="急性冠脉综合征",
        ),
        GapAnalysisReport(
            report_id="RPT_002",
            patient_id="P002",
            gaps=[g for g in sample_gaps if g.patient_id == "P002"],
            diagnosis_impact_score=5.0,
            affected_diagnoses=["贫血查因"],
            recommendations=[
                "完善贫血相关检查",
            ],
            patient_name="患者B",
            admission_time=datetime.now() - timedelta(days=3),
            discharge_time=datetime.now() - timedelta(days=1),
            primary_diagnosis="贫血查因",
        ),
        GapAnalysisReport(
            report_id="RPT_003",
            patient_id="P003",
            gaps=[g for g in sample_gaps if g.patient_id == "P003"],
            diagnosis_impact_score=9.0,
            affected_diagnoses=["肺栓塞待排除"],
            recommendations=[
                "立即完善凝血功能检查",
                "追踪D-二聚体结果",
            ],
            patient_name="患者C",
            admission_time=datetime.now() - timedelta(days=2),
            discharge_time=None,
            primary_diagnosis="肺栓塞待排除",
        ),
    ]


@pytest.fixture
def sample_stats(sample_gaps):
    """创建示例统计数据"""
    return GapStatistics(
        total_gaps=len(sample_gaps),
        by_type={
            "ordered_not_performed": 2,
            "performed_not_returned": 2,
            "returned_not_recorded": 1,
        },
        by_severity={
            "critical": 2,
            "major": 2,
            "minor": 1,
        },
        avg_impact_score=7.5,
        affected_patients_count=3,
        critical_gaps_count=2,
        major_gaps_count=2,
        minor_gaps_count=1,
    )


# ==================== 测试 Markdown 报告生成 ====================

class TestMarkdownReportGeneration:
    """测试 Markdown 报告生成"""

    def test_markdown_report_contains_title(self, generator, sample_analyses, sample_stats):
        """测试 Markdown 报告包含标题"""
        report = generator.generate_markdown_report(sample_analyses, sample_stats)

        assert "检验召回遗漏证据缺口分析报告" in report
        assert "生成时间" in report
        print("Markdown报告标题测试通过")

    def test_markdown_report_contains_executive_summary(self, generator, sample_analyses, sample_stats):
        """测试 Markdown 报告包含执行摘要"""
        report = generator.generate_markdown_report(sample_analyses, sample_stats)

        assert "## 执行摘要" in report
        assert "**缺口总数**" in report
        assert "**受影响患者数**" in report
        assert "**平均诊断影响评分**" in report
        assert "**严重缺口(critical)**" in report or "严重" in report
        print("Markdown报告执行摘要测试通过")

    def test_markdown_report_contains_gap_type_distribution(self, generator, sample_analyses, sample_stats):
        """测试 Markdown 报告包含缺口类型分布"""
        report = generator.generate_markdown_report(sample_analyses, sample_stats)

        assert "## 缺口类型分布" in report
        assert "开了没做" in report
        assert "做了没回" in report
        assert "回了没录" in report
        print("Markdown报告缺口类型分布测试通过")

    def test_markdown_report_contains_severity_distribution(self, generator, sample_analyses, sample_stats):
        """测试 Markdown 报告包含严重性分布"""
        report = generator.generate_markdown_report(sample_analyses, sample_stats)

        assert "## 严重性分布" in report
        assert "critical" in report.lower() or "严重" in report
        assert "major" in report.lower() or "主要" in report
        assert "minor" in report.lower() or "轻微" in report
        print("Markdown报告严重性分布测试通过")

    def test_markdown_report_contains_dept_ranking(self, generator, sample_analyses, sample_stats):
        """测试 Markdown 报告包含科室排名"""
        report = generator.generate_markdown_report(sample_analyses, sample_stats)

        assert "## 按科室分类的缺口排名 TOP10" in report
        assert "ICU01" in report or "CARD01" in report or "NEURO01" in report
        print("Markdown报告科室排名测试通过")

    def test_markdown_report_contains_test_code_ranking(self, generator, sample_analyses, sample_stats):
        """测试 Markdown 报告包含检验项目排名"""
        report = generator.generate_markdown_report(sample_analyses, sample_stats)

        assert "## 按检验项目分类的缺口排名 TOP10" in report
        assert "TNT" in report or "AFP" in report or "RBC" in report
        print("Markdown报告检验项目排名测试通过")

    def test_markdown_report_contains_critical_patients(self, generator, sample_analyses, sample_stats):
        """测试 Markdown 报告包含高危患者清单"""
        report = generator.generate_markdown_report(sample_analyses, sample_stats)

        assert "## 高危患者清单（critical 缺口）" in report
        # P001 和 P003 有 critical 缺口
        assert "P001" in report or "P003" in report
        print("Markdown报告高危患者清单测试通过")

    def test_markdown_report_contains_recommendations(self, generator, sample_analyses, sample_stats):
        """测试 Markdown 报告包含整改建议"""
        report = generator.generate_markdown_report(sample_analyses, sample_stats)

        assert "## 整改建议" in report
        # 应该有基于缺口的建议
        assert "critical" in report.lower() or "优先" in report
        print("Markdown报告整改建议测试通过")

    def test_markdown_report_contains_patient_details(self, generator, sample_analyses, sample_stats):
        """测试 Markdown 报告包含患者明细"""
        report = generator.generate_markdown_report(sample_analyses, sample_stats)

        assert "## 患者明细" in report
        # 应该包含患者ID
        assert "P001" in report or "P002" in report or "P003" in report
        print("Markdown报告患者明细测试通过")


# ==================== 测试 JSON 报告生成 ====================

class TestJsonReportGeneration:
    """测试 JSON 报告生成"""

    def test_json_report_is_valid_json(self, generator, sample_analyses, sample_stats):
        """测试 JSON 报告是有效的 JSON"""
        json_str = generator.generate_json_report(sample_analyses, sample_stats)

        # 应该能解析为 Python 对象
        data = json.loads(json_str)
        assert isinstance(data, dict)
        print("JSON报告有效性测试通过")

    def test_json_report_contains_required_fields(self, generator, sample_analyses, sample_stats):
        """测试 JSON 报告包含必需字段"""
        json_str = generator.generate_json_report(sample_analyses, sample_stats)
        data = json.loads(json_str)

        assert "generated_at" in data
        assert "statistics" in data
        assert "patients" in data
        print("JSON报告必需字段测试通过")

    def test_json_report_statistics_fields(self, generator, sample_analyses, sample_stats):
        """测试 JSON 报告统计信息字段"""
        json_str = generator.generate_json_report(sample_analyses, sample_stats)
        data = json.loads(json_str)
        stats = data["statistics"]

        assert stats["total_gaps"] == 5
        assert "by_type" in stats
        assert "by_severity" in stats
        assert "avg_impact_score" in stats
        assert "affected_patients_count" in stats
        assert "critical_gaps_count" in stats
        assert "major_gaps_count" in stats
        assert "minor_gaps_count" in stats
        print("JSON报告统计信息字段测试通过")

    def test_json_report_patient_fields(self, generator, sample_analyses, sample_stats):
        """测试 JSON 报告患者信息字段"""
        json_str = generator.generate_json_report(sample_analyses, sample_stats)
        data = json.loads(json_str)

        assert len(data["patients"]) == 3

        for patient in data["patients"]:
            assert "patient_id" in patient
            assert "diagnosis_impact_score" in patient
            assert "gaps_count" in patient
            assert "gaps" in patient
            print(f"患者 {patient['patient_id']} 字段测试通过")

    def test_json_report_gap_fields(self, generator, sample_analyses, sample_stats):
        """测试 JSON 报告缺口信息字段"""
        json_str = generator.generate_json_report(sample_analyses, sample_stats)
        data = json.loads(json_str)

        for patient in data["patients"]:
            for gap in patient["gaps"]:
                assert "gap_id" in gap
                assert "gap_type" in gap
                assert "gap_type_label" in gap
                assert "test_code" in gap
                assert "test_name" in gap
                assert "severity" in gap
                assert "severity_label" in gap
                assert "dept_code" in gap
                print(f"缺口 {gap['gap_id']} 字段测试通过")


# ==================== 测试报告数据完整性 ====================

class TestReportDataIntegrity:
    """测试报告数据完整性"""

    def test_markdown_report_data_matches_stats(self, generator, sample_analyses, sample_stats):
        """测试 Markdown 报告数据与统计数据一致"""
        report = generator.generate_markdown_report(sample_analyses, sample_stats)

        # 缺口总数应匹配
        assert str(sample_stats.total_gaps) in report
        # 受影响患者数应匹配
        assert str(sample_stats.affected_patients_count) in report
        print("Markdown报告数据一致性测试通过")

    def test_json_report_data_matches_stats(self, generator, sample_analyses, sample_stats):
        """测试 JSON 报告数据与统计数据一致"""
        json_str = generator.generate_json_report(sample_analyses, sample_stats)
        data = json.loads(json_str)

        assert data["statistics"]["total_gaps"] == sample_stats.total_gaps
        assert data["statistics"]["affected_patients_count"] == sample_stats.affected_patients_count
        assert data["statistics"]["critical_gaps_count"] == sample_stats.critical_gaps_count
        assert data["statistics"]["major_gaps_count"] == sample_stats.major_gaps_count
        assert data["statistics"]["minor_gaps_count"] == sample_stats.minor_gaps_count
        print("JSON报告数据一致性测试通过")

    def test_patient_gaps_count_matches(self, generator, sample_analyses, sample_stats):
        """测试每个患者的缺口数与实际一致"""
        json_str = generator.generate_json_report(sample_analyses, sample_stats)
        data = json.loads(json_str)

        for patient in data["patients"]:
            patient_id = patient["patient_id"]
            actual_gaps = [g for g in sample_analyses if g.patient_id == patient_id]
            assert patient["gaps_count"] == len(actual_gaps[0].gaps), f"患者 {patient_id} 缺口数不匹配"
        print("患者缺口数一致性测试通过")


# ==================== 测试边界情况 ====================

class TestEdgeCases:
    """测试边界情况"""

    def test_empty_analyses(self, generator, sample_stats):
        """测试空分析列表"""
        report = generator.generate_markdown_report([], sample_stats)
        assert "## 患者明细" in report
        assert "* 无患者数据 *" in report
        print("空分析列表测试通过")

    def test_zero_gaps_stats(self, generator):
        """测试零缺口统计"""
        empty_stats = GapStatistics(
            total_gaps=0,
            by_type={},
            by_severity={},
            avg_impact_score=0.0,
            affected_patients_count=0,
            critical_gaps_count=0,
            major_gaps_count=0,
            minor_gaps_count=0,
        )

        report = generator.generate_markdown_report([], empty_stats)
        assert "**缺口总数**: 0" in report
        assert "* 无缺口记录 *" in report or "0%" in report
        print("零缺口统计测试通过")

    def test_single_patient_single_gap(self, generator):
        """测试单个患者单个缺口"""
        single_gap = [
            EvidenceGap(
                gap_id="GAP_S001",
                patient_id="PSINGLE",
                order_id="ORD_S001",
                gap_type=GapType.ORDERED_NOT_PERFORMED,
                order_time=datetime.now() - timedelta(hours=48),
                severity=Severity.CRITICAL,
                test_code="TNT",
                test_name="肌钙蛋白I",
                dept_code="ER01",
            )
        ]

        single_analysis = [
            GapAnalysisReport(
                report_id="RPT_S001",
                patient_id="PSINGLE",
                gaps=single_gap,
                diagnosis_impact_score=10.0,
                affected_diagnoses=["急性心肌梗死"],
                recommendations=["立即完善心肌标志物"],
                patient_name="单患者",
                admission_time=datetime.now() - timedelta(days=1),
                primary_diagnosis="急性心肌梗死",
            )
        ]

        single_stats = GapStatistics(
            total_gaps=1,
            by_type={"ordered_not_performed": 1},
            by_severity={"critical": 1},
            avg_impact_score=10.0,
            affected_patients_count=1,
            critical_gaps_count=1,
            major_gaps_count=0,
            minor_gaps_count=0,
        )

        report = generator.generate_markdown_report(single_analysis, single_stats)
        assert "PSINGLE" in report
        assert "肌钙蛋白I" in report
        assert "开了没做" in report
        print("单个患者单个缺口测试通过")

    def test_special_characters_in_content(self, generator):
        """测试内容包含特殊字符"""
        special_gap = [
            EvidenceGap(
                gap_id="GAP_SPECIAL",
                patient_id="PSPECIAL",
                order_id="ORD_SPECIAL",
                gap_type=GapType.ORDERED_NOT_PERFORMED,
                order_time=datetime.now() - timedelta(hours=24),
                severity=Severity.MAJOR,
                test_code="ALT",
                test_name="谷丙转氨酶（含特殊<>&字符）",
                dept_code="DEV&TEST",
            )
        ]

        special_analysis = [
            GapAnalysisReport(
                report_id="RPT_SPECIAL",
                patient_id="PSPECIAL",
                gaps=special_gap,
                diagnosis_impact_score=7.0,
                affected_diagnoses=["肝功能异常"],
                recommendations=["复查肝功能"],
                patient_name="测试'患者\"A",
                admission_time=datetime.now() - timedelta(days=1),
                primary_diagnosis="肝功能异常",
            )
        ]

        special_stats = GapStatistics(
            total_gaps=1,
            by_type={"ordered_not_performed": 1},
            by_severity={"major": 1},
            avg_impact_score=7.0,
            affected_patients_count=1,
            critical_gaps_count=0,
            major_gaps_count=1,
            minor_gaps_count=0,
        )

        # Markdown 报告
        md_report = generator.generate_markdown_report(special_analysis, special_stats)
        assert "PSPECIAL" in md_report

        # JSON 报告
        json_str = generator.generate_json_report(special_analysis, special_stats)
        data = json.loads(json_str)
        assert data["patients"][0]["patient_id"] == "PSPECIAL"
        print("特殊字符处理测试通过")


# ==================== 测试报告格式 ====================

class TestReportFormat:
    """测试报告格式"""

    def test_markdown_has_correct_headers(self, generator, sample_analyses, sample_stats):
        """测试 Markdown 报告使用正确的标题层级"""
        report = generator.generate_markdown_report(sample_analyses, sample_stats)

        lines = report.split("\n")
        h2_count = sum(1 for line in lines if line.startswith("## "))
        h3_count = sum(1 for line in lines if line.startswith("### "))

        # 应该有多个 ## 标题
        assert h2_count >= 5, "Markdown 报告应包含多个二级标题"
        print(f"Markdown标题层级测试通过: {h2_count}个##标题, {h3_count}个###标题")

    def test_markdown_uses_tables(self, generator, sample_analyses, sample_stats):
        """测试 Markdown 报告使用表格"""
        report = generator.generate_markdown_report(sample_analyses, sample_stats)

        # 应该有 Markdown 表格
        assert "|" in report, "Markdown 报告应使用表格"
        assert "---" in report, "Markdown 表格应有分隔线"
        print("Markdown表格测试通过")

    def test_json_report_is_indented(self, generator, sample_analyses, sample_stats):
        """测试 JSON 报告有正确的缩进"""
        json_str = generator.generate_json_report(sample_analyses, sample_stats)

        # 应该有缩进（2空格）
        assert "  " in json_str or "\n" in json_str
        print("JSON缩进测试通过")

    def test_json_report_ensure_ascii_false(self, generator):
        """测试 JSON 报告支持中文"""
        analysis = [
            GapAnalysisReport(
                report_id="RPT_CN",
                patient_id="PCN",
                gaps=[],
                diagnosis_impact_score=5.0,
                affected_diagnoses=["肝功能异常"],
                recommendations=["复查肝功能"],
                patient_name="张三",
                admission_time=datetime.now() - timedelta(days=1),
                primary_diagnosis="肝炎",
            )
        ]

        stats = GapStatistics(
            total_gaps=0,
            by_type={},
            by_severity={},
            avg_impact_score=5.0,
            affected_patients_count=1,
            critical_gaps_count=0,
            major_gaps_count=0,
            minor_gaps_count=0,
        )

        json_str = generator.generate_json_report(analysis, stats)
        data = json.loads(json_str)

        # 中文应该能正确解析
        assert data["patients"][0]["patient_name"] == "张三"
        assert data["patients"][0]["primary_diagnosis"] == "肝炎"
        print("JSON中文支持测试通过")


# ==================== 测试 GapStatistics 模型 ====================

class TestGapStatisticsModel:
    """测试 GapStatistics 数据模型"""

    def test_gap_statistics_defaults(self):
        """测试 GapStatistics 默认值"""
        stats = GapStatistics(total_gaps=0, by_type={}, by_severity={})

        assert stats.avg_impact_score == 0.0
        assert stats.affected_patients_count == 0
        assert stats.critical_gaps_count == 0
        assert stats.major_gaps_count == 0
        assert stats.minor_gaps_count == 0
        print("GapStatistics默认值测试通过")

    def test_gap_statistics_full(self):
        """测试 GapStatistics 完整初始化"""
        stats = GapStatistics(
            total_gaps=10,
            by_type={"ordered_not_performed": 5, "performed_not_returned": 3},
            by_severity={"critical": 2, "major": 5, "minor": 3},
            avg_impact_score=7.5,
            affected_patients_count=8,
            critical_gaps_count=2,
            major_gaps_count=5,
            minor_gaps_count=3,
        )

        assert stats.total_gaps == 10
        assert len(stats.by_type) == 2
        assert stats.avg_impact_score == 7.5
        print("GapStatistics完整初始化测试通过")


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])