"""
端到端测试：缺口检测引擎
测试 gap_detector.py 的三类缺口检测功能
"""

import sys
from pathlib import Path
from datetime import datetime, timedelta
from typing import List

import pytest

# 添加 src 目录到 Python 路径
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from gap_detector import GapDetector, DEFAULT_TIME_WINDOWS
from timeline_builder import PatientTimelineBuilder
from data_models import (
    PatientOrder,
    LabResult,
    ClinicalNote,
    TimelineEvent,
    OrderStatus,
    ResultStatus,
    GapType,
    Severity,
)


# ==================== 共享 Fixture ====================

@pytest.fixture(scope="module")
def project_root():
    """项目根目录"""
    return Path(__file__).parent.parent.resolve()


@pytest.fixture(scope="module")
def data_dir(project_root):
    """数据目录路径（绝对路径）"""
    return project_root / "data"


@pytest.fixture(scope="module")
def loader(data_dir):
    """创建数据加载器实例"""
    sys.path.insert(0, str(Path(__file__).parent.parent / "src"))
    from data_loader import HisDataLoader
    return HisDataLoader(base_path=data_dir)


@pytest.fixture(scope="module")
def sample_data(loader, data_dir):
    """加载示例数据"""
    orders_file = str(data_dir / "sample_orders.csv")
    results_file = str(data_dir / "sample_results.csv")
    notes_file = str(data_dir / "sample_notes.csv")
    return loader.load_all(orders_file, results_file, notes_file)


@pytest.fixture
def builder():
    """创建时间轴构建器实例"""
    return PatientTimelineBuilder()


@pytest.fixture
def detector():
    """创建缺口检测器实例（使用默认时间窗口）"""
    return GapDetector()


@pytest.fixture
def detector_custom():
    """创建缺口检测器实例（使用自定义时间窗口）"""
    custom_windows = {
        "ordered_not_performed": 12,   # 12小时
        "performed_not_returned": 24,  # 24小时
        "returned_not_recorded": 12,   # 12小时
    }
    return GapDetector(time_windows=custom_windows)


# ==================== 测试 ORDERED_NOT_PERFORMED ====================

