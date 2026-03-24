/**
 * CLI 结果展示模块
 * 使用 cli-table3 展示缺口汇总表格，用 chalk 高亮关键指标，
 * 实现统计摘要的 ASCII 可视化（柱状图、进度条）
 */

import chalk from 'chalk';
import Table from 'cli-table3';

// ============= Type Definitions =============

/**
 * GapStatistics 接口 - 对应 Python GapStatistics
 */
export interface GapStatistics {
  total_gaps: number;
  by_type: {
    ordered_not_performed?: number;
    performed_not_returned?: number;
    returned_not_recorded?: number;
  };
  by_severity: {
    critical?: number;
    major?: number;
    minor?: number;
  };
  avg_impact_score: number;
  affected_patients_count: number;
  critical_gaps_count?: number;
  major_gaps_count?: number;
  minor_gaps_count?: number;
}

/**
 * EvidenceGap 接口 - 对应 Python EvidenceGap
 */
export interface EvidenceGap {
  gap_id: string;
  patient_id: string;
  order_id: string;
  gap_type: 'ordered_not_performed' | 'performed_not_returned' | 'returned_not_recorded';
  order_time: string;
  expected_result_time?: string;
  clinical_note_id?: string;
  severity: 'critical' | 'major' | 'minor';
  test_code?: string;
  test_name?: string;
  dept_code?: string;
}

/**
 * GapAnalysisReport 接口 - 对应 Python GapAnalysisReport
 */
export interface GapAnalysisReport {
  report_id: string;
  patient_id: string;
  gaps: EvidenceGap[];
  diagnosis_impact_score: number;
  affected_diagnoses: string[];
  recommendations: string[];
  patient_name?: string;
  admission_time?: string;
  discharge_time?: string;
  primary_diagnosis?: string;
}

/**
 * ProgressUpdate 接口 - 进度更新
 */
export interface ProgressUpdate {
  current: number;
  total: number;
  message: string;
  percent: number;
}

// ============= Helper Functions =============

/**
 * 获取缺口类型的中文描述
 */
function getGapTypeLabel(type: string): string {
  switch (type) {
    case 'ordered_not_performed':
      return '开了没做';
    case 'performed_not_returned':
      return '做了没回';
    case 'returned_not_recorded':
      return '回了没录';
    default:
      return type;
  }
}

/**
 * 获取缺口类型的颜色
 */
function getGapTypeColor(type: string): (_str: string) => string {
  switch (type) {
    case 'ordered_not_performed':
      return chalk.red;
    case 'performed_not_returned':
      return chalk.yellow;
    case 'returned_not_recorded':
      return chalk.blue;
    default:
      return chalk.gray;
  }
}

/**
 * 获取严重性的颜色
 */
function getSeverityColor(severity: string): (_str: string) => string {
  switch (severity) {
    case 'critical':
      return chalk.bgRed.white.bold;
    case 'major':
      return chalk.yellow.bold;
    case 'minor':
      return chalk.gray;
    default:
      return chalk.gray;
  }
}

/**
 * 绘制 ASCII 柱状图
 */
function drawBarChart(value: number, max: number, width: number = 30, fillChar: string = '█', emptyChar: string = '░'): string {
  const filled = Math.round((value / max) * width);
  const empty = width - filled;
  return fillChar.repeat(filled) + emptyChar.repeat(empty);
}

// ============= Format Functions =============

/**
 * 格式化统计摘要表格
 */
