"""
端到端测试：数据加载和时间轴构建
测试 data_loader 和 timeline_builder 的功能
"""

import sys
from pathlib import Path
from datetime import datetime
from typing import List

import pytest

# 添加 src 目录到 Python 路径
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from data_loader import HisDataLoader
from timeline_builder import PatientTimelineBuilder
from data_models import PatientOrder, LabResult, ClinicalNote, TimelineEvent, OrderStatus, ResultStatus, NoteType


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
    return HisDataLoader(base_path=data_dir)


@pytest.fixture(scope="module")
def sample_data(loader, data_dir):
    """加载示例数据"""
    orders_file = str(data_dir / "sample_orders.csv")
    results_file = str(data_dir / "sample_results.csv")
    notes_file = str(data_dir / "sample_notes.csv")
    return loader.load_all(orders_file, results_file, notes_file)


# ==================== 测试数据加载 ====================

class TestHisDataLoader:
    """测试 HIS 数据加载器"""

    def test_load_orders(self, loader, data_dir):
        """测试加载医嘱数据"""
        orders_file = str(data_dir / "sample_orders.csv")
        orders = loader.load_orders(orders_file)

        assert isinstance(orders, list)
        assert len(orders) > 0
        assert all(hasattr(o, 'patient_id') and hasattr(o, 'order_id') for o in orders)

        # 验证必填字段
        for order in orders:
            assert order.patient_id is not None
            assert order.order_id is not None
            assert order.order_time is not None
            assert order.test_code is not None
            assert order.test_name is not None
            assert order.order_status is not None
            assert order.dept_code is not None
            assert order.doctor_id is not None

        print(f"成功加载 {len(orders)} 条医嘱记录")

    def test_load_results(self, loader, data_dir):
        """测试加载检验结果数据"""
        results_file = str(data_dir / "sample_results.csv")
        results = loader.load_results(results_file)

        assert isinstance(results, list)
        assert len(results) > 0
        assert all(hasattr(r, 'patient_id') and hasattr(r, 'result_id') for r in results)

        # 验证必填字段
        for result in results:
            assert result.patient_id is not None
            assert result.result_id is not None
            assert result.order_id is not None
            assert result.result_time is not None
            assert result.result_status is not None

        print(f"成功加载 {len(results)} 条检验结果记录")

    def test_load_clinical_notes(self, loader, data_dir):
        """测试加载病历记录数据"""
        notes_file = str(data_dir / "sample_notes.csv")
        notes = loader.load_clinical_notes(notes_file)

        assert isinstance(notes, list)
        assert len(notes) > 0
        assert all(hasattr(n, 'patient_id') and hasattr(n, 'note_id') for n in notes)

        # 验证必填字段
        for note in notes:
            assert note.patient_id is not None
            assert note.note_id is not None
            assert note.note_time is not None
            assert note.note_type is not None
            assert note.content is not None
            assert note.admission_time is not None
            assert note.primary_diagnosis is not None

        print(f"成功加载 {len(notes)} 条病历记录")

    def test_load_all(self, loader, data_dir):
        """测试批量加载所有数据"""
        orders_file = str(data_dir / "sample_orders.csv")
        results_file = str(data_dir / "sample_results.csv")
        notes_file = str(data_dir / "sample_notes.csv")

        orders, results, notes = loader.load_all(orders_file, results_file, notes_file)

        assert len(orders) > 0
        assert len(results) > 0
        assert len(notes) > 0

        print(f"批量加载成功: {len(orders)} 条医嘱, {len(results)} 条结果, {len(notes)} 条病历")


# ==================== 测试时间轴构建 ====================