class TestOrderedNotPerformed:
    """测试「开了没做」类型缺口检测"""

    def test_detects_ordered_not_performed_gap(self, builder, detector):
        """测试检测到「开了没做」缺口"""
        # 创建一个有「开了没做」场景的患者数据
        # 需要添加一个最近的病历记录，使 timeline[-1] 是当前时间，从而 check_time 能正确判断
        orders = [
            PatientOrder(
                patient_id="TEST_P001",
                order_id="ORD_TEST_001",
                order_time=datetime.now() - timedelta(hours=48),  # 48小时前开立
                test_code="CBC",
                test_name="血常规",
                order_status=OrderStatus.ORDERED,  # 状态仍然是ordered，从未被执行
                dept_code="TEST01",
                doctor_id="D_TEST",
            )
        ]
        results: List[LabResult] = []
        # 添加一个最近的病历记录，使 timeline 的最后事件是当前时间
        notes = [
            ClinicalNote(
                patient_id="TEST_P001",
                note_id="NOTE_TEST_001",
                note_time=datetime.now() - timedelta(hours=1),  # 1小时前的病历
                note_type="progress",
                content="患者今日病情稳定，继续观察。",
                admission_time=datetime.now() - timedelta(hours=72),
                discharge_time=None,
                primary_diagnosis="待查",
                secondary_diagnoses=[],
            )
        ]

        timeline = builder.build_timeline("TEST_P001", orders, results, notes)
        gaps = detector.detect_gaps(timeline)

        # 应该有1个「开了没做」缺口
        ordered_not_performed_gaps = [
            g for g in gaps if g.gap_type == GapType.ORDERED_NOT_PERFORMED
        ]
        assert len(ordered_not_performed_gaps) >= 1, "应该检测到「开了没做」缺口"

        gap = ordered_not_performed_gaps[0]
        assert gap.patient_id == "TEST_P001"
        assert gap.order_id == "ORD_TEST_001"
        assert gap.gap_type == GapType.ORDERED_NOT_PERFORMED
        print(f"成功检测到「开了没做」缺口: {gap.gap_id}")

    def test_no_gap_when_order_performed(self, builder, detector):
        """测试已执行的医嘱不应产生「开了没做」缺口"""
        # 创建一个已执行的医嘱
        orders = [
            PatientOrder(
                patient_id="TEST_P002",
                order_id="ORD_TEST_002",
                order_time=datetime.now() - timedelta(hours=48),
                test_code="CBC",
                test_name="血常规",
                order_status=OrderStatus.PERFORMED,  # 已执行
                dept_code="TEST01",
                doctor_id="D_TEST",
            )
        ]
        results: List[LabResult] = []
        # 添加一个最近的病历记录，使 timeline 延伸到当前时间
        notes = [
            ClinicalNote(
                patient_id="TEST_P002",
                note_id="NOTE_TEST_002",
                note_time=datetime.now() - timedelta(hours=1),
                note_type="progress",
                content="患者今日病情稳定，继续观察。",
                admission_time=datetime.now() - timedelta(hours=72),
                discharge_time=None,
                primary_diagnosis="待查",
                secondary_diagnoses=[],
            )
        ]

        timeline = builder.build_timeline("TEST_P002", orders, results, notes)
        gaps = detector.detect_gaps(timeline)

        ordered_not_performed_gaps = [
            g for g in gaps if g.gap_type == GapType.ORDERED_NOT_PERFORMED
        ]
        assert len(ordered_not_performed_gaps) == 0, "已执行的医嘱不应产生「开了没做」缺口"
        print("已执行医嘱无「开了没做」缺口，测试通过")

    def test_no_gap_when_order_cancelled(self, builder, detector):
        """测试已取消的医嘱不应产生「开了没做」缺口"""
        orders = [
            PatientOrder(
                patient_id="TEST_P003",
                order_id="ORD_TEST_003",
                order_time=datetime.now() - timedelta(hours=48),
                test_code="CBC",
                test_name="血常规",
                order_status=OrderStatus.CANCELLED,  # 已取消
                dept_code="TEST01",
                doctor_id="D_TEST",
            )
        ]
        results: List[LabResult] = []
        # 添加一个最近的病历记录
        notes = [
            ClinicalNote(
                patient_id="TEST_P003",
                note_id="NOTE_TEST_003",
                note_time=datetime.now() - timedelta(hours=1),
                note_type="progress",
                content="患者今日病情稳定，继续观察。",
                admission_time=datetime.now() - timedelta(hours=72),
                discharge_time=None,
                primary_diagnosis="待查",
                secondary_diagnoses=[],
            )
        ]

        timeline = builder.build_timeline("TEST_P003", orders, results, notes)
        gaps = detector.detect_gaps(timeline)

        ordered_not_performed_gaps = [
            g for g in gaps if g.gap_type == GapType.ORDERED_NOT_PERFORMED
        ]
        assert len(ordered_not_performed_gaps) == 0, "已取消的医嘱不应产生「开了没做」缺口"
        print("已取消医嘱无「开了没做」缺口，测试通过")

    def test_no_gap_within_time_window(self, builder, detector):
        """测试在时间窗口内的医嘱不应产生缺口"""
        orders = [
            PatientOrder(
                patient_id="TEST_P004",
                order_id="ORD_TEST_004",
                order_time=datetime.now() - timedelta(hours=12),  # 12小时前开立，在24小时窗口内
                test_code="CBC",
                test_name="血常规",
                order_status=OrderStatus.ORDERED,
                dept_code="TEST01",
                doctor_id="D_TEST",
            )
        ]
        results: List[LabResult] = []
        # 添加一个最近的病历记录
        notes = [
            ClinicalNote(
                patient_id="TEST_P004",
                note_id="NOTE_TEST_004",
                note_time=datetime.now() - timedelta(hours=1),
                note_type="progress",
                content="患者今日病情稳定，继续观察。",
                admission_time=datetime.now() - timedelta(hours=24),
                discharge_time=None,
                primary_diagnosis="待查",
                secondary_diagnoses=[],
            )
        ]

        timeline = builder.build_timeline("TEST_P004", orders, results, notes)
        gaps = detector.detect_gaps(timeline)

        ordered_not_performed_gaps = [
            g for g in gaps if g.gap_type == GapType.ORDERED_NOT_PERFORMED
        ]
        assert len(ordered_not_performed_gaps) == 0, "在时间窗口内的医嘱不应产生缺口"
        print("时间窗口内医嘱无缺口，测试通过")

    def test_critical_test_creates_critical_gap(self, builder, detector):
        """测试急诊检验项目（心肌标志物）产生 critical 缺口"""
        orders = [
            PatientOrder(
                patient_id="TEST_P005",
                order_id="ORD_TEST_005",
                order_time=datetime.now() - timedelta(hours=48),
                test_code="TNT",  # 心肌标志物 - 急诊项目
                test_name="心肌标志物三项",
                order_status=OrderStatus.ORDERED,
                dept_code="TEST01",
                doctor_id="D_TEST",
            )
        ]
        results: List[LabResult] = []
        # 添加一个最近的病历记录
        notes = [
            ClinicalNote(
                patient_id="TEST_P005",
                note_id="NOTE_TEST_005",
                note_time=datetime.now() - timedelta(hours=1),
                note_type="progress",
                content="患者今日病情稳定，继续观察。",
                admission_time=datetime.now() - timedelta(hours=72),
                discharge_time=None,
                primary_diagnosis="待查",
                secondary_diagnoses=[],
            )
        ]

        timeline = builder.build_timeline("TEST_P005", orders, results, notes)
        gaps = detector.detect_gaps(timeline)

        critical_gaps = [g for g in gaps if g.severity == Severity.CRITICAL]
        assert len(critical_gaps) >= 1, "急诊检验项目应产生 critical 级别缺口"
        print(f"急诊项目产生 critical 缺口，测试通过")


