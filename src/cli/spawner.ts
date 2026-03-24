/**
 * CLI 与 Python 后端的桥接模块
 * 使用 child_process.spawn 调用 Python 分析引擎，实时显示进度，处理 stdout/stderr 输出流
 */

import { spawn, ChildProcess } from 'child_process';
import { EventEmitter } from 'events';
import { fileURLToPath } from 'url';
import { dirname, join } from 'path';

// ============= Type Definitions =============

/**
 * 分析参数接口
 */
export interface AnalysisParams {
  orders: string;
  results: string;
  notes: string;
  output: string;
  timeWindow?: string;
  llmEnabled?: boolean;
  dryRun?: boolean;
  verbose?: boolean;
}

/**
 * 进度更新接口
 */
export interface ProgressUpdate {
  current: number;
  total: number;
  message: string;
  percent: number;
  stage?: string;
}

/**
 * 分析结果接口
 */
export interface AnalysisResult {
  success: boolean;
  outputDir: string;
  reportMdPath?: string;
  reportJsonPath?: string;
  statistics?: GapStatistics;
  error?: string;
  exitCode?: number;
}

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
 * Python 进程状态
 */
type ProcessState = 'idle' | 'running' | 'completed' | 'killed' | 'error';

// ============= Constants =============

/**
 * 阶段进度映射
 */
const STAGE_PATTERNS: { pattern: RegExp; stage: string; total: number }[] = [
  { pattern: /【阶段1\/6】/, stage: '加载数据', total: 6 },
  { pattern: /【阶段2\/6】/, stage: '构建时间轴', total: 6 },
  { pattern: /【阶段3\/6】/, stage: '检测缺口', total: 6 },
  { pattern: /【阶段4\/6】/, stage: '评估严重性', total: 6 },
  { pattern: /【阶段5\/6】/, stage: 'LLM评估', total: 6 },
  { pattern: /【阶段6\/6】/, stage: '生成报告', total: 6 },
];

/**
 * 进度提取正则表达式
 */
const PROGRESS_PATTERN = /评估进度: (\d+)\/(\d+)/;

/**
 * 缺口统计提取正则表达式
 */
const GAP_COUNT_PATTERN = /检测到缺口总数: (\d+)/;

// ============= PythonProcess Class =============

/**
 * Python 进程管理类
 * 提供 spawn、run、kill 方法来管理 Python 分析引擎进程
 */
export class PythonProcess extends EventEmitter {
  private process: ChildProcess | null = null;
  private state: ProcessState = 'idle';
  private outputBuffer: string = '';
  private errorBuffer: string = '';
  private currentStage: number = 0;
  private currentMessage: string = '';

  constructor() {
    super();
  }

  /**
   * 获取进程状态
   */
  public getState(): ProcessState {
    return this.state;
  }

  /**
   * 杀掉进程
   */
  public kill(): void {
    if (this.process && this.state === 'running') {
      this.state = 'killed';
      this.process.kill('SIGTERM');
      this.emit('killed');
    }
  }

  /**
   * Spawn Python 进程
   */
  public spawn(params: AnalysisParams): ChildProcess {
    if (this.state === 'running') {
      throw new Error('Python 进程已在运行中');
    }

    this.state = 'running';
    this.outputBuffer = '';
    this.errorBuffer = '';
    this.currentStage = 0;
    this.currentMessage = '';

    // 构建 Python 命令参数
    const pythonArgs: string[] = [
      '-m', 'src',
      '--orders', params.orders,
      '--results', params.results,
      '--notes', params.notes,
      '--output', params.output,
    ];

    if (params.timeWindow) {
      pythonArgs.push('--time-window', params.timeWindow);
    }

    if (params.dryRun) {
      pythonArgs.push('--dry-run');
    }

    if (params.llmEnabled === false) {
      pythonArgs.push('--no-llm');
    }

    if (params.verbose) {
      pythonArgs.push('--verbose');
    }

    // 获取项目根目录
    const __filename = fileURLToPath(import.meta.url);
    const __dirname = dirname(__filename);
    const projectRoot = join(__dirname, '..', '..');

    // Spawn 进程
    this.process = spawn('python', pythonArgs, {
      cwd: projectRoot,
      stdio: ['pipe', 'pipe', 'pipe'],
      shell: false,
    });

    // 设置 stdout 处理
    this.process.stdout?.on('data', (data: Buffer) => {
      const lines = data.toString().split('\n');
      for (const line of lines) {
        if (line.trim()) {
          this.outputBuffer += line + '\n';
          this._handleOutputLine(line);
        }
      }
    });

    // 设置 stderr 处理
    this.process.stderr?.on('data', (data: Buffer) => {
      const lines = data.toString().split('\n');
      for (const line of lines) {
        if (line.trim()) {
          this.errorBuffer += line + '\n';
          this.emit('stderr', line);
        }
      }
    });

    // 设置进程关闭处理
    this.process.on('close', (code: number | null) => {
      this.state = code === 0 ? 'completed' : 'error';
      this.emit('close', code, this.outputBuffer, this.errorBuffer);
    });

    // 设置进程错误处理
    this.process.on('error', (err: Error) => {
      this.state = 'error';
      this.errorBuffer += err.message;
      this.emit('error', err);
    });

    return this.process;
  }

