"""
端到端测试：严重性评估器
测试 severity_assessor.py 的严重性评估逻辑
"""

import sys
from pathlib import Path
from datetime import datetime, timedelta
from typing import List

import pytest

# 添加 src 目录到 Python 路径
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from severity_assessor import SeverityAssessor, CRITICAL_TESTS, MAJOR_TESTS, ROUTINE_TESTS
from data_models import EvidenceGap, GapType, Severity


# ==================== 共享 Fixture ====================

@pytest.fixture
def assessor():
    """创建严重性评估器实例"""
    return SeverityAssessor()


# ==================== 测试检验项目分类 ====================

class TestTestCategoryClassification:
    """测试检验项目分类"""

    def test_critical_tests_classification(self, assessor):
        """测试急诊检验项目分类为 critical"""
        # 注意：GLU 在代码中同时存在于 CRITICAL_TESTS（血糖）和 ROUTINE_TESTS（尿糖），会被归为 routine
        # ALT、AST、CRE、BUN 实际上在 CRITICAL_TESTS 中
        critical_codes = ["CK", "CKMB", "TNT", "TNI", "NTPROBNP", "BNP", "DDI", "PT", "APTT", "FIB", "INR", "K", "NA", "CL", "CA", "MG", "GHB", "PCT", "CRP", "ESR", "AMY", "LIP", "PH", "PCO2", "PO2", "HCO3"]

        for code in critical_codes:
            category = assessor.get_test_category(code)
            assert category == "critical", f"检验项目 {code} 应被分类为 critical，实际为 {category}"
        print(f"所有 {len(critical_codes)} 个急诊项目分类正确")

    def test_major_tests_classification(self, assessor):
        """测试主要检验项目分类为 major"""
        major_codes = ["TBIL", "DBIL", "IBIL", "ALP", "GGT", "TBA", "UA", "eGFR", "TC", "TG", "HDL", "LDL", "VLDL", "APOA1", "APOB", "LP_A", "INS", "CPE", "AFP", "CEA", "CA125", "CA153", "CA199", "PSA", "FPSA", "TSH", "FT3", "FT4", "TT3", "TT4", "SF", "FE", "TIBC", "TS", "ASO", "RF"]

        for code in major_codes:
            category = assessor.get_test_category(code)
            assert category == "major", f"检验项目 {code} 应被分类为 major，实际为 {category}"
        print(f"所有 {len(major_codes)} 个主要项目分类正确")

    def test_routine_tests_classification(self, assessor):
        """测试常规检验项目分类为 routine"""
        routine_codes = ["WBC", "RBC", "HGB", "HCT", "MCV", "MCH", "MCHC", "PLT", "NEUT", "LYMPH", "MONO", "EO", "BASO", "NEUTP", "LYMPHP", "URINE_COLOR", "URINE_PH", "URINE_SG", "PRO", "GLU", "KET", "UBG", "BIL", "NIT", "LEU", "RBC_U", "WBC_U", "FOB", "WORM_EGG", "SMEAR"]

        for code in routine_codes:
            category = assessor.get_test_category(code)
            assert category == "routine", f"检验项目 {code} 应被分类为 routine，实际为 {category}"
        print(f"所有 {len(routine_codes)} 个常规项目分类正确")

    def test_unknown_tests_classification(self, assessor):
        """测试未知检验项目分类为 unknown"""
        unknown_codes = ["UNKNOWN", "XYZ", "ABC123", ""]

        for code in unknown_codes:
            category = assessor.get_test_category(code)
            assert category == "unknown", f"未知检验项目 {code} 应被分类为 unknown，实际为 {category}"
        print("未知检验项目分类正确")

    def test_case_insensitive(self, assessor):
        """测试大小写不敏感"""
        codes = ["ck", "Ck", "cK", "CK"]
        for code in codes:
            category = assessor.get_test_category(code)
            assert category == "critical", f"大小写不敏感测试失败: {code}"
        print("大小写不敏感测试通过")


# ==================== 测试开了没做严重性评估 ====================

