"""
HIS数据读取器 - 检验召回遗漏证据缺口检测器
支持从 Excel/CSV 文件导入医嘱数据、检验结果、病历记录
"""

import csv
from datetime import datetime
from pathlib import Path
from typing import List, Optional, Any

import pandas as pd
from dateutil import parser as date_parser

from src.data_models import (
    PatientOrder,
    LabResult,
    ClinicalNote,
    OrderStatus,
    ResultStatus,
    NoteType,
)


class HisDataLoader:
    """HIS数据读取器，支持从 Excel/CSV 文件导入数据"""

    # 医嘱数据必填字段
    ORDERS_REQUIRED_COLUMNS = [
        "patient_id",
        "order_id",
        "order_time",
        "test_code",
        "test_name",
        "order_status",
        "dept_code",
        "doctor_id",
    ]

    # 检验结果必填字段
    RESULTS_REQUIRED_COLUMNS = [
        "patient_id",
        "result_id",
        "order_id",
        "result_time",
        "result_status",
    ]

    # 病历记录必填字段
    NOTES_REQUIRED_COLUMNS = [
        "patient_id",
        "note_id",
        "note_time",
        "note_type",
        "content",
        "admission_time",
        "primary_diagnosis",
    ]

    def __init__(self, base_path: Optional[str] = None):
        """
        初始化数据读取器

        Args:
            base_path: 基础路径，用于解析相对路径
        """
        self.base_path = Path(base_path) if base_path else Path.cwd()

    def _resolve_path(self, file_path: str) -> Path:
        """解析文件路径，支持相对路径和绝对路径"""
        p = Path(file_path)
        if p.is_absolute():
            return p
        return self.base_path / p

    def _read_csv(self, file_path: Path) -> pd.DataFrame:
        """读取 CSV 文件"""
        with open(file_path, "r", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            rows = list(reader)
        return pd.DataFrame(rows)

    def _read_excel(self, file_path: Path) -> pd.DataFrame:
        """读取 Excel 文件（.xlsx 或 .xls）"""
        return pd.read_excel(file_path, engine="openpyxl" if file_path.suffix == ".xlsx" else "xlrd")

    def _load_file(self, file_path: str) -> pd.DataFrame:
        """
        根据文件扩展名加载数据文件

        Args:
            file_path: 文件路径

        Returns:
            pandas DataFrame
        """
        path = self._resolve_path(file_path)
        suffix = path.suffix.lower()

        if not path.exists():
            raise FileNotFoundError(f"文件不存在: {path}")

        if suffix == ".csv":
            return self._read_csv(path)
        elif suffix in [".xlsx", ".xls"]:
            return self._read_excel(path)
        else:
            raise ValueError(f"不支持的文件格式: {suffix}，仅支持 .csv、.xlsx、.xls")

    def _validate_required_columns(
        self, df: pd.DataFrame, required_columns: List[str], file_name: str
    ) -> None:
        """
        验证必填字段是否存在

        Args:
            df: 数据DataFrame
            required_columns: 必填字段列表
            file_name: 文件名（用于错误提示）

        Raises:
            ValueError: 当必填字段缺失时
        """
        missing_columns = set(required_columns) - set(df.columns)
        if missing_columns:
            raise ValueError(
                f"文件 {file_name} 缺少必填字段: {', '.join(missing_columns)}"
            )

    def _parse_datetime(self, value: Any) -> Optional[datetime]:
        """
        解析日期时间字符串

        Args:
            value: 日期时间值

        Returns:
            datetime 对象，解析失败返回 None
        """
        if pd.isna(value) or value is None:
            return None
        if isinstance(value, datetime):
            return value
        try:
            return date_parser.parse(str(value))
        except (ValueError, TypeError):
            return None

    def _parse_date(self, value: Any) -> datetime:
        """
        解析日期（不允许为空）

        Args:
            value: 日期值

        Returns:
            datetime 对象

        Raises:
            ValueError: 日期解析失败
        """
        if pd.isna(value) or value is None:
            raise ValueError(f"日期字段不能为空: {value}")
        if isinstance(value, datetime):
            return value
        try:
            return date_parser.parse(str(value))
        except (ValueError, TypeError):
            raise ValueError(f"无法解析日期: {value}")

    def _basic_cleaning(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        基本数据清洗

        Args:
            df: 原始DataFrame

        Returns:
            清洗后的DataFrame
        """
        # 复制避免修改原始数据
        df = df.copy()

        # 去除所有字符串字段的首尾空格
        for col in df.columns:
            if df[col].dtype == object:
                df[col] = df[col].apply(lambda x: x.strip() if isinstance(x, str) else x)

        # 标准化列名（转小写）
        df.columns = [col.lower().strip() for col in df.columns]

        return df

    def _row_to_patient_order(self, row: pd.Series) -> PatientOrder:
        """
        将 DataFrame 行转换为 PatientOrder 对象

        Args:
            row: DataFrame行

        Returns:
            PatientOrder 对象
        """
        return PatientOrder(
            patient_id=str(row["patient_id"]),
            order_id=str(row["order_id"]),
            order_time=self._parse_date(row["order_time"]),
            test_code=str(row["test_code"]),
            test_name=str(row["test_name"]),
            order_status=self._parse_order_status(row["order_status"]),
            dept_code=str(row["dept_code"]),
            doctor_id=str(row["doctor_id"]),
        )

    def _row_to_lab_result(self, row: pd.Series) -> LabResult:
        """
        将 DataFrame 行转换为 LabResult 对象

        Args:
            row: DataFrame行

        Returns:
            LabResult 对象
        """
        return LabResult(
            patient_id=str(row["patient_id"]),
            result_id=str(row["result_id"]),
            order_id=str(row["order_id"]),
            result_time=self._parse_date(row["result_time"]),
            result_status=self._parse_result_status(row["result_status"]),
            result_value=str(row["result_value"]) if pd.notna(row.get("result_value")) else None,
            result_unit=str(row["result_unit"]) if pd.notna(row.get("result_unit")) else None,
            result_text=str(row["result_text"]) if pd.notna(row.get("result_text")) else None,
            reference_range=str(row["reference_range"]) if pd.notna(row.get("reference_range")) else None,
        )

    def _row_to_clinical_note(self, row: pd.Series) -> ClinicalNote:
        """
        将 DataFrame 行转换为 ClinicalNote 对象

        Args:
            row: DataFrame行

        Returns:
            ClinicalNote 对象
        """
        discharge_time = None
        if pd.notna(row.get("discharge_time")):
            discharge_time = self._parse_datetime(row["discharge_time"])

        secondary_diagnoses = []
        if pd.notna(row.get("secondary_diagnoses")):
            diag_str = str(row["secondary_diagnoses"])
            # 支持多种分隔符
            for sep in [";", "；", ",", "，"]:
                if sep in diag_str:
                    secondary_diagnoses = [d.strip() for d in diag_str.split(sep) if d.strip()]
                    break
            else:
                secondary_diagnoses = [diag_str] if diag_str else []

        return ClinicalNote(
            patient_id=str(row["patient_id"]),
            note_id=str(row["note_id"]),
            note_time=self._parse_date(row["note_time"]),
            note_type=self._parse_note_type(row["note_type"]),
            content=str(row["content"]),
            admission_time=self._parse_date(row["admission_time"]),
            discharge_time=discharge_time,
            primary_diagnosis=str(row["primary_diagnosis"]),
            secondary_diagnoses=secondary_diagnoses,
        )

    def _parse_order_status(self, status: Any) -> OrderStatus:
        """解析医嘱状态"""
        status_str = str(status).lower().strip()
        status_map = {
            "ordered": OrderStatus.ORDERED,
            "开立": OrderStatus.ORDERED,
            "已开立": OrderStatus.ORDERED,
            "performed": OrderStatus.PERFORMED,
            "执行": OrderStatus.PERFORMED,
            "已执行": OrderStatus.PERFORMED,
            "cancelled": OrderStatus.CANCELLED,
            "取消": OrderStatus.CANCELLED,
            "已取消": OrderStatus.CANCELLED,
            "completed": OrderStatus.COMPLETED,
            "完成": OrderStatus.COMPLETED,
            "已完成": OrderStatus.COMPLETED,
        }
        return status_map.get(status_str, OrderStatus.ORDERED)

    def _parse_result_status(self, status: Any) -> ResultStatus:
        """解析检验结果状态"""
        status_str = str(status).lower().strip()
        status_map = {
            "pending": ResultStatus.PENDING,
            "待返回": ResultStatus.PENDING,
            "待检": ResultStatus.PENDING,
            "returned": ResultStatus.RETURNED,
            "返回": ResultStatus.RETURNED,
            "已返回": ResultStatus.RETURNED,
            "cancelled": ResultStatus.CANCELLED,
            "取消": ResultStatus.CANCELLED,
            "已取消": ResultStatus.CANCELLED,
            "abnormal": ResultStatus.ABNORMAL,
            "异常": ResultStatus.ABNORMAL,
        }
        return status_map.get(status_str, ResultStatus.PENDING)

    def _parse_note_type(self, note_type: Any) -> NoteType:
        """解析病历类型"""
        note_type_str = str(note_type).lower().strip()
        type_map = {
            "admission": NoteType.ADMISSION,
            "入院": NoteType.ADMISSION,
            "入院记录": NoteType.ADMISSION,
            "progress": NoteType.PROGRESS,
            "病程": NoteType.PROGRESS,
            "病程记录": NoteType.PROGRESS,
            "discharge": NoteType.DISCHARGE,
            "出院": NoteType.DISCHARGE,
            "出院记录": NoteType.DISCHARGE,
            "operative": NoteType.OPERATIVE,
            "手术": NoteType.OPERATIVE,
            "手术记录": NoteType.OPERATIVE,
            "other": NoteType.OTHER,
            "其他": NoteType.OTHER,
        }
        return type_map.get(note_type_str, NoteType.OTHER)

    def load_orders(self, file_path: str) -> List[PatientOrder]:
        """
        加载医嘱数据

        Args:
            file_path: 医嘱数据文件路径（CSV 或 Excel）

        Returns:
            PatientOrder 对象列表

        Raises:
            FileNotFoundError: 文件不存在
            ValueError: 数据格式错误或缺少必填字段
        """
        df = self._load_file(file_path)
        df = self._basic_cleaning(df)
        self._validate_required_columns(df, self.ORDERS_REQUIRED_COLUMNS, file_path)

        orders = []
        for _, row in df.iterrows():
            try:
                order = self._row_to_patient_order(row)
                orders.append(order)
            except Exception as e:
                raise ValueError(f"解析医嘱数据行失败: {e}, 行数据: {row.to_dict()}")

        return orders

    def load_results(self, file_path: str) -> List[LabResult]:
        """
        加载检验结果数据

        Args:
            file_path: 检验结果数据文件路径（CSV 或 Excel）

        Returns:
            LabResult 对象列表

        Raises:
            FileNotFoundError: 文件不存在
            ValueError: 数据格式错误或缺少必填字段
        """
        df = self._load_file(file_path)
        df = self._basic_cleaning(df)
        self._validate_required_columns(df, self.RESULTS_REQUIRED_COLUMNS, file_path)

        results = []
        for _, row in df.iterrows():
            try:
                result = self._row_to_lab_result(row)
                results.append(result)
            except Exception as e:
                raise ValueError(f"解析检验结果数据行失败: {e}, 行数据: {row.to_dict()}")

        return results

    def load_clinical_notes(self, file_path: str) -> List[ClinicalNote]:
        """
        加载病历记录数据

        Args:
            file_path: 病历记录数据文件路径（CSV 或 Excel）

        Returns:
            ClinicalNote 对象列表

        Raises:
            FileNotFoundError: 文件不存在
            ValueError: 数据格式错误或缺少必填字段
        """
        df = self._load_file(file_path)
        df = self._basic_cleaning(df)
        self._validate_required_columns(df, self.NOTES_REQUIRED_COLUMNS, file_path)

        notes = []
        for _, row in df.iterrows():
            try:
                note = self._row_to_clinical_note(row)
                notes.append(note)
            except Exception as e:
                raise ValueError(f"解析病历记录数据行失败: {e}, 行数据: {row.to_dict()}")

        return notes

    def load_all(
        self,
        orders_file: str,
        results_file: str,
        notes_file: str,
    ) -> tuple:
        """
        批量加载所有数据

        Args:
            orders_file: 医嘱数据文件路径
            results_file: 检验结果数据文件路径
            notes_file: 病历记录数据文件路径

        Returns:
            tuple: (List[PatientOrder], List[LabResult], List[ClinicalNote])
        """
        orders = self.load_orders(orders_file)
        results = self.load_results(results_file)
        notes = self.load_clinical_notes(notes_file)
        return orders, results, notes