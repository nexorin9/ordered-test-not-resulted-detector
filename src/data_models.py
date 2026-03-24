"""
数据模型定义 - 检验召回遗漏证据缺口检测器
使用 Pydantic BaseModel 定义核心数据结构
"""

from datetime import datetime
from enum import Enum
from typing import List, Optional, Literal

from pydantic import BaseModel, Field


class OrderStatus(str, Enum):
    """医嘱状态枚举"""
    ORDERED = "ordered"          # 已开立
    PERFORMED = "performed"      # 已执行
    CANCELLED = "cancelled"      # 已取消
    COMPLETED = "completed"      # 已完成


class ResultStatus(str, Enum):
    """检验结果状态枚举"""
    PENDING = "pending"          # 待返回
    RETURNED = "returned"        # 已返回
    CANCELLED = "cancelled"      # 已取消
    ABNORMAL = "abnormal"        # 异常


class NoteType(str, Enum):
    """病历类型枚举"""
    ADMISSION = "admission"          # 入院记录
    PROGRESS = "progress"            # 病程记录
    DISCHARGE = "discharge"          # 出院记录
    OPERATIVE = "operative"         # 手术记录
    OTHER = "other"                 # 其他


class GapType(str, Enum):
    """证据缺口类型枚举"""
    ORDERED_NOT_PERFORMED = "ordered_not_performed"      # 开了没做
    PERFORMED_NOT_RETURNED = "performed_not_returned"    # 做了没回
    RETURNED_NOT_RECORDED = "returned_not_recorded"     # 回了没录


class Severity(str, Enum):
    """严重性等级枚举"""
    CRITICAL = "critical"    # 严重
    MAJOR = "major"          # 主要
    MINOR = "minor"          # 轻微


class PatientOrder(BaseModel):
    """医嘱数据模型"""
    patient_id: str = Field(..., description="患者ID")
    order_id: str = Field(..., description="医嘱ID")
    order_time: datetime = Field(..., description="开医嘱时间")
    test_code: str = Field(..., description="检验项目代码")
    test_name: str = Field(..., description="检验项目名称")
    order_status: OrderStatus = Field(..., description="医嘱状态")
    dept_code: str = Field(..., description="开单科室代码")
    doctor_id: str = Field(..., description="开单医生ID")

    class Config:
        use_enum_values = True


class LabResult(BaseModel):
    """检验结果数据模型"""
    patient_id: str = Field(..., description="患者ID")
    result_id: str = Field(..., description="结果ID")
    order_id: str = Field(..., description="关联医嘱ID")
    result_time: datetime = Field(..., description="结果返回时间")
    result_status: ResultStatus = Field(..., description="结果状态")
    result_value: Optional[str] = Field(None, description="结果值")
    result_unit: Optional[str] = Field(None, description="结果单位")
    result_text: Optional[str] = Field(None, description="结果文本（定性描述）")
    reference_range: Optional[str] = Field(None, description="参考范围")

    class Config:
        use_enum_values = True


class ClinicalNote(BaseModel):
    """病历记录数据模型"""
    patient_id: str = Field(..., description="患者ID")
    note_id: str = Field(..., description="病历记录ID")
    note_time: datetime = Field(..., description="病历记录时间")
    note_type: NoteType = Field(..., description="病历类型")
    content: str = Field(..., description="病历内容")
    admission_time: datetime = Field(..., description="入院时间")
    discharge_time: Optional[datetime] = Field(None, description="出院时间")
    primary_diagnosis: str = Field(..., description="主要诊断")
    secondary_diagnoses: List[str] = Field(default_factory=list, description="次要诊断列表")

    class Config:
        use_enum_values = True


class EvidenceGap(BaseModel):
    """证据缺口数据模型"""
    gap_id: str = Field(..., description="缺口ID")
    patient_id: str = Field(..., description="患者ID")
    order_id: str = Field(..., description="关联医嘱ID")
    gap_type: GapType = Field(..., description="缺口类型")
    order_time: datetime = Field(..., description="医嘱开立时间")
    expected_result_time: Optional[datetime] = Field(None, description="预期结果时间")
    clinical_note_id: Optional[str] = Field(None, description="关联病历记录ID")
    severity: Severity = Field(..., description="严重性等级")
    # 新增字段用于记录更多信息
    test_code: Optional[str] = Field(None, description="检验项目代码")
    test_name: Optional[str] = Field(None, description="检验项目名称")
    dept_code: Optional[str] = Field(None, description="开单科室代码")

    class Config:
        use_enum_values = True


class GapAnalysisReport(BaseModel):
    """缺口分析报告数据模型"""
    report_id: str = Field(..., description="报告ID")
    patient_id: str = Field(..., description="患者ID")
    gaps: List[EvidenceGap] = Field(default_factory=list, description="证据缺口列表")
    diagnosis_impact_score: float = Field(..., description="诊断影响评分（0-10）")
    affected_diagnoses: List[str] = Field(default_factory=list, description="受影响的诊断列表")
    recommendations: List[str] = Field(default_factory=list, description="整改建议列表")
    # 新增汇总信息
    patient_name: Optional[str] = Field(None, description="患者姓名（脱敏）")
    admission_time: Optional[datetime] = Field(None, description="入院时间")
    discharge_time: Optional[datetime] = Field(None, description="出院时间")
    primary_diagnosis: Optional[str] = Field(None, description="主要诊断")


class GapStatistics(BaseModel):
    """缺口统计数据模型"""
    total_gaps: int = Field(..., description="缺口总数")
    by_type: dict = Field(default_factory=dict, description="按类型统计的缺口数")
    by_severity: dict = Field(default_factory=dict, description="按严重性统计的缺口数")
    avg_impact_score: float = Field(default=0.0, description="平均影响评分")
    affected_patients_count: int = Field(default=0, description="受影响患者数")
    critical_gaps_count: int = Field(default=0, description="严重缺口数")
    major_gaps_count: int = Field(default=0, description="主要缺口数")
    minor_gaps_count: int = Field(default=0, description="轻微缺口数")


class TimelineEvent(BaseModel):
    """患者时间轴事件数据模型"""
    event_id: str = Field(..., description="事件ID")
    event_type: Literal["order", "result", "note"] = Field(..., description="事件类型")
    event_time: datetime = Field(..., description="事件时间")
    data: dict = Field(..., description="事件数据（原始字典）")
    metadata: dict = Field(default_factory=dict, description="事件元数据")

    class Config:
        use_enum_values = True