"""
LLM证据影响评估器 - 检验召回遗漏证据缺口检测器
调用 LLM API 评估每个证据缺口对患者最终诊断的潜在影响
"""

import json
import os
from typing import Dict, List, Optional, Any

import openai
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

from src.data_models import EvidenceGap, GapAnalysisReport, GapType


class LlmEvaluationResult:
    """LLM评估结果"""

    def __init__(
        self,
        impact_score: float,
        affected_diagnoses: List[str],
        reasoning: str,
        recommendations: List[str],
        is_mock: bool = False,
    ):
        self.impact_score = impact_score
        self.affected_diagnoses = affected_diagnoses
        self.reasoning = reasoning
        self.recommendations = recommendations
        self.is_mock = is_mock

    def to_dict(self) -> Dict[str, Any]:
        return {
            "impact_score": self.impact_score,
            "affected_diagnoses": self.affected_diagnoses,
            "reasoning": self.reasoning,
            "recommendations": self.recommendations,
            "is_mock": self.is_mock,
        }


class LlmEvaluator:
    """LLM证据影响评估器"""

    DEFAULT_MODEL = "gpt-4o-mini"
    DEFAULT_BASE_URL = "https://api.openai.com/v1"

    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        model: Optional[str] = None,
        dry_run: bool = False,
        max_retries: int = 3,
    ):
        """
        初始化LLM评估器

        Args:
            api_key: OpenAI API密钥，若不提供则从环境变量读取
            base_url: OpenAI API基础URL
            model: 模型名称，默认 gpt-4o-mini
            dry_run: 是否为dry_run模式（不调用真实API）
            max_retries: 最大重试次数
        """
        self.dry_run = dry_run
        self.max_retries = max_retries

        if dry_run:
            self.client = None
            self.model = model or self.DEFAULT_MODEL
            return

        # 从环境变量或参数获取配置
        self.api_key = api_key or os.getenv("OPENAI_API_KEY", "")
        self.base_url = base_url or os.getenv("OPENAI_BASE_URL", self.DEFAULT_BASE_URL)
        self.model = model or os.getenv("MODEL", self.DEFAULT_MODEL)

        if not self.api_key:
            raise ValueError(
                "OPENAI_API_KEY is required. Set it in .env file or pass api_key parameter."
            )

        # 初始化OpenAI客户端
        self.client = openai.OpenAI(
            api_key=self.api_key,
            base_url=self.base_url,
        )

    def _build_prompt(self, gap: EvidenceGap, clinical_note_content: Optional[str] = None) -> str:
        """
        构建评估prompt

        Args:
            gap: 证据缺口对象
            clinical_note_content: 病历内容摘要

        Returns:
            构造的prompt字符串
        """
        # 缺口类型描述
        gap_type_desc = {
            GapType.ORDERED_NOT_PERFORMED: "开了没做 - 医嘱已开出但患者未执行",
            GapType.PERFORMED_NOT_RETURNED: "做了没回 - 检验已执行但结果未返回",
            GapType.RETURNED_NOT_RECORDED: "回了没录 - 检验结果已返回但未录入病历",
        }

        gap_type_str = gap_type_desc.get(gap.gap_type, str(gap.gap_type))

        # 严重性描述
        severity_desc = {
            "critical": "严重",
            "major": "主要",
            "minor": "轻微",
        }
        severity_str = severity_desc.get(gap.severity.value if hasattr(gap.severity, 'value') else gap.severity, "未知")

        # 诊断影响评估prompt
        prompt = f"""你是一位医疗质量控制专家，负责评估检验证据缺口对患者诊断的潜在影响。

## 证据缺口信息
- 缺口ID: {gap.gap_id}
- 患者ID: {gap.patient_id}
- 缺口类型: {gap_type_str}
- 检验项目: {gap.test_name or gap.test_code or '未知'} (代码: {gap.test_code or '未知'})
- 开单科室: {gap.dept_code or '未知'}
- 医嘱开立时间: {gap.order_time.strftime('%Y-%m-%d %H:%M:%S') if gap.order_time else '未知'}
- 严重性等级: {severity_str}

## 病历摘要
{clinical_note_content or '无病历摘要信息'}

## 你的任务
请评估该证据缺口对患者最终诊断的潜在影响，并输出JSON格式的评估结果。

## 输出要求
请严格按照以下JSON格式输出，不要包含任何其他内容：
{{
    "impact_score": 0-10的浮点数，表示该缺口对诊断的潜在影响程度（0=无影响，10=严重阻碍正确诊断）,
    "affected_diagnoses": ["可能受影响的诊断1", "可能受影响的诊断2"],
    "reasoning": "简要推理说明，不超过100字",
    "recommendations": ["整改建议1", "整改建议2"]
}}

## 评估原则
1. 急诊检验项目（如心肌标志物、凝血功能、电解质）的缺失通常是高影响的
2. 如果病历中已有相关症状描述但缺少对应检验，影响评分应更高
3. 整改建议应该具体、可操作
"""
        return prompt

    def _parse_llm_response(self, response_text: str) -> LlmEvaluationResult:
        """
        解析LLM响应

        Args:
            response_text: LLM返回的原始文本

        Returns:
            解析后的评估结果
        """
        try:
            # 尝试提取JSON
            text = response_text.strip()

            # 处理可能的markdown代码块
            if text.startswith("```"):
                lines = text.split("\n")
                # 去掉第一行的```json或```和最后一行的```
                if lines[0].strip().startswith("```"):
                    lines = lines[1:]
                if lines and lines[-1].strip() == "```":
                    lines = lines[:-1]
                text = "\n".join(lines)

            data = json.loads(text)

            return LlmEvaluationResult(
                impact_score=float(data.get("impact_score", 0)),
                affected_diagnoses=data.get("affected_diagnoses", []),
                reasoning=data.get("reasoning", ""),
                recommendations=data.get("recommendations", []),
                is_mock=False,
            )
        except (json.JSONDecodeError, KeyError, ValueError) as e:
            # 解析失败，返回默认结果
            return LlmEvaluationResult(
                impact_score=5.0,
                affected_diagnoses=["诊断评估失败"],
                reasoning=f"LLM响应解析失败: {str(e)}",
                recommendations=["请人工复核该缺口的影响"],
                is_mock=False,
            )

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        retry=retry_if_exception_type((openai.APIError, openai.RateLimitError, Exception)),
    )
    def _call_llm(self, prompt: str) -> str:
        """
        调用LLM API

        Args:
            prompt: 构造的prompt

        Returns:
            LLM返回的原始文本
        """
        if self.dry_run:
            raise Exception("Dry run mode - not calling LLM")

        response = self.client.chat.completions.create(
            model=self.model,
            messages=[
                {
                    "role": "system",
                    "content": "你是一位专业的医疗质量控制专家，擅长分析检验证据缺口对诊断的影响。",
                },
                {"role": "user", "content": prompt},
            ],
            temperature=0.3,
            max_tokens=1000,
        )

        return response.choices[0].message.content

    def evaluate_gap_impact(
        self,
        gap: EvidenceGap,
        clinical_note_content: Optional[str] = None,
    ) -> LlmEvaluationResult:
        """
        评估单个缺口的影响

        Args:
            gap: 证据缺口
            clinical_note_content: 病历内容摘要

        Returns:
            LLM评估结果
        """
        if self.dry_run:
            return self._get_mock_result(gap, clinical_note_content)

        prompt = self._build_prompt(gap, clinical_note_content)

        try:
            response_text = self._call_llm(prompt)
            return self._parse_llm_response(response_text)
        except Exception as e:
            # 调用失败时返回带有错误标记的结果
            return LlmEvaluationResult(
                impact_score=5.0,
                affected_diagnoses=["评估失败"],
                reasoning=f"LLM调用失败: {str(e)}，请人工复核",
                recommendations=["请人工复核该缺口的影响"],
                is_mock=False,
            )

    def _get_mock_result(
        self,
        gap: EvidenceGap,
        clinical_note_content: Optional[str] = None,
    ) -> LlmEvaluationResult:
        """
        获取mock评估结果（用于dry_run模式）

        Args:
            gap: 证据缺口
            clinical_note_content: 病历内容摘要

        Returns:
            Mock评估结果
        """
        severity = gap.severity.value if hasattr(gap.severity, 'value') else gap.severity

        # 根据严重性生成不同的mock评分
        if severity == "critical":
            base_score = 8.5
        elif severity == "major":
            base_score = 6.0
        else:
            base_score = 3.0

        mock_result = LlmEvaluationResult(
            impact_score=base_score,
            affected_diagnoses=["[MOCK] 可能受影响的诊断（dry_run模式）"],
            reasoning=f"[MOCK] 这是一个模拟评估结果。实际影响评分: {base_score}，严重性: {severity}",
            recommendations=[
                "[MOCK] 建议1: 请在配置真实API密钥后重新运行",
                "[MOCK] 建议2: 人工复核该缺口是否影响临床决策",
            ],
            is_mock=True,
        )

        return mock_result

    def evaluate_batch(
        self,
        gaps: List[EvidenceGap],
        clinical_notes: Optional[Dict[str, str]] = None,
        progress_callback: Optional[callable] = None,
    ) -> List[LlmEvaluationResult]:
        """
        批量评估多个缺口

        Args:
            gaps: 证据缺口列表
            clinical_notes: 患者ID到病历内容的字典
            progress_callback: 进度回调函数，接受 (current, total, message) 参数

        Returns:
            评估结果列表
        """
        clinical_notes = clinical_notes or {}
        results = []

        total = len(gaps)
        for idx, gap in enumerate(gaps):
            # 获取该患者的病历内容
            note_content = clinical_notes.get(gap.patient_id)

            # 评估
            result = self.evaluate_gap_impact(gap, note_content)
            results.append(result)

            # 进度回调
            if progress_callback:
                progress_callback(idx + 1, total, f"评估缺口 {gap.gap_id}")

        return results

    def update_reports_with_evaluations(
        self,
        reports: List[GapAnalysisReport],
        evaluations: List[LlmEvaluationResult],
    ) -> List[GapAnalysisReport]:
        """
        用评估结果更新报告

        Args:
            reports: 分析报告列表
            evaluations: 评估结果列表

        Returns:
            更新后的报告列表
        """
        # 按顺序匹配（假设reports和evaluations顺序一致）
        updated_reports = []

        for idx, report in enumerate(reports):
            if idx < len(evaluations):
                eval_result = evaluations[idx]
                # 创建新的报告对象，更新评分和建议
                updated_report = GapAnalysisReport(
                    report_id=report.report_id,
                    patient_id=report.patient_id,
                    gaps=report.gaps,
                    diagnosis_impact_score=eval_result.impact_score,
                    affected_diagnoses=eval_result.affected_diagnoses,
                    recommendations=eval_result.recommendations,
                    patient_name=report.patient_name,
                    admission_time=report.admission_time,
                    discharge_time=report.discharge_time,
                    primary_diagnosis=report.primary_diagnosis,
                )
                updated_reports.append(updated_report)
            else:
                updated_reports.append(report)

        return updated_reports