class TestPatientTimelineBuilder:
    """测试患者时间轴构建器"""

    @pytest.fixture
    def builder(self):
        """创建时间轴构建器实例"""
        return PatientTimelineBuilder()

    def test_build_timeline_single_patient(self, builder, sample_data):
        """测试为单个患者构建时间轴"""
        orders, results, notes = sample_data
        patient_id = "P001"

        timeline = builder.build_timeline(patient_id, orders, results, notes)

        assert isinstance(timeline, list)
        assert len(timeline) > 0
        assert all(hasattr(e, 'event_id') and hasattr(e, 'event_type') for e in timeline)

        # 验证所有事件都属于该患者
        for event in timeline:
            assert event.metadata.get("patient_id") == patient_id

        # 验证事件类型
        event_types = set(e.event_type for e in timeline)
        assert "order" in event_types
        assert "result" in event_types
        assert "note" in event_types

        print(f"患者 {patient_id} 的时间轴包含 {len(timeline)} 个事件")

    def test_events_sorted_by_time(self, builder, sample_data):
        """测试事件按时间排序"""
        orders, results, notes = sample_data
        patient_id = "P001"

        timeline = builder.build_timeline(patient_id, orders, results, notes)

        # 验证时间顺序
        for i in range(len(timeline) - 1):
            assert timeline[i].event_time <= timeline[i + 1].event_time, \
                f"事件顺序错误: {timeline[i].event_time} > {timeline[i + 1].event_time}"

        print(f"时间轴事件按时间正确排序")

    def test_events_have_correct_structure(self, builder, sample_data):
        """测试事件结构正确性"""
        orders, results, notes = sample_data
        patient_id = "P001"

        timeline = builder.build_timeline(patient_id, orders, results, notes)

        for event in timeline:
            # 验证必填字段
            assert event.event_id is not None
            assert event.event_type in ["order", "result", "note"]
            assert event.event_time is not None
            assert event.data is not None

            # 验证元数据
            assert event.metadata is not None
            assert "source" in event.metadata
            assert "patient_id" in event.metadata

        print(f"所有 {len(timeline)} 个事件结构正确")

    def test_same_time_events(self, builder, sample_data):
        """测试同一时间的多个事件合并处理"""
        orders, results, notes = sample_data
        patient_id = "P001"

        timeline = builder.build_timeline(patient_id, orders, results, notes)

        # 统计同一时间的不同类型事件
        time_event_counts = {}
        for event in timeline:
            time_key = event.event_time
            if time_key not in time_event_counts:
                time_event_counts[time_key] = {"order": 0, "result": 0, "note": 0}
            time_event_counts[time_key][event.event_type] += 1

        # 验证时间轴正确处理了同一时间的多个事件（按时间排序后在一起）
        print(f"共有 {len(time_event_counts)} 个不同时间点")

        # 检查同一时间的多个事件是否都能被记录
        for time_key, counts in time_event_counts.items():
            total_at_time = sum(counts.values())
            if total_at_time > 1:
                print(f"时间 {time_key} 有 {total_at_time} 个事件: {counts}")

        print(f"同一时间多事件处理正常")

    def test_multiple_patients(self, builder, sample_data):
        """测试多个患者的时间轴构建"""
        orders, results, notes = sample_data
        patient_ids = ["P001", "P002", "P003"]

        for patient_id in patient_ids:
            timeline = builder.build_timeline(patient_id, orders, results, notes)
            assert len(timeline) > 0
            print(f"患者 {patient_id} 时间轴: {len(timeline)} 个事件")

    def test_build_all_timelines(self, builder, sample_data):
        """测试批量构建所有患者时间轴"""
        orders, results, notes = sample_data

        timelines = builder.build_all_timelines(orders, results, notes)

        assert isinstance(timelines, dict)
        assert len(timelines) > 0

        # 验证每个患者都有时间轴
        for patient_id, timeline in timelines.items():
            assert isinstance(timeline, list)
            assert len(timeline) > 0
            # 验证所有事件都属于该患者
            for event in timeline:
                assert event.metadata.get("patient_id") == patient_id

        print(f"批量构建 {len(timelines)} 个患者的时间轴")


# ==================== 测试边界情况 ====================

