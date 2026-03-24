"""
缺口严重性评估器 - 检验召回遗漏证据缺口检测器
根据检验项目类型和缺口类型，评估缺口严重性等级（critical/major/minor）
"""

from typing import Dict, List, Optional, Literal

from src.data_models import EvidenceGap, GapType, Severity


# 急诊检验项目（Critical Tests）
# 这些项目的遗漏可能导致患者生命危险
CRITICAL_TESTS: Dict[str, str] = {
    # 心肌标志物
    "CK": "肌酸激酶",
    "CKMB": "肌酸激酶MB同工酶",
    "TNT": "肌钙蛋白T",
    "TNI": "肌钙蛋白I",
    "NTPROBNP": "N末端B型利钠肽前体",
    "BNP": "B型利钠肽",
    # 凝血功能
    "DDI": "D-二聚体",
    "PT": "凝血酶原时间",
    "APTT": "活化部分凝血活酶时间",
    "FIB": "纤维蛋白原",
    "INR": "国际标准化比值",
    # 电解质紊乱（急诊）
    "K": "血钾",
    "NA": "血钠",
    "CL": "血氯",
    "CA": "血钙",
    "MG": "血镁",
    # 血糖（急诊）
    "GLU": "血糖",
    "GHB": "糖化血红蛋白",
    # 感染指标
    "PCT": "降钙素原",
    "CRP": "C反应蛋白",
    "ESR": "血沉",
    # 急性肾损伤指标
    "CRE": "肌酐",
    "BUN": "尿素氮",
    # 肝功能严重异常
    "ALT": "谷丙转氨酶",
    "AST": "谷草转氨酶",
    # 淀粉酶（急腹症）
    "AMY": "淀粉酶",
    "LIP": "脂肪酶",
    # 血气分析
    "PH": "血pH值",
    "PCO2": "二氧化碳分压",
    "PO2": "氧分压",
    "HCO3": "碳酸氢根",
}

# 主要检验项目（Major Tests）
# 这些项目的遗漏可能影响诊断和治疗决策
MAJOR_TESTS: Dict[str, str] = {
    # 常规肝功能
    "TBIL": "总胆红素",
    "DBIL": "直接胆红素",
    "IBIL": "间接胆红素",
    "ALP": "碱性磷酸酶",
    "GGT": "谷氨酰转肽酶",
    "TBA": "总胆汁酸",
    # 常规肾功能
    "UA": "尿酸",
    "eGFR": "估算肾小球滤过率",
    # 血脂
    "TC": "总胆固醇",
    "TG": "甘油三酯",
    "HDL": "高密度脂蛋白胆固醇",
    "LDL": "低密度脂蛋白胆固醇",
    "VLDL": "极低密度脂蛋白胆固醇",
    "APOA1": "载脂蛋白A1",
    "APOB": "载脂蛋白B",
    "LP_A": "脂蛋白(a)",
    # 糖尿病相关
    "INS": "胰岛素",
    "CPE": "C肽",
    # 肿瘤标志物
    "AFP": "甲胎蛋白",
    "CEA": "癌胚抗原",
    "CA125": "糖类抗原125",
    "CA153": "糖类抗原153",
    "CA199": "糖类抗原199",
    "PSA": "前列腺特异性抗原",
    "FPSA": "游离前列腺特异性抗原",
    # 甲状腺功能
    "TSH": "促甲状腺激素",
    "FT3": "游离三碘甲状腺原氨酸",
    "FT4": "游离甲状腺素",
    "TT3": "总三碘甲状腺原氨酸",
    "TT4": "总甲状腺素",
    # 贫血相关
    "SF": "血清铁蛋白",
    "FE": "血清铁",
    "TIBC": "总铁结合力",
    "TS": "转铁蛋白饱和度",
    # 炎症指标
    "ASO": "抗链球菌溶血素O",
    "RF": "类风湿因子",
}