export function formatSummaryTable(stats: GapStatistics): string {
  const lines: string[] = [];

  // 标题
  lines.push(chalk.bold.blue('📊 证据缺口统计摘要'));
  lines.push(chalk.gray('─'.repeat(50)));
  lines.push('');

  // 总体统计
  lines.push(chalk.bold('总体情况'));
  lines.push(`  总缺口数: ${chalk.green(stats.total_gaps.toString())}`);
  lines.push(`  受影响患者数: ${chalk.cyan(stats.affected_patients_count.toString())}`);
  lines.push(`  平均影响评分: ${chalk.yellow(stats.avg_impact_score.toFixed(2))}`);
  lines.push('');

  // 缺口类型分布
  lines.push(chalk.bold('缺口类型分布'));
  const typeData = [
    ['类型', '数量', '占比', '分布'],
  ];

  const total = stats.total_gaps || 1;
  const typeStats = [
    {
      type: 'ordered_not_performed',
      label: '开了没做',
      count: stats.by_type?.ordered_not_performed || 0,
      color: chalk.red
    },
    {
      type: 'performed_not_returned',
      label: '做了没回',
      count: stats.by_type?.performed_not_returned || 0,
      color: chalk.yellow
    },
    {
      type: 'returned_not_recorded',
      label: '回了没录',
      count: stats.by_type?.returned_not_recorded || 0,
      color: chalk.blue
    }
  ];

  for (const item of typeStats) {
    const percent = ((item.count / total) * 100).toFixed(1);
    const bar = drawBarChart(item.count, stats.total_gaps, 20);
    typeData.push([
      item.color(item.label),
      item.count.toString(),
      `${percent}%`,
      item.color(bar)
    ]);
  }

  const typeTable = new Table({
    chars: { top: '', 'top-mid': '', 'top-left': '', 'top-right': '', bottom: '', 'bottom-mid': '', 'bottom-left': '', 'bottom-right': '', left: '', 'left-mid': '', mid: '', 'mid-mid': '', right: '', 'right-mid': '', 'mid-bottom': '', 'mid-top': '', middle: ' ' },
    style: { 'padding-left': 0, 'padding-right': 2 },
    colAligns: ['left', 'right', 'right', 'left']
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
  } as any);
  typeTable.push(...typeData);
  lines.push(typeTable.toString());
  lines.push('');

  // 严重性分布
  lines.push(chalk.bold('严重性分布'));
  const severityStats = [
    {
      label: 'Critical',
      count: stats.by_severity?.critical || 0,
      color: chalk.bgRed.white.bold
    },
    {
      label: 'Major',
      count: stats.by_severity?.major || 0,
      color: chalk.yellow.bold
    },
    {
      label: 'Minor',
      count: stats.by_severity?.minor || 0,
      color: chalk.gray
    }
  ];

  const maxSeverity = Math.max(...severityStats.map(s => s.count), 1);
  for (const item of severityStats) {
    const bar = drawBarChart(item.count, maxSeverity, 25);
    lines.push(`  ${item.color(item.label.padEnd(8))} ${item.count.toString().padStart(4)} ${item.color(bar)}`);
  }
  lines.push('');

  return lines.join('\n');
}

/**
 * 格式化缺口详情表格
 */
export function formatGapsTable(gaps: EvidenceGap[]): string {
  if (!gaps || gaps.length === 0) {
    return chalk.yellow('  暂无缺口记录');
  }

  const lines: string[] = [];

  // 标题
  lines.push(chalk.bold.blue('🔍 缺口详情列表'));
  lines.push(chalk.gray('─'.repeat(60)));
  lines.push('');

  // 创建表格
  const table = new Table({
    head: [
      chalk.white('严重性'),
      chalk.white('类型'),
      chalk.white('检验项目'),
      chalk.white('科室'),
      chalk.white('时间')
    ],
    colWidths: [10, 12, 18, 8, 14],
    colAligns: ['center', 'left', 'left', 'center', 'left'],
    style: {
      head: ['bold'],
      border: ['gray'],
      'padding-left': 1,
      'padding-right': 1
    }
  });

  for (const gap of gaps) {
    const severityLabel = {
      critical: '🔴 CRITICAL',
      major: '🟡 MAJOR',
      minor: '⚪ MINOR'
    }[gap.severity] || gap.severity;

    const severityColor = getSeverityColor(gap.severity);
    const typeColor = getGapTypeColor(gap.gap_type);

    table.push([
      severityColor(severityLabel),
      typeColor(getGapTypeLabel(gap.gap_type)),
      gap.test_name || gap.test_code || '-',
      gap.dept_code || '-',
      gap.order_time ? gap.order_time.substring(0, 10) : '-'
    ]);
  }

  lines.push(table.toString());
  lines.push('');
  lines.push(chalk.gray(`共 ${gaps.length} 条缺口记录`));

  return lines.join('\n');
}

