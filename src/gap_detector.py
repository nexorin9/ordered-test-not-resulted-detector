"""
证据缺口检测引擎 - 检验召回遗漏证据缺口检测器
核心逻辑：遍历患者时间轴，检测「开了没做」「做了没回」「回了没录」三类缺口
"""

from datetime import datetime, timedelta
from typing import List, Dict, Optional
import uuid

from src.data_models import (
    TimelineEvent,
    EvidenceGap,
    GapType,
    Severity,
    OrderStatus,
    ResultStatus,
)


# 默认时间窗口配置（单位：小时）
DEFAULT_TIME_WINDOWS = {
    "ordered_not_performed": 24,    # 开了没做：24小时内未执行
    "performed_not_returned": 48,   # 做了没回：48小时内未返回结果
    "returned_not_recorded": 24,     # 回了没录：24小时内未录入病历
}


class GapDetector:
    """证据缺口检测器"""

    def __init__(self, time_windows: Optional[Dict[str, int]] = None):
        """
        初始化缺口检测器

        Args:
            time_windows: 时间窗口配置（小时），默认为 DEFAULT_TIME_WINDOWS
        """
        self.time_windows = time_windows or DEFAULT_TIME_WINDOWS.copy()

    def detect_gaps(self, timeline: List[TimelineEvent]) -> List[EvidenceGap]:
        """
        检测患者时间轴中的所有证据缺口

        Args:
            timeline: 患者时间轴事件列表（已按时间排序）

        Returns:
            List[EvidenceGap]: 检测到的证据缺口列表
        """
        gaps: List[EvidenceGap] = []

        if not timeline:
            return gaps

        # 获取患者ID
        patient_id = timeline[0].metadata.get("patient_id", "unknown")

        # 按医嘱ID分组事件
        order_events = self._group_events_by_order(timeline)

        # 检测三类缺口
        gaps.extend(self._detect_ordered_not_performed(timeline, order_events, patient_id))
        gaps.extend(self._detect_performed_not_returned(timeline, order_events, patient_id))
        gaps.extend(self._detect_returned_not_recorded(timeline, order_events, patient_id))

        return gaps

    def _group_events_by_order(self, timeline: List[TimelineEvent]) -> Dict[str, List[TimelineEvent]]:
        """
        按医嘱ID分组时间轴事件

        Args:
            timeline: 患者时间轴事件列表

        Returns:
            Dict[str, List[TimelineEvent]]: 以医嘱ID为键的事件字典
        """
        order_events: Dict[str, List[TimelineEvent]] = {}

        for event in timeline:
            if event.event_type == "order":
                order_id = event.data.get("order_id")
                if order_id:
                    if order_id not in order_events:
                        order_events[order_id] = []
                    order_events[order_id].append(event)

            elif event.event_type == "result":
                order_id = event.data.get("order_id")
                if order_id:
                    if order_id not in order_events:
                        order_events[order_id] = []
                    order_events[order_id].append(event)

        return order_events

    def _detect_ordered_not_performed(
        self,
        timeline: List[TimelineEvent],
        order_events: Dict[str, List[TimelineEvent]],
        patient_id: str,
    ) -> List[EvidenceGap]:
        """
        检测「开了没做」类型的缺口
        医嘱发出后超过时间窗口未执行（无 performed 事件）

        Args:
            timeline: 患者时间轴事件列表
            order_events: 按医嘱ID分组的事件
            patient_id: 患者ID

        Returns:
            List[EvidenceGap]: 检测到的证据缺口列表
        """
        gaps: List[EvidenceGap] = []
        time_window = self.time_windows.get("ordered_not_performed", 24)

        for order_id, events in order_events.items():
            # 找到医嘱事件
            order_event = None
            for event in events:
                if event.event_type == "order":
                    order_event = event
                    break

            if not order_event:
                continue

            # 检查是否有执行事件
            has_performed = any(
                e.event_type == "order" and e.data.get("order_status") == OrderStatus.PERFORMED.value
                for e in events
            )

            if has_performed:
                continue

            # 检查医嘱状态是否为已取消
            order_status = order_event.data.get("order_status")
            if order_status == OrderStatus.CANCELLED.value:
                continue

            # 检查是否超时
            order_time = order_event.event_time
            now = datetime.now()

            # 如果医嘱是过去的，使用当前时间判断；如果是最近的，使用最后事件时间
            last_event_time = timeline[-1].event_time if timeline else now
            check_time = min(now, last_event_time)

            if check_time - order_time > timedelta(hours=time_window):
                # 查找关联的检验项目信息
                test_code = order_event.data.get("test_code")
                test_name = order_event.data.get("test_name")
                dept_code = order_event.data.get("dept_code")

                gap = EvidenceGap(
                    gap_id=f"gap_{uuid.uuid4().hex[:12]}",
                    patient_id=patient_id,
                    order_id=order_id,
                    gap_type=GapType.ORDERED_NOT_PERFORMED,
                    order_time=order_time,
                    expected_result_time=order_time + timedelta(hours=time_window),
                    test_code=test_code,
                    test_name=test_name,
                    dept_code=dept_code,
                    severity=self._assess_gap_severity(GapType.ORDERED_NOT_PERFORMED, test_code),
                )
                gaps.append(gap)

        return gaps

    def _detect_performed_not_returned(
        self,
        timeline: List[TimelineEvent],
        order_events: Dict[str, List[TimelineEvent]],
        patient_id: str,
    ) -> List[EvidenceGap]:
        """
        检测「做了没回」类型的缺口
        检验执行后超过时间窗口未返回结果（无 returned 结果事件）

        Args:
            timeline: 患者时间轴事件列表
            order_events: 按医嘱ID分组的事件
            patient_id: 患者ID

        Returns:
            List[EvidenceGap]: 检测到的证据缺口列表
        """
        gaps: List[EvidenceGap] = []
        time_window = self.time_windows.get("performed_not_returned", 48)

        for order_id, events in order_events.items():
            # 找到医嘱事件
            order_event = None
            for event in events:
                if event.event_type == "order":
                    order_event = event
                    break

            if not order_event:
                continue

            # 检查是否有执行事件（医嘱状态为 performed）
            performed_event = None
            for event in events:
                if event.event_type == "order" and event.data.get("order_status") == OrderStatus.PERFORMED.value:
                    performed_event = event
                    break

            if not performed_event:
                continue

            # 检查是否有结果返回事件
            has_result = any(
                e.event_type == "result" and e.data.get("result_status") == ResultStatus.RETURNED.value
                for e in events
            )

            if has_result:
                continue

            # 检查是否超时
            performed_time = performed_event.event_time
            now = datetime.now()
            last_event_time = timeline[-1].event_time if timeline else now
            check_time = min(now, last_event_time)

            if check_time - performed_time > timedelta(hours=time_window):
                test_code = order_event.data.get("test_code")
                test_name = order_event.data.get("test_name")
                dept_code = order_event.data.get("dept_code")

                gap = EvidenceGap(
                    gap_id=f"gap_{uuid.uuid4().hex[:12]}",
                    patient_id=patient_id,
                    order_id=order_id,
                    gap_type=GapType.PERFORMED_NOT_RETURNED,
                    order_time=order_event.event_time,
                    expected_result_time=performed_time + timedelta(hours=time_window),
                    test_code=test_code,
                    test_name=test_name,
                    dept_code=dept_code,
                    severity=self._assess_gap_severity(GapType.PERFORMED_NOT_RETURNED, test_code),
                )
                gaps.append(gap)

        return gaps

    def _detect_returned_not_recorded(
        self,
        timeline: List[TimelineEvent],
        order_events: Dict[str, List[TimelineEvent]],
        patient_id: str,
    ) -> List[EvidenceGap]:
        """
        检测「回了没录」类型的缺口
        检验结果返回后超过时间窗口未录入病历（无相关 note 事件记录该结果）

        Args:
            timeline: 患者时间轴事件列表
            order_events: 按医嘱ID分组的事件
            patient_id: 患者ID

        Returns:
            List[EvidenceGap]: 检测到的证据缺口列表
        """
        gaps: List[EvidenceGap] = []
        time_window = self.time_windows.get("returned_not_recorded", 24)

        for order_id, events in order_events.items():
            # 找到结果返回事件
            result_event = None
            for event in events:
                if event.event_type == "result" and event.data.get("result_status") == ResultStatus.RETURNED.value:
                    result_event = event
                    break

            if not result_event:
                continue

            # 检查是否有病历记录该结果（通过搜索 note 事件内容）
            has_note_record = False
            result_value = result_event.data.get("result_value", "")
            result_text = result_event.data.get("result_text", "")

            for event in timeline:
                if event.event_type == "note":
                    content = event.data.get("content", "")
                    # 简单检查病历内容是否提及该检验结果
                    if result_value and result_value in content:
                        has_note_record = True
                        break
                    if result_text and result_text in content:
                        has_note_record = True
                        break

            if has_note_record:
                continue

            # 找到关联的医嘱事件
            order_event = None
            for event in events:
                if event.event_type == "order":
                    order_event = event
                    break

            # 检查是否超时
            result_time = result_event.event_time
            now = datetime.now()
            last_event_time = timeline[-1].event_time if timeline else now
            check_time = min(now, last_event_time)

            if check_time - result_time > timedelta(hours=time_window):
                test_code = order_event.data.get("test_code") if order_event else None
                test_name = order_event.data.get("test_name") if order_event else None
                dept_code = order_event.data.get("dept_code") if order_event else None

                # 找到关联的病历记录ID
                clinical_note_id = None
                for event in timeline:
                    if event.event_type == "note":
                        clinical_note_id = event.data.get("note_id")
                        break

                gap = EvidenceGap(
                    gap_id=f"gap_{uuid.uuid4().hex[:12]}",
                    patient_id=patient_id,
                    order_id=order_id,
                    gap_type=GapType.RETURNED_NOT_RECORDED,
                    order_time=order_event.event_time if order_event else result_time,
                    expected_result_time=result_time,
                    clinical_note_id=clinical_note_id,
                    test_code=test_code,
                    test_name=test_name,
                    dept_code=dept_code,
                    severity=self._assess_gap_severity(GapType.RETURNED_NOT_RECORDED, test_code),
                )
                gaps.append(gap)

        return gaps

    def _assess_gap_severity(self, gap_type: GapType, test_code: Optional[str]) -> Severity:
        """
        初步评估缺口严重性（后续 severity_assessor.py 会进一步评估）

        Args:
            gap_type: 缺口类型
            test_code: 检验项目代码

        Returns:
            Severity: 严重性等级
        """
        # 急诊检验项目代码（示例）
        critical_tests = {
            "CK", "CKMB", "TNT", "NTPROBNP",  # 心肌标志物
            "DDI", "PT", "APTT", "FIB",        # 凝血功能
            "GLU",                              # 血糖
            "K", "NA", "CL",                   # 电解质
        }

        # 主要检验项目代码（示例）
        major_tests = {
            "ALT", "AST", "TBIL", "DBIL",     # 肝功能
            "CRE", "BUN", "UA",                # 肾功能
            "TC", "TG", "HDL", "LDL",          # 血脂
        }

        if test_code:
            test_code_upper = test_code.upper()
            if test_code_upper in critical_tests:
                return Severity.CRITICAL
            if test_code_upper in major_tests:
                return Severity.MAJOR

        # 根据缺口类型默认判断
        if gap_type == GapType.ORDERED_NOT_PERFORMED:
            return Severity.MAJOR
        elif gap_type == GapType.PERFORMED_NOT_RETURNED:
            return Severity.MAJOR
        else:
            return Severity.MINOR