# 常规检验项目（Routine Tests）
# 这些项目的遗漏对诊断影响较小
ROUTINE_TESTS: Dict[str, str] = {
    # 血常规
    "WBC": "白细胞计数",
    "RBC": "红细胞计数",
    "HGB": "血红蛋白",
    "HCT": "红细胞压积",
    "MCV": "平均红细胞体积",
    "MCH": "平均红细胞血红蛋白量",
    "MCHC": "平均红细胞血红蛋白浓度",
    "PLT": "血小板计数",
    "NEUT": "中性粒细胞计数",
    "LYMPH": "淋巴细胞计数",
    "MONO": "单核细胞计数",
    "EO": "嗜酸性粒细胞计数",
    "BASO": "嗜碱性粒细胞计数",
    "NEUTP": "中性粒细胞百分比",
    "LYMPHP": "淋巴细胞百分比",
    # 尿常规
    "URINE_COLOR": "尿颜色",
    "URINE_PH": "尿pH值",
    "URINE_SG": "尿比重",
    "PRO": "尿蛋白",
    "GLU": "尿糖",
    "KET": "尿酮体",
    "UBG": "尿胆原",
    "BIL": "尿胆红素",
    "NIT": "亚硝酸盐",
    "LEU": "白细胞酯酶",
    "RBC_U": "尿红细胞",
    "WBC_U": "尿白细胞",
    # 粪便常规
    "FOB": "粪便隐血",
    "WORM_EGG": "虫卵",
    # 分泌物常规
    "SMEAR": "分泌物涂片",
}


