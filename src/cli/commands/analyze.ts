/**
 * analyze 命令实现
 * 执行证据缺口分析，调用 Python 后端
 */

import { Command, Option } from 'commander';
import chalk from 'chalk';
import ora, { Ora } from 'ora';
import { existsSync } from 'fs';
import { AnalysisParams, runAnalysis } from '../spawner.js';

let verbose = false;
let quiet = false;

function logVerbose(message: string): void {
  if (verbose && !quiet) {
    console.log(chalk.gray(`[verbose] ${message}`));
  }
}

function startSpinner(text: string): Ora {
  return ora({
    text: chalk.cyan(text),
    spinner: 'dots'
  }).start();
}

/**
 * 生成默认输出目录路径
 * 格式: ./output/YYYYMMDD_HHMMSS/
 */
function generateDefaultOutputPath(): string {
  const now = new Date();
  const year = now.getFullYear();
  const month = String(now.getMonth() + 1).padStart(2, '0');
  const day = String(now.getDate()).padStart(2, '0');
  const hours = String(now.getHours()).padStart(2, '0');
  const minutes = String(now.getMinutes()).padStart(2, '0');
  const seconds = String(now.getSeconds()).padStart(2, '0');
  return `./output/${year}${month}${day}_${hours}${minutes}${seconds}/`;
}

/**
 * 验证输入文件路径
 */
function validateInputFiles(orders: string, results: string, notes: string, spinner: Ora): boolean {
  const files = [
    { path: orders, name: '医嘱' },
    { path: results, name: '检验结果' },
    { path: notes, name: '病历' }
  ];

  for (const file of files) {
    if (!existsSync(file.path)) {
      spinner.fail(chalk.red(`❌ ${file.name}文件不存在: ${file.path}`));
      return false;
    }
    logVerbose(`✓ ${file.name}文件存在: ${file.path}`);
  }

  return true;
}

/**
 * 创建 analyze 命令
 */
export function createAnalyzeCommand(): Command {
  const analyzeCmd = new Command('analyze');

  analyzeCmd
    .description('执行证据缺口分析')
    .addOption(new Option('--orders <path>', '医嘱数据文件路径 (.xlsx/.csv)').makeOptionMandatory(true))
    .addOption(new Option('--results <path>', '检验结果数据文件路径 (.xlsx/.csv)').makeOptionMandatory(true))
    .addOption(new Option('--notes <path>', '病历记录数据文件路径 (.xlsx/.csv)').makeOptionMandatory(true))
    .addOption(new Option('--output <path>', '输出目录路径').default(generateDefaultOutputPath()))
    .addOption(new Option('--[no-]llm', '启用/禁用 LLM 评估').default(true))
    .addOption(new Option('--dry-run', 'dry-run 模式（不调用 LLM API）').default(false))
    .addOption(new Option('--time-window <hours>', '默认时间窗口（小时）').default('48'));

  analyzeCmd.action(async (options) => {
    verbose = options.verbose ?? false;
    quiet = options.quiet ?? false;

    const spinner: Ora = startSpinner('初始化分析环境...');

    try {
      logVerbose('开始分析流程');

      // 验证文件路径
      spinner.text = chalk.cyan('验证输入文件...');
      if (!validateInputFiles(options.orders, options.results, options.notes, spinner)) {
        console.log(chalk.yellow('使用 --help 查看详细信息'));
        process.exit(1);
      }

      spinner.succeed(chalk.green('✓ 输入文件验证通过'));

      // 显示参数摘要
      if (!quiet) {
        console.log('');
        console.log(chalk.green('✓ 输入参数:'));
        console.log(chalk.gray(`  医嘱文件: ${options.orders}`));
        console.log(chalk.gray(`  结果文件: ${options.results}`));
        console.log(chalk.gray(`  病历文件: ${options.notes}`));
        console.log(chalk.gray(`  输出目录: ${options.output}`));
        console.log(chalk.gray(`  LLM 评估: ${options.llm ? '启用' : '禁用'}`));
        console.log(chalk.gray(`  Dry-run: ${options.dryRun ? '是' : '否'}`));
        console.log(chalk.gray(`  时间窗口: ${options.timeWindow}h`));
        console.log('');
      }

      // 构建分析参数
      const params: AnalysisParams = {
        orders: options.orders,
        results: options.results,
        notes: options.notes,
        output: options.output,
        timeWindow: options.timeWindow,
        llmEnabled: options.llm,
        dryRun: options.dryRun,
        verbose
      };

      // 启动分析
      spinner.text = chalk.cyan('启动 Python 分析引擎...');
      logVerbose('启动 Python 进程进行分析');

      // 进度更新处理
      const progressHandler = (update: { current: number; total: number; message: string; percent: number; stage?: string }) => {
        if (!quiet && update.message) {
          spinner.text = chalk.cyan(`${update.stage || '分析中'}: ${update.message} (${update.percent}%)`);
        }
      };

      // 输出处理
      const outputHandler = (line: string) => {
        logVerbose(line);
      };

      // 错误处理
      const errorHandler = (line: string) => {
        logVerbose(`[Python stderr] ${line}`);
      };

      // 执行分析
      const result = await runAnalysis(params, progressHandler, outputHandler, errorHandler);

      if (result.success) {
        spinner.succeed(chalk.green('✓ 分析完成！'));
        if (!quiet) {
          console.log(chalk.green(`\n📁 报告已输出到: ${result.outputDir}`));
          console.log(chalk.gray('  - report.md (Markdown 格式报告)'));
          console.log(chalk.gray('  - report.json (JSON 结构化结果)'));
        }
        process.exit(0);
      } else {
        spinner.fail(chalk.red(`❌ 分析失败`));
        if (result.error) {
          console.error(chalk.red(result.error));
        }
        process.exit(1);
      }

    } catch (error) {
      spinner.fail(chalk.red('❌ 分析过程出错'));
      console.error(chalk.red(`错误: ${error instanceof Error ? error.message : String(error)}`));
      process.exit(1);
    }
  });

  return analyzeCmd;
}
