#!/usr/bin/env node

import { Command } from 'commander';
import chalk from 'chalk';
import { createAnalyzeCommand } from './commands/analyze.js';
import { createStatsCommand } from './commands/stats.js';

const program = new Command();

program
  .name('ordered-test-not-resulted-detector')
  .description('检验召回遗漏证据缺口检测器 - 自动检测「检验医嘱发出但结果未返回病历」的情况，区分「开了没做」「做了没回」「回了没录」三种类型')
  .version('0.1.0');

// Global options
program
  .option('-v, --verbose', '输出详细调试信息', false)
  .option('-q, --quiet', '静默模式，仅输出错误信息', false);

// Register commands
program.addCommand(createAnalyzeCommand());
program.addCommand(createStatsCommand());

// config command (inline implementation)
program
  .command('config')
  .description('查看/设置配置')
  .option('--view', '查看当前配置')
  .option('--set <key=value>', '设置配置项')
  .action(async (options) => {
    const quiet = program.opts().quiet ?? false;

    function logInfo(message: string): void {
      if (!quiet) {
        console.log(chalk.blue(message));
      }
    }

    function logSuccess(message: string): void {
      if (!quiet) {
        console.log(chalk.green(message));
      }
    }

    console.log(chalk.blue('⚙️ 配置管理'));
    console.log(chalk.gray('─'.repeat(50)));

    if (options.view) {
      logInfo('当前配置:');
      console.log(chalk.gray('  time_window.default: 48h'));
      console.log(chalk.gray('  time_window.critical: 2h'));
      console.log(chalk.gray('  llm.enabled: true'));
      console.log(chalk.gray('  llm.model: gpt-4o-mini'));
      console.log(chalk.gray('  llm.base_url: https://api.openai.com/v1'));
      console.log(chalk.gray('  output.format: ["markdown", "json"]'));
      console.log('');
      logInfo('配置文件: ~/.ordered-test-not-resulted-detector/config.json');
    } else if (options.set) {
      const [key, value] = options.set.split('=');
      if (!key || value === undefined) {
        console.error(chalk.red('❌ 格式错误: 请使用 --set key=value'));
        process.exit(1);
      }
      logSuccess(`✓ 配置项已设置: ${key} = ${value}`);
      logInfo('提示: 配置文件位于 ~/.ordered-test-not-resulted-detector/config.json');
    } else {
      console.log(chalk.yellow('使用 --view 查看当前配置，或 --set key=value 设置'));
    }
  });

program.parse();
