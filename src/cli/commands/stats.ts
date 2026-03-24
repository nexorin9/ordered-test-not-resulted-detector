/**
 * stats 命令实现
 * 从已有 JSON 报告输出统计摘要
 */

import { Command, Option } from 'commander';
import chalk from 'chalk';
import ora, { Ora } from 'ora';
import { existsSync, readFileSync } from 'fs';
import { GapStatistics } from '../formatter.js';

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
 * 打印统计摘要
 */
function printStatistics(stats: GapStatistics): void {
  console.log('');
  console.log(chalk.bold(chalk.blue('📊 统计摘要')));
  console.log(chalk.gray('─'.repeat(50)));

  console.log(chalk.green(`\n总缺口数: ${stats.total_gaps ?? 0}`));
  console.log(chalk.gray(`  开了没做 (ordered_not_performed): ${stats.by_type?.ordered_not_performed ?? 0}`));
  console.log(chalk.gray(`  做了没回 (performed_not_returned): ${stats.by_type?.performed_not_returned ?? 0}`));
  console.log(chalk.gray(`  回了没录 (returned_not_recorded): ${stats.by_type?.returned_not_recorded ?? 0}`));

  console.log(chalk.green(`\n严重性分布:`));
  console.log(chalk.red(`  Critical: ${stats.by_severity?.critical ?? 0}`));
  console.log(chalk.yellow(`  Major: ${stats.by_severity?.major ?? 0}`));
  console.log(chalk.gray(`  Minor: ${stats.by_severity?.minor ?? 0}`));

  console.log(chalk.green(`\n受影响患者数: ${stats.affected_patients_count ?? 0}`));
  console.log(chalk.green(`平均影响评分: ${(stats.avg_impact_score ?? 0).toFixed(2)}`));
}

/**
 * 创建 stats 命令
 */
export function createStatsCommand(): Command {
  const statsCmd = new Command('stats');

  statsCmd
    .description('从已有 JSON 报告输出统计摘要')
    .addOption(new Option('--report <path>', 'JSON 报告文件路径').makeOptionMandatory(true));

  statsCmd.action(async (options) => {
    verbose = options.verbose ?? false;
    quiet = options.quiet ?? false;

    if (!options.report) {
      console.error(chalk.red('❌ 错误: 必须提供 --report 参数'));
      console.log(chalk.yellow('使用 --help 查看详细信息'));
      process.exit(1);
    }

    const spinner: Ora = startSpinner('加载报告文件...');

    try {
      // 验证文件存在
      if (!existsSync(options.report)) {
        spinner.fail(chalk.red(`❌ 报告文件不存在: ${options.report}`));
        process.exit(1);
      }

      logVerbose(`读取报告文件: ${options.report}`);

      // 读取并解析 JSON
      spinner.text = chalk.cyan('解析 JSON 报告...');
      const reportContent = readFileSync(options.report, 'utf-8');
      const report = JSON.parse(reportContent);

      spinner.succeed(chalk.green('✓ 报告加载成功'));

      // 输出统计摘要
      if (!quiet) {
        if (report.statistics) {
          printStatistics(report.statistics);
        } else {
          console.log(chalk.yellow('⚠ 报告文件中没有 statistics 字段'));
        }
      }

      process.exit(0);

    } catch (error) {
      spinner.fail(chalk.red('❌ 无法解析报告文件'));
      console.error(chalk.red(`错误: ${error instanceof Error ? error.message : String(error)}`));
      process.exit(1);
    }
  });

  return statsCmd;
}