/**
 * 格式化单个患者分析报告
 */
export function formatPatientAnalysis(analysis: GapAnalysisReport): string {
  const lines: string[] = [];

  // 患者信息头部
  lines.push(chalk.bold.cyan('━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━'));
  lines.push(chalk.bold(`患者 ID: ${analysis.patient_id}`));
  if (analysis.patient_name) {
    lines.push(`  患者姓名: ${analysis.patient_name}`);
  }
  if (analysis.primary_diagnosis) {
    lines.push(`  主要诊断: ${analysis.primary_diagnosis}`);
  }
  if (analysis.admission_time) {
    lines.push(`  入院时间: ${analysis.admission_time}`);
  }
  if (analysis.discharge_time) {
    lines.push(`  出院时间: ${analysis.discharge_time}`);
  }
  lines.push(chalk.gray('─'.repeat(50)));

  // 诊断影响评分
  const impactScore = analysis.diagnosis_impact_score;
  let impactLabel: string;
  let impactColor: (_str: string) => string;

  if (impactScore >= 7) {
    impactLabel = '极高风险';
    impactColor = chalk.bgRed.white.bold;
  } else if (impactScore >= 4) {
    impactLabel = '中等风险';
    impactColor = chalk.yellow.bold;
  } else {
    impactLabel = '低风险';
    impactColor = chalk.green;
  }

  lines.push(`诊断影响评分: ${impactColor(impactScore.toFixed(2))} (${impactLabel})`);

  // 受影响诊断
  if (analysis.affected_diagnoses && analysis.affected_diagnoses.length > 0) {
    lines.push(`受影响诊断: ${analysis.affected_diagnoses.join(', ')}`);
  }

  lines.push('');

  // 缺口列表
  if (analysis.gaps && analysis.gaps.length > 0) {
    lines.push(chalk.bold('缺口列表:'));
    for (const gap of analysis.gaps) {
      const severityColor = getSeverityColor(gap.severity);
      const typeColor = getGapTypeColor(gap.gap_type);

      lines.push(`  ${severityColor('【' + gap.severity.toUpperCase() + '】')} ${typeColor(getGapTypeLabel(gap.gap_type))}`);
      lines.push(`    检验项目: ${gap.test_name || gap.test_code || '-'} (${gap.test_code || '-'})`);
      lines.push(`    开单时间: ${gap.order_time}`);
      if (gap.expected_result_time) {
        lines.push(`    预期结果: ${gap.expected_result_time}`);
      }
      lines.push('');
    }
  } else {
    lines.push(chalk.green('  ✓ 暂无缺口'));
  }

  // 整改建议
  if (analysis.recommendations && analysis.recommendations.length > 0) {
    lines.push(chalk.bold('整改建议:'));
    for (const rec of analysis.recommendations) {
      lines.push(chalk.yellow(`  • ${rec}`));
    }
  }

  lines.push(chalk.gray('─'.repeat(50)));

  return lines.join('\n');
}

/**
 * 格式化进度条
 */
export function formatProgress(current: number, total: number, message: string): string {
  if (total <= 0) {
    return chalk.gray(`${message} ...`);
  }

  const percent = Math.min(100, Math.round((current / total) * 100));
  const filled = Math.round(percent / 2);
  const empty = 50 - filled;

  const progressBar = chalk.green('█'.repeat(filled)) + chalk.gray('░'.repeat(empty));
  const percentStr = percent.toString().padStart(3) + '%';

  return `${chalk.cyan('[进度]')} ${progressBar} ${chalk.bold(percentStr)} ${message}`;
}