class SeverityAssessor:
    """缺口严重性评估器"""

    def __init__(
        self,
        critical_tests: Optional[Dict[str, str]] = None,
        major_tests: Optional[Dict[str, str]] = None,
        routine_tests: Optional[Dict[str, str]] = None,
    ):
        """
        初始化严重性评估器

        Args:
            critical_tests: 急诊检验项目字典，key为代码，value为名称
            major_tests: 主要检验项目字典
            routine_tests: 常规检验项目字典
        """
        self.critical_tests = critical_tests or CRITICAL_TESTS.copy()
        self.major_tests = major_tests or MAJOR_TESTS.copy()
        self.routine_tests = routine_tests or ROUTINE_TESTS.copy()

        # 将所有代码转为大写以便匹配
        self._critical_codes = {k.upper(): v for k, v in self.critical_tests.items()}
        self._major_codes = {k.upper(): v for k, v in self.major_tests.items()}
        self._routine_codes = {k.upper(): v for k, v in self.routine_tests.items()}

        # 合并所有代码用于快速查找
        self._all_codes: Dict[str, Literal["critical", "major", "routine"]] = {}
        for code in self._critical_codes:
            self._all_codes[code] = "critical"
        for code in self._major_codes:
            self._all_codes[code] = "major"
        for code in self._routine_codes:
            self._all_codes[code] = "routine"

    def get_test_category(self, test_code: str) -> Literal["critical", "major", "routine", "unknown"]:
        """
        获取检验项目的类别

        Args:
            test_code: 检验项目代码

        Returns:
            检验项目类别：critical/major/routine/unknown
        """
        if not test_code:
            return "unknown"
        return self._all_codes.get(test_code.upper(), "unknown")

    def assess_severity(
        self,
        gap: EvidenceGap,
        test_code: Optional[str] = None,
        clinical_note_content: Optional[str] = None,
    ) -> Literal["critical", "major", "minor"]:
        """
        评估证据缺口的严重性等级

        评估规则：
        1. 开了没做 + 急诊项目 = critical
        2. 开了没做 + 主要项目 = major
        3. 做了没回 + 急诊项目 + 超时严重 = critical
        4. 做了没回 + 急诊/主要项目 = major
        5. 回了没录 + 急诊/主要项目相关诊断 = critical
        6. 回了没录 + 一般项目 = minor

        Args:
            gap: 证据缺口对象
            test_code: 检验项目代码（优先使用，gap中的备用）
            clinical_note_content: 病历内容（用于判断是否与重要诊断相关）

        Returns:
            严重性等级：critical/major/minor
        """
        # 优先使用传入的 test_code，否则使用 gap 中的
        effective_test_code = test_code or gap.test_code
        category = self.get_test_category(effective_test_code) if effective_test_code else "unknown"

        # 规则1：开了没做
        if gap.gap_type == GapType.ORDERED_NOT_PERFORMED:
            if category == "critical":
                return "critical"
            elif category == "major":
                return "major"
            else:
                # 开了没做 + 常规/未知 项目，默认为 major
                return "major"

        # 规则2：做了没回
        elif gap.gap_type == GapType.PERFORMED_NOT_RETURNED:
            if category == "critical":
                # 急诊项目做了没回，无论超时多少都视为 critical
                return "critical"
            elif category == "major":
                return "major"
            else:
                # 常规项目做了没回，默认为 major
                return "major"

        # 规则3：回了没录
        elif gap.gap_type == GapType.RETURNED_NOT_RECORDED:
            if category == "critical":
                # 急诊检验结果未录入病历，视为 critical
                return "critical"
            elif category == "major":
                # 检查是否与重要诊断相关
                if clinical_note_content and effective_test_code:
                    if self._is_diagnosis_relevant(effective_test_code, clinical_note_content):
                        return "critical"
                return "major"
            else:
                # 常规项目回了没录，默认为 minor
                return "minor"

        # 未知缺口类型，默认为 minor
        return "minor"

    def _is_diagnosis_relevant(self, test_code: str, clinical_note_content: str) -> bool:
        """
        判断检验项目是否与病历中的重要诊断相关

        Args:
            test_code: 检验项目代码
            clinical_note_content: 病历内容

        Returns:
            是否相关
        """
        if not clinical_note_content:
            return False

        content_lower = clinical_note_content.lower()

        # 心肌标志物相关诊断关键词
        cardiac_keywords = ["心梗", "心肌梗死", "冠心病", "心绞痛", "心衰", "心力衰竭", "心脏"]
        # 凝血相关诊断关键词
        coagulation_keywords = ["血栓", "栓塞", "dic", "弥漫性血管内凝血", "出血"]
        # 血糖相关诊断关键词
        glucose_keywords = ["糖尿病", "dk", "酮症", "低血糖", "高血糖"]
        # 肝功能相关诊断关键词
        liver_keywords = ["肝炎", "肝硬化", "肝癌", "肝功能异常", "黄疸"]
        # 肾功能相关诊断关键词
        kidney_keywords = ["肾病", "肾衰", "肾功能障碍", "尿毒症"]
        # 甲状腺相关诊断关键词
        thyroid_keywords = ["甲亢", "甲减", "甲状腺"]

        test_code_upper = test_code.upper()

        # 检查心肌标志物与心脏诊断
        if test_code_upper in ["CK", "CKMB", "TNT", "TNI", "NTPROBNP", "BNP"]:
            for keyword in cardiac_keywords:
                if keyword in content_lower:
                    return True

        # 检查凝血与血栓/出血诊断
        if test_code_upper in ["DDI", "PT", "APTT", "FIB", "INR"]:
            for keyword in coagulation_keywords:
                if keyword in content_lower:
                    return True

        # 检查血糖与糖尿病诊断
        if test_code_upper in ["GLU", "GHB", "INS", "CPE"]:
            for keyword in glucose_keywords:
                if keyword in content_lower:
                    return True

        # 检查肝功能与肝病诊断
        if test_code_upper in ["ALT", "AST", "TBIL", "DBIL", "ALP", "GGT"]:
            for keyword in liver_keywords:
                if keyword in content_lower:
                    return True

        # 检查肾功能与肾病诊断
        if test_code_upper in ["CRE", "BUN", "UA", "eGFR"]:
            for keyword in kidney_keywords:
                if keyword in content_lower:
                    return True

        # 检查甲状腺与甲亢/甲减诊断
        if test_code_upper in ["TSH", "FT3", "FT4", "TT3", "TT4"]:
            for keyword in thyroid_keywords:
                if keyword in content_lower:
                    return True

        return False

    def assess_batch(
        self,
        gaps: List[EvidenceGap],
        clinical_notes: Optional[Dict[str, str]] = None,
    ) -> List[EvidenceGap]:
        """
        批量评估缺口严重性

        Args:
            gaps: 证据缺口列表
            clinical_notes: 患者ID到病历内容的字典

        Returns:
            更新严重性后的证据缺口列表
        """
        clinical_notes = clinical_notes or {}
        updated_gaps = []

        for gap in gaps:
            # 获取该患者的病历内容
            note_content = clinical_notes.get(gap.patient_id)

            # 评估严重性
            new_severity = self.assess_severity(gap, test_code=gap.test_code, clinical_note_content=note_content)

            # 创建新的 EvidenceGap 对象（因为 severity 是不可变的 Pydantic 字段）
            updated_gap = EvidenceGap(
                gap_id=gap.gap_id,
                patient_id=gap.patient_id,
                order_id=gap.order_id,
                gap_type=gap.gap_type,
                order_time=gap.order_time,
                expected_result_time=gap.expected_result_time,
                clinical_note_id=gap.clinical_note_id,
                severity=Severity(new_severity),
                test_code=gap.test_code,
                test_name=gap.test_name,
                dept_code=gap.dept_code,
            )
            updated_gaps.append(updated_gap)

        return updated_gaps

    def get_severity_summary(self, gaps: List[EvidenceGap]) -> Dict[str, int]:
        """
        获取缺口严重性统计摘要

        Args:
            gaps: 证据缺口列表

        Returns:
            严重性统计字典
        """
        summary = {
            "critical": 0,
            "major": 0,
            "minor": 0,
        }

        for gap in gaps:
            severity_value = gap.severity.value if hasattr(gap.severity, "value") else gap.severity
            if severity_value in summary:
                summary[severity_value] += 1

        return summary