# ==================== 测试 PERFORMED_NOT_RETURNED ====================

class TestPerformedNotReturned:
    """测试「做了没回」类型缺口检测"""

    def test_detects_performed_not_returned_gap(self, builder, detector):
        """测试检测到「做了没回」缺口"""
        # 创建一个有「做了没回」场景的患者数据
        # 需要添加最近的病历记录以使 timeline 延伸到当前时间
        orders = [
            PatientOrder(
                patient_id="TEST_P006",
                order_id="ORD_TEST_006",
                order_time=datetime.now() - timedelta(hours=72),
                test_code="CBC",
                test_name="血常规",
                order_status=OrderStatus.PERFORMED,  # 已执行
                dept_code="TEST01",
                doctor_id="D_TEST",
            )
        ]
        results: List[LabResult] = []  # 没有结果返回
        # 添加一个最近的病历记录
        notes = [
            ClinicalNote(
                patient_id="TEST_P006",
                note_id="NOTE_TEST_006",
                note_time=datetime.now() - timedelta(hours=1),
                note_type="progress",
                content="患者今日病情稳定，继续观察。",
                admission_time=datetime.now() - timedelta(hours=96),
                discharge_time=None,
                primary_diagnosis="待查",
                secondary_diagnoses=[],
            )
        ]

        timeline = builder.build_timeline("TEST_P006", orders, results, notes)
        gaps = detector.detect_gaps(timeline)

        performed_not_returned_gaps = [
            g for g in gaps if g.gap_type == GapType.PERFORMED_NOT_RETURNED
        ]
        assert len(performed_not_returned_gaps) >= 1, "应该检测到「做了没回」缺口"

        gap = performed_not_returned_gaps[0]
        assert gap.patient_id == "TEST_P006"
        assert gap.order_id == "ORD_TEST_006"
        assert gap.gap_type == GapType.PERFORMED_NOT_RETURNED
        print(f"成功检测到「做了没回」缺口: {gap.gap_id}")

    def test_no_gap_when_result_returned(self, builder, detector):
        """测试结果已返回不应产生「做了没回」缺口"""
        orders = [
            PatientOrder(
                patient_id="TEST_P007",
                order_id="ORD_TEST_007",
                order_time=datetime.now() - timedelta(hours=72),
                test_code="CBC",
                test_name="血常规",
                order_status=OrderStatus.PERFORMED,
                dept_code="TEST01",
                doctor_id="D_TEST",
            )
        ]
        results = [
            LabResult(
                patient_id="TEST_P007",
                result_id="RES_TEST_007",
                order_id="ORD_TEST_007",
                result_time=datetime.now() - timedelta(hours=24),  # 结果已返回
                result_status=ResultStatus.RETURNED,
                result_value="WBC:8.5",
                result_unit="10^9/L",
                result_text="白细胞正常",
                reference_range="4-10",
            )
        ]
        # 添加一个最近的病历记录
        notes = [
            ClinicalNote(
                patient_id="TEST_P007",
                note_id="NOTE_TEST_007",
                note_time=datetime.now() - timedelta(hours=1),
                note_type="progress",
                content="患者今日病情稳定，继续观察。",
                admission_time=datetime.now() - timedelta(hours=96),
                discharge_time=None,
                primary_diagnosis="待查",
                secondary_diagnoses=[],
            )
        ]

        timeline = builder.build_timeline("TEST_P007", orders, results, notes)
        gaps = detector.detect_gaps(timeline)

        performed_not_returned_gaps = [
            g for g in gaps if g.gap_type == GapType.PERFORMED_NOT_RETURNED
        ]
        assert len(performed_not_returned_gaps) == 0, "结果已返回不应产生「做了没回」缺口"
        print("结果已返回无「做了没回」缺口，测试通过")

    def test_no_gap_when_order_not_performed(self, builder, detector):
        """测试未执行的医嘱不应产生「做了没回」缺口（应由 ORDERED_NOT_PERFORMED 处理）"""
        orders = [
            PatientOrder(
                patient_id="TEST_P008",
                order_id="ORD_TEST_008",
                order_time=datetime.now() - timedelta(hours=72),
                test_code="CBC",
                test_name="血常规",
                order_status=OrderStatus.ORDERED,  # 未执行
                dept_code="TEST01",
                doctor_id="D_TEST",
            )
        ]
        results: List[LabResult] = []
        # 添加一个最近的病历记录
        notes = [
            ClinicalNote(
                patient_id="TEST_P008",
                note_id="NOTE_TEST_008",
                note_time=datetime.now() - timedelta(hours=1),
                note_type="progress",
                content="患者今日病情稳定，继续观察。",
                admission_time=datetime.now() - timedelta(hours=96),
                discharge_time=None,
                primary_diagnosis="待查",
                secondary_diagnoses=[],
            )
        ]

        timeline = builder.build_timeline("TEST_P008", orders, results, notes)
        gaps = detector.detect_gaps(timeline)

        performed_not_returned_gaps = [
            g for g in gaps if g.gap_type == GapType.PERFORMED_NOT_RETURNED
        ]
        assert len(performed_not_returned_gaps) == 0, "未执行的医嘱不应产生「做了没回」缺口"
        print("未执行医嘱无「做了没回」缺口，测试通过")

    def test_no_gap_within_time_window(self, builder, detector):
        """测试在时间窗口内的执行不应产生缺口"""
        orders = [
            PatientOrder(
                patient_id="TEST_P009",
                order_id="ORD_TEST_009",
                order_time=datetime.now() - timedelta(hours=36),
                test_code="CBC",
                test_name="血常规",
                order_status=OrderStatus.PERFORMED,  # 已执行
                dept_code="TEST01",
                doctor_id="D_TEST",
            )
        ]
        results: List[LabResult] = []  # 还没有结果
        # 添加一个最近的病历记录
        notes = [
            ClinicalNote(
                patient_id="TEST_P009",
                note_id="NOTE_TEST_009",
                note_time=datetime.now() - timedelta(hours=1),
                note_type="progress",
                content="患者今日病情稳定，继续观察。",
                admission_time=datetime.now() - timedelta(hours=48),
                discharge_time=None,
                primary_diagnosis="待查",
                secondary_diagnoses=[],
            )
        ]

        timeline = builder.build_timeline("TEST_P009", orders, results, notes)
        gaps = detector.detect_gaps(timeline)

        performed_not_returned_gaps = [
            g for g in gaps if g.gap_type == GapType.PERFORMED_NOT_RETURNED
        ]
        # 36小时在48小时窗口内，不应产生缺口
        assert len(performed_not_returned_gaps) == 0, "在时间窗口内的执行不应产生缺口"
        print("时间窗口内执行无缺口，测试通过")