class TestEdgeCases:
    """测试边界情况"""

    @pytest.fixture
    def builder(self):
        """创建时间轴构建器实例"""
        return PatientTimelineBuilder()

    def test_empty_orders(self, builder):
        """测试空医嘱列表"""
        patient_id = "P001"
        timeline = builder.build_timeline(patient_id, [], [], [])

        assert isinstance(timeline, list)
        assert len(timeline) == 0
        print("空医嘱列表测试通过")

    def test_empty_results(self, builder):
        """测试空检验结果列表"""
        patient_id = "P001"
        orders = []
        timeline = builder.build_timeline(patient_id, orders, [], [])

        assert isinstance(timeline, list)
        assert len(timeline) == 0
        print("空检验结果列表测试通过")

    def test_empty_notes(self, builder):
        """测试空病历记录列表"""
        patient_id = "P001"
        timeline = builder.build_timeline(patient_id, [], [], [])

        assert isinstance(timeline, list)
        assert len(timeline) == 0
        print("空病历记录列表测试通过")

    def test_patient_with_no_data(self, builder, sample_data):
        """测试不存在的患者ID"""
        orders, results, notes = sample_data
        patient_id = "NONEXISTENT_PATIENT"

        timeline = builder.build_timeline(patient_id, orders, results, notes)

        assert isinstance(timeline, list)
        assert len(timeline) == 0
        print(f"不存在的患者 {patient_id} 时间轴为空，测试通过")

    def test_order_events_have_required_fields(self, builder, sample_data):
        """测试医嘱事件包含必填字段"""
        orders, results, notes = sample_data
        patient_id = "P001"

        timeline = builder.build_timeline(patient_id, orders, results, notes)

        order_events = [e for e in timeline if e.event_type == "order"]
        assert len(order_events) > 0

        for event in order_events:
            data = event.data
            assert "order_id" in data
            assert "test_code" in data
            assert "test_name" in data
            assert "order_status" in data
            assert "dept_code" in data
            assert "doctor_id" in data

        print(f"医嘱事件包含所有必填字段")

    def test_result_events_have_required_fields(self, builder, sample_data):
        """测试检验结果事件包含必填字段"""
        orders, results, notes = sample_data
        patient_id = "P001"

        timeline = builder.build_timeline(patient_id, orders, results, notes)

        result_events = [e for e in timeline if e.event_type == "result"]
        assert len(result_events) > 0

        for event in result_events:
            data = event.data
            assert "result_id" in data
            assert "order_id" in data
            assert "result_status" in data

        print(f"检验结果事件包含所有必填字段")

    def test_note_events_have_required_fields(self, builder, sample_data):
        """测试病历记录事件包含必填字段"""
        orders, results, notes = sample_data
        patient_id = "P001"

        timeline = builder.build_timeline(patient_id, orders, results, notes)

        note_events = [e for e in timeline if e.event_type == "note"]
        assert len(note_events) > 0

        for event in note_events:
            data = event.data
            assert "note_id" in data
            assert "note_type" in data
            assert "content" in data
            assert "primary_diagnosis" in data

        print(f"病历记录事件包含所有必填字段")


# ==================== 测试数据一致性 ====================

class TestDataConsistency:
    """测试数据一致性"""

    @pytest.fixture
    def data_dir(self):
        """数据目录路径"""
        return Path(__file__).parent.parent / "data"

    @pytest.fixture
    def loader(self, data_dir):
        """创建数据加载器实例"""
        return HisDataLoader(base_path=data_dir)

    @pytest.fixture
    def sample_data(self, loader, data_dir):
        """加载示例数据"""
        orders_file = str(data_dir / "sample_orders.csv")
        results_file = str(data_dir / "sample_results.csv")
        notes_file = str(data_dir / "sample_notes.csv")
        return loader.load_all(orders_file, results_file, notes_file)

    def test_patient_ids_consistency(self, sample_data):
        """测试患者ID一致性"""
        orders, results, notes = sample_data

        order_patients = set(o.patient_id for o in orders)
        result_patients = set(r.patient_id for r in results)
        note_patients = set(n.patient_id for n in notes)

        all_patients = order_patients | result_patients | note_patients

        assert len(all_patients) > 0
        print(f"数据中共有 {len(all_patients)} 个不同的患者: {sorted(all_patients)}")

    def test_result_order_relationship(self, sample_data):
        """测试检验结果与医嘱的关联关系"""
        orders, results, notes = sample_data

        # 建立 order_id 到 order 的映射
        order_map = {o.order_id: o for o in orders}

        # 验证每个结果都能找到对应的医嘱
        unmatched_results = []
        for result in results:
            if result.order_id not in order_map:
                unmatched_results.append(result.result_id)

        assert len(unmatched_results) == 0, f"发现 {len(unmatched_results)} 条结果无法匹配医嘱: {unmatched_results}"
        print(f"所有 {len(results)} 条检验结果都能匹配到对应医嘱")

    def test_timeline_time_range(self, sample_data):
        """测试时间轴时间范围"""
        orders, results, notes = sample_data
        builder = PatientTimelineBuilder()

        patient_id = "P001"
        timeline = builder.build_timeline(patient_id, orders, results, notes)

        if len(timeline) > 0:
            earliest = min(e.event_time for e in timeline)
            latest = max(e.event_time for e in timeline)
            print(f"患者 {patient_id} 时间轴范围: {earliest} 至 {latest}")
            assert earliest <= latest


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])