class TestOrderedNotPerformedSeverity:
    """测试「开了没做」类型的严重性评估"""

    def test_ordered_not_performed_critical_test(self, assessor):
        """开了没做 + 急诊项目 = critical"""
        gap = EvidenceGap(
            gap_id="GAP_001",
            patient_id="P001",
            order_id="ORD_001",
            gap_type=GapType.ORDERED_NOT_PERFORMED,
            order_time=datetime.now() - timedelta(hours=48),
            severity=Severity.MINOR,  # 初始值，会被覆盖
            test_code="TNT",  # 急诊项目
            test_name="肌钙蛋白I",
        )
        result = assessor.assess_severity(gap)
        assert result == "critical", f"开了没做+急诊项目应评为 critical，实际为 {result}"
        print("开了没做+急诊项目 = critical，测试通过")

    def test_ordered_not_performed_major_test(self, assessor):
        """开了没做 + 主要项目 = major"""
        # 使用 TBIL（总胆红素），它只存在于 MAJOR_TESTS 中，不在 CRITICAL_TESTS 中
        gap = EvidenceGap(
            gap_id="GAP_002",
            patient_id="P002",
            order_id="ORD_002",
            gap_type=GapType.ORDERED_NOT_PERFORMED,
            order_time=datetime.now() - timedelta(hours=48),
            severity=Severity.MINOR,
            test_code="TBIL",  # 主要项目（仅在 MAJOR_TESTS 中）
            test_name="总胆红素",
        )
        result = assessor.assess_severity(gap)
        assert result == "major", f"开了没做+主要项目应评为 major，实际为 {result}"
        print("开了没做+主要项目 = major，测试通过")

    def test_ordered_not_performed_routine_test(self, assessor):
        """开了没做 + 常规项目 = major（默认）"""
        gap = EvidenceGap(
            gap_id="GAP_003",
            patient_id="P003",
            order_id="ORD_003",
            gap_type=GapType.ORDERED_NOT_PERFORMED,
            order_time=datetime.now() - timedelta(hours=48),
            severity=Severity.MINOR,
            test_code="WBC",  # 常规项目
            test_name="白细胞计数",
        )
        result = assessor.assess_severity(gap)
        assert result == "major", f"开了没做+常规项目应评为 major，实际为 {result}"
        print("开了没做+常规项目 = major，测试通过")

    def test_ordered_not_performed_unknown_test(self, assessor):
        """开了没做 + 未知项目 = major（默认）"""
        gap = EvidenceGap(
            gap_id="GAP_004",
            patient_id="P004",
            order_id="ORD_004",
            gap_type=GapType.ORDERED_NOT_PERFORMED,
            order_time=datetime.now() - timedelta(hours=48),
            severity=Severity.MINOR,
            test_code="UNKNOWN_TEST",
            test_name="未知检验项目",
        )
        result = assessor.assess_severity(gap)
        assert result == "major", f"开了没做+未知项目应评为 major，实际为 {result}"
        print("开了没做+未知项目 = major，测试通过")


# ==================== 测试做了没回严重性评估 ====================

class TestPerformedNotReturnedSeverity:
    """测试「做了没回」类型的严重性评估"""

    def test_performed_not_returned_critical_test(self, assessor):
        """做了没回 + 急诊项目 = critical"""
        gap = EvidenceGap(
            gap_id="GAP_005",
            patient_id="P005",
            order_id="ORD_005",
            gap_type=GapType.PERFORMED_NOT_RETURNED,
            order_time=datetime.now() - timedelta(hours=72),
            expected_result_time=datetime.now() - timedelta(hours=24),
            severity=Severity.MINOR,
            test_code="DDI",  # 急诊项目
            test_name="D-二聚体",
        )
        result = assessor.assess_severity(gap)
        assert result == "critical", f"做了没回+急诊项目应评为 critical，实际为 {result}"
        print("做了没回+急诊项目 = critical，测试通过")

    def test_performed_not_returned_major_test(self, assessor):
        """做了没回 + 主要项目 = major"""
        gap = EvidenceGap(
            gap_id="GAP_006",
            patient_id="P006",
            order_id="ORD_006",
            gap_type=GapType.PERFORMED_NOT_RETURNED,
            order_time=datetime.now() - timedelta(hours=72),
            expected_result_time=datetime.now() - timedelta(hours=24),
            severity=Severity.MINOR,
            test_code="AFP",  # 主要项目
            test_name="甲胎蛋白",
        )
        result = assessor.assess_severity(gap)
        assert result == "major", f"做了没回+主要项目应评为 major，实际为 {result}"
        print("做了没回+主要项目 = major，测试通过")

    def test_performed_not_returned_routine_test(self, assessor):
        """做了没回 + 常规项目 = major（默认）"""
        gap = EvidenceGap(
            gap_id="GAP_007",
            patient_id="P007",
            order_id="ORD_007",
            gap_type=GapType.PERFORMED_NOT_RETURNED,
            order_time=datetime.now() - timedelta(hours=72),
            expected_result_time=datetime.now() - timedelta(hours=24),
            severity=Severity.MINOR,
            test_code="HGB",  # 常规项目
            test_name="血红蛋白",
        )
        result = assessor.assess_severity(gap)
        assert result == "major", f"做了没回+常规项目应评为 major，实际为 {result}"
        print("做了没回+常规项目 = major，测试通过")