  /**
   * 运行分析并返回 Promise
   */
  public run(params: AnalysisParams): Promise<AnalysisResult> {
    return new Promise((resolve, reject) => {
      const outputDir = params.output || './output';

      // 监听进程关闭
      this.once('close', (code: number | null) => {
        if (code === 0) {
          resolve({
            success: true,
            outputDir,
            reportMdPath: join(outputDir, 'report.md'),
            reportJsonPath: join(outputDir, 'report.json'),
          });
        } else {
          resolve({
            success: false,
            outputDir,
            error: this.errorBuffer || `进程异常退出 (code: ${code})`,
            exitCode: code ?? undefined,
          });
        }
      });

      // 监听进程错误
      this.once('error', (err: Error) => {
        reject(err);
      });

      // 启动进程
      this.spawn(params);
    });
  }

  /**
   * 处理输出行
   */
  private _handleOutputLine(line: string): void {
    // 解析阶段进度
    for (const stageInfo of STAGE_PATTERNS) {
      if (stageInfo.pattern.test(line)) {
        this.currentStage = stageInfo.total;
        this.currentMessage = stageInfo.stage;
        this.emit('stage', {
          current: stageInfo.total,
          total: 6,
          message: stageInfo.stage,
          percent: Math.round((stageInfo.total / 6) * 100),
          stage: stageInfo.stage,
        });
        break;
      }
    }

    // 解析评估进度
    const progressMatch = line.match(PROGRESS_PATTERN);
    if (progressMatch) {
      const current = parseInt(progressMatch[1], 10);
      const total = parseInt(progressMatch[2], 10);
      this.emit('progress', {
        current,
        total,
        message: `评估进度: ${current}/${total}`,
        percent: Math.round((current / total) * 100),
        stage: this.currentMessage || 'LLM评估',
      });
    }

    // 解析缺口统计
    const gapCountMatch = line.match(GAP_COUNT_PATTERN);
    if (gapCountMatch) {
      const totalGaps = parseInt(gapCountMatch[1], 10);
      this.emit('gapCount', totalGaps);
    }

    // 发送原始输出
    this.emit('stdout', line);
  }
}

// ============= Helper Functions =============

/**
 * 解析进度输出行
 */
export function parseProgressOutput(line: string): ProgressUpdate | null {
  // 解析阶段进度
  for (const stageInfo of STAGE_PATTERNS) {
    if (stageInfo.pattern.test(line)) {
      return {
        current: stageInfo.total,
        total: 6,
        message: stageInfo.stage,
        percent: Math.round((stageInfo.total / 6) * 100),
        stage: stageInfo.stage,
      };
    }
  }

  // 解析评估进度
  const progressMatch = line.match(PROGRESS_PATTERN);
  if (progressMatch) {
    const current = parseInt(progressMatch[1], 10);
    const total = parseInt(progressMatch[2], 10);
    return {
      current,
      total,
      message: `评估进度: ${current}/${total}`,
      percent: Math.round((current / total) * 100),
    };
  }

  return null;
}

/**
 * 解析分析结果输出
 */
export function parseResultOutput(line: string): { type: string; data: Record<string, unknown> } | null {
  // 检测完成消息
  if (line.includes('分析完成!')) {
    return { type: 'complete', data: {} };
  }

  // 检测错误消息
  if (line.includes('分析出错') || line.includes('分析被用户中断')) {
    return { type: 'error', data: { message: line } };
  }

  // 检测阶段消息
  for (const stageInfo of STAGE_PATTERNS) {
    if (stageInfo.pattern.test(line)) {
      return {
        type: 'stage',
        data: {
          stage: stageInfo.stage,
          current: stageInfo.total,
          total: stageInfo.total,
        },
      };
    }
  }

  return null;
}

/**
 * 运行分析的便捷函数
 */
export async function runAnalysis(
  params: AnalysisParams,
  onProgress?: (update: ProgressUpdate) => void,
  onOutput?: (line: string) => void,
  onError?: (line: string) => void
): Promise<AnalysisResult> {
  const pythonProcess = new PythonProcess();

  // 注册进度回调
  if (onProgress) {
    pythonProcess.on('progress', onProgress);
    pythonProcess.on('stage', onProgress);
  }

  // 注册输出回调
  if (onOutput) {
    pythonProcess.on('stdout', onOutput);
  }

  // 注册错误回调
  if (onError) {
    pythonProcess.on('stderr', onError);
  }

  // 注册完成回调
  return new Promise((resolve, reject) => {
    pythonProcess.on('close', (code: number | null) => {
      const outputDir = params.output || './output';

      if (code === 0) {
        resolve({
          success: true,
          outputDir,
          reportMdPath: join(outputDir, 'report.md'),
          reportJsonPath: join(outputDir, 'report.json'),
        });
      } else {
        resolve({
          success: false,
          outputDir,
          error: `Python 进程异常退出 (code: ${code})`,
          exitCode: code ?? undefined,
        });
      }
    });

    pythonProcess.on('error', (err: Error) => {
      reject(err);
    });

    // 启动进程
    pythonProcess.spawn(params);
  });
}

/**
 * 创建默认的分析参数
 */
export function createDefaultAnalysisParams(): AnalysisParams {
  return {
    orders: '',
    results: '',
    notes: '',
    output: './output',
    llmEnabled: true,
    dryRun: false,
    verbose: false,
  };
}