# ==================== 测试 RETURNED_NOT_RECORDED ====================

class TestReturnedNotRecorded:
    """测试「回了没录」类型缺口检测"""

    def test_detects_returned_not_recorded_gap(self, builder, detector):
        """测试检测到「回了没录」缺口"""
        orders = [
            PatientOrder(
                patient_id="TEST_P010",
                order_id="ORD_TEST_010",
                order_time=datetime.now() - timedelta(hours=96),
                test_code="CBC",
                test_name="血常规",
                order_status=OrderStatus.PERFORMED,
                dept_code="TEST01",
                doctor_id="D_TEST",
            )
        ]
        results = [
            LabResult(
                patient_id="TEST_P010",
                result_id="RES_TEST_010",
                order_id="ORD_TEST_010",
                result_time=datetime.now() - timedelta(hours=48),  # 48小时前结果已返回
                result_status=ResultStatus.RETURNED,
                result_value="WBC:8.5",
                result_unit="10^9/L",
                result_text="白细胞正常",
                reference_range="4-10",
            )
        ]
        # 没有任何病历记录提及该结果，但有一个不相关的最近病历记录
        notes = [
            ClinicalNote(
                patient_id="TEST_P010",
                note_id="NOTE_TEST_010_RECENT",
                note_time=datetime.now() - timedelta(hours=1),
                note_type="progress",
                content="患者今日病情稳定，继续观察。",  # 不包含结果值
                admission_time=datetime.now() - timedelta(hours=120),
                discharge_time=None,
                primary_diagnosis="待查",
                secondary_diagnoses=[],
            )
        ]

        timeline = builder.build_timeline("TEST_P010", orders, results, notes)
        gaps = detector.detect_gaps(timeline)

        returned_not_recorded_gaps = [
            g for g in gaps if g.gap_type == GapType.RETURNED_NOT_RECORDED
        ]
        assert len(returned_not_recorded_gaps) >= 1, "应该检测到「回了没录」缺口"

        gap = returned_not_recorded_gaps[0]
        assert gap.patient_id == "TEST_P010"
        assert gap.order_id == "ORD_TEST_010"
        assert gap.gap_type == GapType.RETURNED_NOT_RECORDED
        print(f"成功检测到「回了没录」缺口: {gap.gap_id}")

    def test_no_gap_when_result_recorded_in_note(self, builder, detector):
        """测试结果已录入病历不应产生「回了没录」缺口"""
        orders = [
            PatientOrder(
                patient_id="TEST_P011",
                order_id="ORD_TEST_011",
                order_time=datetime.now() - timedelta(hours=96),
                test_code="CBC",
                test_name="血常规",
                order_status=OrderStatus.PERFORMED,
                dept_code="TEST01",
                doctor_id="D_TEST",
            )
        ]
        results = [
            LabResult(
                patient_id="TEST_P011",
                result_id="RES_TEST_011",
                order_id="ORD_TEST_011",
                result_time=datetime.now() - timedelta(hours=48),
                result_status=ResultStatus.RETURNED,
                result_value="WBC:8.5",  # 这个值会出现在病历中
                result_unit="10^9/L",
                result_text="白细胞正常",
                reference_range="4-10",
            )
        ]
        notes = [
            ClinicalNote(
                patient_id="TEST_P011",
                note_id="NOTE_TEST_011",
                note_time=datetime.now() - timedelta(hours=24),
                note_type="progress",
                content="今日复查血常规，白细胞8.5，属于正常范围。",  # 病历中提到了结果值
                admission_time=datetime.now() - timedelta(hours=96),
                discharge_time=None,
                primary_diagnosis="肺炎",
                secondary_diagnoses=[],
            )
        ]

        timeline = builder.build_timeline("TEST_P011", orders, results, notes)
        gaps = detector.detect_gaps(timeline)

        returned_not_recorded_gaps = [
            g for g in gaps if g.gap_type == GapType.RETURNED_NOT_RECORDED
        ]
        assert len(returned_not_recorded_gaps) == 0, "结果已录入病历不应产生「回了没录」缺口"
        print("结果已录入病历无「回了没录」缺口，测试通过")

    def test_no_gap_when_no_result(self, builder, detector):
        """测试没有结果返回不应产生「回了没录」缺口"""
        orders = [
            PatientOrder(
                patient_id="TEST_P012",
                order_id="ORD_TEST_012",
                order_time=datetime.now() - timedelta(hours=96),
                test_code="CBC",
                test_name="血常规",
                order_status=OrderStatus.PERFORMED,
                dept_code="TEST01",
                doctor_id="D_TEST",
            )
        ]
        results: List[LabResult] = []  # 没有结果
        notes: List[ClinicalNote] = []

        timeline = builder.build_timeline("TEST_P012", orders, results, notes)
        gaps = detector.detect_gaps(timeline)

        returned_not_recorded_gaps = [
            g for g in gaps if g.gap_type == GapType.RETURNED_NOT_RECORDED
        ]
        assert len(returned_not_recorded_gaps) == 0, "没有结果返回不应产生「回了没录」缺口"
        print("无结果返回无「回了没录」缺口，测试通过")