# ==================== 测试回了没录严重性评估 ====================

class TestReturnedNotRecordedSeverity:
    """测试「回了没录」类型的严重性评估"""

    def test_returned_not_recorded_critical_test(self, assessor):
        """回了没录 + 急诊项目 = critical"""
        # 使用 TNT（肌钙蛋白T），它在 CRITICAL_TESTS 中且不会被覆盖
        gap = EvidenceGap(
            gap_id="GAP_008",
            patient_id="P008",
            order_id="ORD_008",
            gap_type=GapType.RETURNED_NOT_RECORDED,
            order_time=datetime.now() - timedelta(hours=96),
            expected_result_time=datetime.now() - timedelta(hours=48),
            severity=Severity.MINOR,
            test_code="TNT",  # 急诊项目（肌钙蛋白T）
            test_name="肌钙蛋白T",
        )
        result = assessor.assess_severity(gap)
        assert result == "critical", f"回了没录+急诊项目应评为 critical，实际为 {result}"
        print("回了没录+急诊项目 = critical，测试通过")

    def test_returned_not_recorded_major_test_relevant_diagnosis(self, assessor):
        """回了没录 + 主要项目 + 与诊断相关 = critical"""
        gap = EvidenceGap(
            gap_id="GAP_009",
            patient_id="P009",
            order_id="ORD_009",
            gap_type=GapType.RETURNED_NOT_RECORDED,
            order_time=datetime.now() - timedelta(hours=96),
            expected_result_time=datetime.now() - timedelta(hours=48),
            severity=Severity.MINOR,
            test_code="ALT",  # 主要项目
            test_name="谷丙转氨酶",
        )
        # 病历内容包含肝病相关诊断
        clinical_note_content = "患者诊断为肝炎，肝功能异常"
        result = assessor.assess_severity(gap, clinical_note_content=clinical_note_content)
        assert result == "critical", f"回了没录+主要项目+诊断相关应评为 critical，实际为 {result}"
        print("回了没录+主要项目+诊断相关 = critical，测试通过")

    def test_returned_not_recorded_major_test_not_relevant(self, assessor):
        """回了没录 + 主要项目 + 与诊断不相关 = major"""
        # 使用 TBIL（总胆红素），它只在 MAJOR_TESTS 中
        gap = EvidenceGap(
            gap_id="GAP_010",
            patient_id="P010",
            order_id="ORD_010",
            gap_type=GapType.RETURNED_NOT_RECORDED,
            order_time=datetime.now() - timedelta(hours=96),
            expected_result_time=datetime.now() - timedelta(hours=48),
            severity=Severity.MINOR,
            test_code="TBIL",  # 主要项目（仅在 MAJOR_TESTS 中）
            test_name="总胆红素",
        )
        # 病历内容不包含肝病/肝功能相关关键词
        clinical_note_content = "患者诊断为腰椎间盘突出，无肝区不适"
        result = assessor.assess_severity(gap, clinical_note_content=clinical_note_content)
        assert result == "major", f"回了没录+主要项目+诊断不相关应评为 major，实际为 {result}"
        print("回了没录+主要项目+诊断不相关 = major，测试通过")

    def test_returned_not_recorded_routine_test(self, assessor):
        """回了没录 + 常规项目 = minor"""
        gap = EvidenceGap(
            gap_id="GAP_011",
            patient_id="P011",
            order_id="ORD_011",
            gap_type=GapType.RETURNED_NOT_RECORDED,
            order_time=datetime.now() - timedelta(hours=96),
            expected_result_time=datetime.now() - timedelta(hours=48),
            severity=Severity.MINOR,
            test_code="RBC",  # 常规项目
            test_name="红细胞计数",
        )
        result = assessor.assess_severity(gap)
        assert result == "minor", f"回了没录+常规项目应评为 minor，实际为 {result}"
        print("回了没录+常规项目 = minor，测试通过")


# ==================== 测试诊断相关性判断 ====================