/**
 * 格式化警报/提示信息（严重性颜色区分）
 */
export function formatAlert(severity: string, message: string): string {
  const lines: string[] = [];

  switch (severity.toLowerCase()) {
    case 'critical':
    case 'error':
      lines.push(chalk.bgRed.white.bold(' 🔴 CRITICAL '));
      lines.push(chalk.red(message));
      break;
    case 'major':
    case 'warning':
      lines.push(chalk.yellow.bold(' 🟡 WARNING '));
      lines.push(chalk.yellow(message));
      break;
    case 'minor':
    case 'info':
      lines.push(chalk.blue.bold(' 🔵 INFO '));
      lines.push(chalk.blue(message));
      break;
    case 'success':
      lines.push(chalk.green.bold(' ✅ SUCCESS '));
      lines.push(chalk.green(message));
      break;
    default:
      lines.push(chalk.gray(`  ${message}`));
  }

  return lines.join('\n');
}

/**
 * 格式化 ASCII 报表头部
 */
export function formatReportHeader(title: string): string {
  const lines: string[] = [];
  const border = '═'.repeat(60);

  lines.push(chalk.bold.cyan(border));
  lines.push(chalk.bold.cyan(`  ${title}`));
  lines.push(chalk.bold.cyan(border));

  return lines.join('\n');
}

/**
 * 格式化风险分布表
 */
export function formatRiskDistribution(stats: GapStatistics): string {
  const lines: string[] = [];

  lines.push(chalk.bold('📈 风险分布分析'));
  lines.push(chalk.gray('─'.repeat(50)));

  const criticalCount = stats.by_severity?.critical || 0;
  const majorCount = stats.by_severity?.major || 0;
  const minorCount = stats.by_severity?.minor || 0;
  const total = stats.total_gaps || 1;

  const riskData = [
    [chalk.red.bold('🔴 严重风险'), criticalCount.toString(), `${((criticalCount / total) * 100).toFixed(1)}%`],
    [chalk.yellow.bold('🟡 中等风险'), majorCount.toString(), `${((majorCount / total) * 100).toFixed(1)}%`],
    [chalk.gray('⚪ 轻微风险'), minorCount.toString(), `${((minorCount / total) * 100).toFixed(1)}%`]
  ];

  const riskTable = new Table({
    chars: { top: '', 'top-mid': '', 'top-left': '', 'top-right': '', bottom: '', 'bottom-mid': '', 'bottom-left': '', 'bottom-right': '', left: '│', 'left-mid': '', mid: '', 'mid-mid': '', right: '│', 'right-mid': '', 'mid-bottom': '', 'mid-top': '', middle: '│' },
    style: { 'padding-left': 1, 'padding-right': 1 },
    colAligns: ['left', 'right', 'right']
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
  } as any);
  riskTable.push(...riskData);
  lines.push(riskTable.toString());

  return lines.join('\n');
}

/**
 * 格式化顶部摘要横幅（用于CLI输出顶部）
 */
export function formatSummaryBanner(stats: GapStatistics): string {
  const lines: string[] = [];

  lines.push('');
  lines.push(chalk.bold.cyan('┌' + '─'.repeat(58) + '┐'));
  lines.push(chalk.bold.cyan('│') + chalk.bold.white(' 检验召回遗漏证据缺口检测报告 '.padEnd(58)) + chalk.bold.cyan('│'));
  lines.push(chalk.bold.cyan('├' + '─'.repeat(58) + '┤'));

  const summaryLine = ` 总缺口: ${stats.total_gaps} | 受影响患者: ${stats.affected_patients_count} | 平均评分: ${stats.avg_impact_score.toFixed(2)} `.padEnd(58);
  lines.push(chalk.bold.cyan('│') + chalk.white(summaryLine) + chalk.bold.cyan('│'));
  lines.push(chalk.bold.cyan('└' + '─'.repeat(58) + '┘'));
  lines.push('');

  return lines.join('\n');
}