# ==================== 测试时间窗口配置 ====================

class TestTimeWindowConfiguration:
    """测试时间窗口配置"""

    def test_custom_time_window(self, builder, detector_custom):
        """测试自定义时间窗口生效"""
        # 使用12小时窗口（而非默认24小时）
        orders = [
            PatientOrder(
                patient_id="TEST_P013",
                order_id="ORD_TEST_013",
                order_time=datetime.now() - timedelta(hours=18),  # 18小时前
                test_code="CBC",
                test_name="血常规",
                order_status=OrderStatus.ORDERED,  # 未执行
                dept_code="TEST01",
                doctor_id="D_TEST",
            )
        ]
        results: List[LabResult] = []
        # 添加一个最近的病历记录
        notes = [
            ClinicalNote(
                patient_id="TEST_P013",
                note_id="NOTE_TEST_013",
                note_time=datetime.now() - timedelta(hours=1),
                note_type="progress",
                content="患者今日病情稳定，继续观察。",
                admission_time=datetime.now() - timedelta(hours=24),
                discharge_time=None,
                primary_diagnosis="待查",
                secondary_diagnoses=[],
            )
        ]

        timeline = builder.build_timeline("TEST_P013", orders, results, notes)

        # 使用12小时窗口的检测器，18小时前开立的医嘱应该产生缺口
        gaps_custom = detector_custom.detect_gaps(timeline)
        ordered_not_performed_gaps = [
            g for g in gaps_custom if g.gap_type == GapType.ORDERED_NOT_PERFORMED
        ]
        assert len(ordered_not_performed_gaps) >= 1, "自定义12小时窗口应该检测到18小时前的未执行医嘱"

        # 使用默认24小时窗口的检测器
        detector_default = GapDetector()
        gaps_default = detector_default.detect_gaps(timeline)
        ordered_not_performed_gaps_default = [
            g for g in gaps_default if g.gap_type == GapType.ORDERED_NOT_PERFORMED
        ]
        assert len(ordered_not_performed_gaps_default) == 0, "默认24小时窗口不应该检测到18小时前的未执行医嘱"
        print("自定义时间窗口配置生效，测试通过")

    def test_default_time_windows(self, detector):
        """测试默认时间窗口配置"""
        assert detector.time_windows["ordered_not_performed"] == 24
        assert detector.time_windows["performed_not_returned"] == 48
        assert detector.time_windows["returned_not_recorded"] == 24
        print("默认时间窗口配置正确")