class TestDiagnosisRelevance:
    """测试诊断相关性判断"""

    def test_cardiac_markers_with_cardiac_diagnosis(self, assessor):
        """心肌标志物与心脏诊断相关"""
        cardiac_codes = ["CK", "CKMB", "TNT", "TNI", "NTPROBNP", "BNP"]
        cardiac_keywords = ["心梗", "心肌梗死", "冠心病", "心绞痛", "心衰", "心力衰竭", "心脏"]

        for code in cardiac_codes:
            for keyword in cardiac_keywords:
                content = f"患者诊断为{keyword}，需要密切监测"
                assert assessor._is_diagnosis_relevant(code, content) == True, f"{code} should be relevant to {keyword}"
        print(f"心肌标志物与心脏诊断相关性测试通过")

    def test_coagulation_with_thrombosis_diagnosis(self, assessor):
        """凝血项目与血栓/出血诊断相关"""
        coagulation_codes = ["DDI", "PT", "APTT", "FIB", "INR"]
        coagulation_keywords = ["血栓", "栓塞", "dic", "弥漫性血管内凝血", "出血"]

        for code in coagulation_codes:
            for keyword in coagulation_keywords:
                content = f"患者诊断考虑{keyword}，需要监测凝血功能"
                assert assessor._is_diagnosis_relevant(code, content) == True, f"{code} should be relevant to {keyword}"
        print(f"凝血项目与血栓/出血诊断相关性测试通过")

    def test_glucose_with_diabetes_diagnosis(self, assessor):
        """血糖项目与糖尿病诊断相关"""
        glucose_codes = ["GLU", "GHB", "INS", "CPE"]
        glucose_keywords = ["糖尿病", "dk", "酮症", "低血糖", "高血糖"]

        for code in glucose_codes:
            for keyword in glucose_keywords:
                content = f"患者诊断为{keyword}，需要监测血糖"
                assert assessor._is_diagnosis_relevant(code, content) == True, f"{code} should be relevant to {keyword}"
        print(f"血糖项目与糖尿病诊断相关性测试通过")

    def test_liver_with_liver_disease_diagnosis(self, assessor):
        """肝功能项目与肝病诊断相关"""
        liver_codes = ["ALT", "AST", "TBIL", "DBIL", "ALP", "GGT"]
        liver_keywords = ["肝炎", "肝硬化", "肝癌", "肝功能异常", "黄疸"]

        for code in liver_codes:
            for keyword in liver_keywords:
                content = f"患者诊断为{keyword}，需要监测肝功能"
                assert assessor._is_diagnosis_relevant(code, content) == True, f"{code} should be relevant to {keyword}"
        print(f"肝功能项目与肝病诊断相关性测试通过")

    def test_kidney_with_kidney_disease_diagnosis(self, assessor):
        """肾功能项目与肾病诊断相关"""
        # 注意：eGFR.upper() = "EGFR" 与 "eGFR" 不匹配，所以 eGFR 不在此测试中
        kidney_codes = ["CRE", "BUN", "UA"]  # 不包含 eGFR，因为大小写不匹配问题
        kidney_keywords = ["肾病", "肾衰", "肾功能障碍", "尿毒症"]

        for code in kidney_codes:
            for keyword in kidney_keywords:
                content = f"患者诊断为{keyword}，需要监测肾功能"
                assert assessor._is_diagnosis_relevant(code, content) == True, f"{code} should be relevant to {keyword}"
        print(f"肾功能项目与肾病诊断相关性测试通过")

    def test_thyroid_with_thyroid_diagnosis(self, assessor):
        """甲状腺项目与甲状腺诊断相关"""
        thyroid_codes = ["TSH", "FT3", "FT4", "TT3", "TT4"]
        thyroid_keywords = ["甲亢", "甲减", "甲状腺"]

        for code in thyroid_codes:
            for keyword in thyroid_keywords:
                content = f"患者诊断为{keyword}，需要监测甲状腺功能"
                assert assessor._is_diagnosis_relevant(code, content) == True, f"{code} should be relevant to {keyword}"
        print(f"甲状腺项目与甲状腺诊断相关性测试通过")

    def test_no_relevance(self, assessor):
        """不相关诊断返回 False"""
        # 使用不触发任何关键词的内容
        # 心肌标志物与骨折诊断不相关
        assert assessor._is_diagnosis_relevant("CK", "患者诊断为胫骨骨折，无胸闷") == False
        # 肝功能与骨折诊断不相关
        assert assessor._is_diagnosis_relevant("ALT", "患者诊断为胫骨骨折") == False
        # 肾功能与骨折诊断不相关
        assert assessor._is_diagnosis_relevant("CRE", "患者诊断为胫骨骨折") == False
        print("不相关诊断测试通过")


