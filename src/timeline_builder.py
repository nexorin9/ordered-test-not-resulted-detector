"""
患者时间轴构建器 - 检验召回遗漏证据缺口检测器
将医嘱、检验结果、病历记录按时间轴合并，为后续缺口检测提供基础数据结构
"""

from typing import List, Dict
import uuid

from src.data_models import (
    PatientOrder,
    LabResult,
    ClinicalNote,
    TimelineEvent,
)


class PatientTimelineBuilder:
    """患者事件时间轴构建器"""

    def __init__(self):
        """初始化时间轴构建器"""
        pass

    def build_timeline(
        self,
        patient_id: str,
        orders: List[PatientOrder],
        results: List[LabResult],
        notes: List[ClinicalNote],
    ) -> List[TimelineEvent]:
        """
        构建单个患者的时间轴

        Args:
            patient_id: 患者ID
            orders: 该患者的医嘱列表
            results: 该患者的检验结果列表
            notes: 该患者的病历记录列表

        Returns:
            List[TimelineEvent]: 按时间排序的事件列表
        """
        events: List[TimelineEvent] = []

        # 添加医嘱事件
        for order in orders:
            if order.patient_id == patient_id:
                event = self._order_to_event(order)
                events.append(event)

        # 添加检验结果事件
        for result in results:
            if result.patient_id == patient_id:
                event = self._result_to_event(result)
                events.append(event)

        # 添加病历记录事件
        for note in notes:
            if note.patient_id == patient_id:
                event = self._note_to_event(note)
                events.append(event)

        # 排序并合并同一时间的事件
        sorted_events = self._sort_and_merge_events(events)

        return sorted_events

    def _order_to_event(self, order: PatientOrder) -> TimelineEvent:
        """将医嘱转换为时间轴事件"""
        return TimelineEvent(
            event_id=f"evt_{uuid.uuid4().hex[:12]}",
            event_type="order",
            event_time=order.order_time,
            data={
                "order_id": order.order_id,
                "test_code": order.test_code,
                "test_name": order.test_name,
                "order_status": order.order_status,
                "dept_code": order.dept_code,
                "doctor_id": order.doctor_id,
            },
            metadata={
                "source": "order",
                "patient_id": order.patient_id,
            },
        )

    def _result_to_event(self, result: LabResult) -> TimelineEvent:
        """将检验结果转换为时间轴事件"""
        return TimelineEvent(
            event_id=f"evt_{uuid.uuid4().hex[:12]}",
            event_type="result",
            event_time=result.result_time,
            data={
                "result_id": result.result_id,
                "order_id": result.order_id,
                "result_status": result.result_status,
                "result_value": result.result_value,
                "result_unit": result.result_unit,
                "result_text": result.result_text,
                "reference_range": result.reference_range,
            },
            metadata={
                "source": "result",
                "patient_id": result.patient_id,
            },
        )

    def _note_to_event(self, note: ClinicalNote) -> TimelineEvent:
        """将病历记录转换为时间轴事件"""
        return TimelineEvent(
            event_id=f"evt_{uuid.uuid4().hex[:12]}",
            event_type="note",
            event_time=note.note_time,
            data={
                "note_id": note.note_id,
                "note_type": note.note_type,
                "content": note.content,
                "primary_diagnosis": note.primary_diagnosis,
                "secondary_diagnoses": note.secondary_diagnoses,
            },
            metadata={
                "source": "note",
                "patient_id": note.patient_id,
                "admission_time": note.admission_time.isoformat() if note.admission_time else None,
                "discharge_time": note.discharge_time.isoformat() if note.discharge_time else None,
            },
        )

    def _sort_and_merge_events(self, events: List[TimelineEvent]) -> List[TimelineEvent]:
        """
        按时间排序事件，合并同一时间的多个事件

        Args:
            events: 未排序的事件列表

        Returns:
            List[TimelineEvent]: 按时间排序的事件列表
        """
        if not events:
            return []

        # 按时间排序
        sorted_events = sorted(events, key=lambda e: e.event_time)

        return sorted_events

    def _build_patient_timelines(
        self,
        orders: List[PatientOrder],
        results: List[LabResult],
        notes: List[ClinicalNote],
    ) -> Dict[str, List[TimelineEvent]]:
        """
        批量构建所有患者的时间轴

        Args:
            orders: 所有患者的医嘱列表
            results: 所有患者的检验结果列表
            notes: 所有患者的病历记录列表

        Returns:
            Dict[str, List[TimelineEvent]]: 以患者ID为键的时间轴字典
        """
        # 获取所有患者ID
        patient_ids = set()
        for order in orders:
            patient_ids.add(order.patient_id)
        for result in results:
            patient_ids.add(result.patient_id)
        for note in notes:
            patient_ids.add(note.patient_id)

        # 为每个患者构建时间轴
        timelines: Dict[str, List[TimelineEvent]] = {}
        for patient_id in patient_ids:
            timelines[patient_id] = self.build_timeline(
                patient_id, orders, results, notes
            )

        return timelines

    def build_all_timelines(
        self,
        orders: List[PatientOrder],
        results: List[LabResult],
        notes: List[ClinicalNote],
    ) -> Dict[str, List[TimelineEvent]]:
        """
        批量构建所有患者的时间轴（_build_patient_timelines 的别名）

        Args:
            orders: 所有患者的医嘱列表
            results: 所有患者的检验结果列表
            notes: 所有患者的病历记录列表

        Returns:
            Dict[str, List[TimelineEvent]]: 以患者ID为键的时间轴字典
        """
        return self._build_patient_timelines(orders, results, notes)