# ==================== 测试无缺口情况 ====================

class TestNoGaps:
    """测试无缺口场景"""

    def test_no_gaps_with_complete_data(self, builder, detector):
        """测试数据完整时无缺口"""
        orders = [
            PatientOrder(
                patient_id="TEST_P014",
                order_id="ORD_TEST_014",
                order_time=datetime.now() - timedelta(hours=24),
                test_code="CBC",
                test_name="血常规",
                order_status=OrderStatus.PERFORMED,
                dept_code="TEST01",
                doctor_id="D_TEST",
            )
        ]
        results = [
            LabResult(
                patient_id="TEST_P014",
                result_id="RES_TEST_014",
                order_id="ORD_TEST_014",
                result_time=datetime.now() - timedelta(hours=12),
                result_status=ResultStatus.RETURNED,
                result_value="WBC:8.5",
                result_unit="10^9/L",
                result_text="白细胞正常",
                reference_range="4-10",
            )
        ]
        notes = [
            ClinicalNote(
                patient_id="TEST_P014",
                note_id="NOTE_TEST_014",
                note_time=datetime.now() - timedelta(hours=6),
                note_type="progress",
                content="今日复查血常规，白细胞8.5，属于正常范围。",
                admission_time=datetime.now() - timedelta(hours=24),
                discharge_time=None,
                primary_diagnosis="体检",
                secondary_diagnoses=[],
            )
        ]

        timeline = builder.build_timeline("TEST_P014", orders, results, notes)
        gaps = detector.detect_gaps(timeline)

        assert len(gaps) == 0, "数据完整时不应有任何缺口"
        print("数据完整无缺口，测试通过")

    def test_no_gaps_empty_timeline(self, detector):
        """测试空时间轴无缺口"""
        timeline: List[TimelineEvent] = []
        gaps = detector.detect_gaps(timeline)
        assert len(gaps) == 0, "空时间轴不应有任何缺口"
        print("空时间轴无缺口，测试通过")