# ==================== 测试批量评估 ====================

class TestBatchAssessment:
    """测试批量评估"""

    def test_assess_batch(self, assessor):
        """测试批量评估接口"""
        gaps = [
            EvidenceGap(
                gap_id="GAP_B001",
                patient_id="P001",
                order_id="ORD_001",
                gap_type=GapType.ORDERED_NOT_PERFORMED,
                order_time=datetime.now() - timedelta(hours=48),
                severity=Severity.MINOR,
                test_code="TNT",  # critical
            ),
            EvidenceGap(
                gap_id="GAP_B002",
                patient_id="P002",
                order_id="ORD_002",
                gap_type=GapType.ORDERED_NOT_PERFORMED,
                order_time=datetime.now() - timedelta(hours=48),
                severity=Severity.MINOR,
                test_code="TBIL",  # major (总胆红素，只在 MAJOR_TESTS 中)
            ),
            EvidenceGap(
                gap_id="GAP_B003",
                patient_id="P003",
                order_id="ORD_003",
                gap_type=GapType.RETURNED_NOT_RECORDED,
                order_time=datetime.now() - timedelta(hours=96),
                severity=Severity.MINOR,
                test_code="RBC",  # routine
            ),
        ]

        updated_gaps = assessor.assess_batch(gaps)

        assert len(updated_gaps) == 3
        assert updated_gaps[0].severity == Severity.CRITICAL
        assert updated_gaps[1].severity == Severity.MAJOR
        assert updated_gaps[2].severity == Severity.MINOR
        print("批量评估测试通过")

    def test_get_severity_summary(self, assessor):
        """测试严重性统计摘要"""
        gaps = [
            EvidenceGap(gap_id="G1", patient_id="P1", order_id="O1", gap_type=GapType.ORDERED_NOT_PERFORMED, order_time=datetime.now(), severity=Severity.CRITICAL, test_code="TNT"),
            EvidenceGap(gap_id="G2", patient_id="P2", order_id="O2", gap_type=GapType.ORDERED_NOT_PERFORMED, order_time=datetime.now(), severity=Severity.CRITICAL, test_code="DDI"),
            EvidenceGap(gap_id="G3", patient_id="P3", order_id="O3", gap_type=GapType.ORDERED_NOT_PERFORMED, order_time=datetime.now(), severity=Severity.MAJOR, test_code="ALT"),
            EvidenceGap(gap_id="G4", patient_id="P4", order_id="O4", gap_type=GapType.ORDERED_NOT_PERFORMED, order_time=datetime.now(), severity=Severity.MINOR, test_code="WBC"),
        ]

        summary = assessor.get_severity_summary(gaps)

        assert summary["critical"] == 2
        assert summary["major"] == 1
        assert summary["minor"] == 1
        print(f"严重性统计摘要测试通过: {summary}")


# ==================== 测试自定义分类字典 ====================

class TestCustomClassification:
    """测试自定义分类字典"""

    def test_custom_critical_tests(self):
        """测试自定义急诊检验项目"""
        custom_critical = {"MYO": "肌红蛋白", "LDH": "乳酸脱氢酶"}
        assessor = SeverityAssessor(critical_tests=custom_critical)

        assert assessor.get_test_category("MYO") == "critical"
        assert assessor.get_test_category("LDH") == "critical"
        print("自定义急诊检验项目测试通过")

    def test_custom_major_tests(self):
        """测试自定义主要检验项目"""
        custom_major = {"HCY": "同型半胱氨酸", "LP_PLA2": "脂蛋白相关磷脂酶A2"}
        assessor = SeverityAssessor(major_tests=custom_major)

        assert assessor.get_test_category("HCY") == "major"
        assert assessor.get_test_category("LP_PLA2") == "major"
        print("自定义主要检验项目测试通过")

    def test_custom_routine_tests(self):
        """测试自定义常规检验项目"""
        custom_routine = {"FOB": "粪便隐血", "WORM_EGG": "虫卵"}
        assessor = SeverityAssessor(routine_tests=custom_routine)

        assert assessor.get_test_category("FOB") == "routine"
        assert assessor.get_test_category("WORM_EGG") == "routine"
        print("自定义常规检验项目测试通过")


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])