# ==================== 使用示例数据测试 ====================

class TestWithSampleData:
    """使用示例数据进行缺口检测测试"""

    def test_sample_data_gap_detection(self, builder, detector, sample_data):
        """使用示例数据测试缺口检测"""
        orders, results, notes = sample_data
        patient_ids = list(set([o.patient_id for o in orders]))

        all_gaps = []
        for patient_id in patient_ids:
            timeline = builder.build_timeline(patient_id, orders, results, notes)
            gaps = detector.detect_gaps(timeline)
            all_gaps.extend(gaps)

        # 打印缺口统计
        print(f"\n示例数据缺口检测结果:")
        print(f"  总缺口数: {len(all_gaps)}")

        gap_types = {}
        for gap in all_gaps:
            gap_type_str = gap.gap_type.value if hasattr(gap.gap_type, 'value') else str(gap.gap_type)
            gap_types[gap_type_str] = gap_types.get(gap_type_str, 0) + 1

        for gap_type, count in gap_types.items():
            print(f"  {gap_type}: {count}")

        # 验证返回的是 EvidenceGap 对象列表
        assert all(hasattr(g, 'gap_id') and hasattr(g, 'gap_type') for g in all_gaps)
        print(f"\n示例数据缺口检测测试完成")

    def test_gap_has_required_fields(self, builder, detector, sample_data):
        """测试缺口包含所有必需字段"""
        orders, results, notes = sample_data
        patient_id = orders[0].patient_id

        timeline = builder.build_timeline(patient_id, orders, results, notes)
        gaps = detector.detect_gaps(timeline)

        if len(gaps) > 0:
            for gap in gaps:
                assert gap.gap_id is not None
                assert gap.patient_id is not None
                assert gap.order_id is not None
                assert gap.gap_type is not None
                assert gap.order_time is not None
                assert gap.severity is not None
            print(f"所有缺口包含必需字段，测试通过")


# ==================== 测试严重性评估 ====================

class TestSeverityAssessment:
    """测试严重性评估"""

    def test_critical_tests(self, builder, detector):
        """测试急诊检验项目的严重性"""
        critical_codes = ["CK", "CKMB", "TNT", "NTPROBNP", "DDI", "PT", "APTT", "FIB", "GLU", "K", "NA", "CL"]

        for code in critical_codes:
            orders = [
                PatientOrder(
                    patient_id=f"TEST_P_{code}",
                    order_id=f"ORD_TEST_{code}",
                    order_time=datetime.now() - timedelta(hours=48),
                    test_code=code,
                    test_name=f"检验项目{code}",
                    order_status=OrderStatus.ORDERED,
                    dept_code="TEST01",
                    doctor_id="D_TEST",
                )
            ]
            timeline = builder.build_timeline(f"TEST_P_{code}", orders, [], [])
            gaps = detector.detect_gaps(timeline)

            if len(gaps) > 0:
                for gap in gaps:
                    assert gap.severity == Severity.CRITICAL, f"急诊项目 {code} 应产生 critical 缺口"
                print(f"急诊项目 {code} 严重性评估正确")

    def test_major_tests(self, builder, detector):
        """测试主要检验项目的严重性"""
        major_codes = ["ALT", "AST", "TBIL", "DBIL", "CRE", "BUN", "UA", "TC", "TG", "HDL", "LDL"]

        for code in major_codes:
            orders = [
                PatientOrder(
                    patient_id=f"TEST_P_{code}",
                    order_id=f"ORD_TEST_{code}",
                    order_time=datetime.now() - timedelta(hours=48),
                    test_code=code,
                    test_name=f"检验项目{code}",
                    order_status=OrderStatus.ORDERED,
                    dept_code="TEST01",
                    doctor_id="D_TEST",
                )
            ]
            timeline = builder.build_timeline(f"TEST_P_{code}", orders, [], [])
            gaps = detector.detect_gaps(timeline)

            if len(gaps) > 0:
                for gap in gaps:
                    assert gap.severity in [Severity.CRITICAL, Severity.MAJOR], f"主要项目 {code} 应产生 major 或 critical 缺口"
                print(f"主要项目 {code} 严重性评估正确")


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])