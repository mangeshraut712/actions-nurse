#!/usr/bin/env node
import { spawnSync } from 'node:child_process';
import { homedir } from 'node:os';
import { resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { parseArgs } from 'node:util';

const usage = `actions-nurse demo
actions-nurse triage < sanitized.log
actions-nurse install --target codex|claude|cursor [--scope user|project] [--dry-run]
actions-nurse install --dest PATH [--dry-run]`;

function python(script, ...args) {
  const path = fileURLToPath(new URL('../' + script, import.meta.url));
  const result = spawnSync('python3', ['-I', path, ...args], { stdio: 'inherit' });
  if (result.error) throw new Error('Cannot start python3. Check your Python 3.12 installation.');
  process.exitCode = result.status ?? 1;
}

function main([command, ...args]) {
  if (!command || command === '--help') return console.log(usage);
  if (command === 'demo' && !args.length) return python('scripts/replay_ci_case.py');
  if (command === 'triage' && !args.length) {
    if (process.stdin.isTTY) throw new Error('Pipe a sanitized excerpt with actions-nurse triage < sanitized.log');
    return python('action/nurse_cli.py', '--stdin');
  }
  if (command !== 'install') throw new Error(usage);
  const { values } = parseArgs({ args, options: {
    target: { type: 'string' }, scope: { type: 'string' },
    dest: { type: 'string' }, 'dry-run': { type: 'boolean' }
  } });
  const { target, scope = 'user', dest } = values;
  const folders = { codex: '.agents', claude: '.claude', cursor: '.cursor' };
  let directory;
  if (dest !== undefined) {
    if (!dest.trim() || target !== undefined || values.scope !== undefined) throw new Error(usage);
    directory = resolve(dest);
  } else {
    if (!Object.hasOwn(folders, target) || !['user', 'project'].includes(scope)) throw new Error(usage);
    const base = target === 'claude' && scope === 'user' && process.env.CLAUDE_CONFIG_DIR
      ? process.env.CLAUDE_CONFIG_DIR
      : resolve(scope === 'user' ? homedir() : process.cwd(), folders[target]);
    directory = resolve(base, 'skills', 'actions-nurse');
  }
  if (values['dry-run']) return console.log('Preview only. Destination:', directory);
  python('scripts/package_skill.py', directory);
  if (!process.exitCode) console.log('Installed Actions Nurse at', directory);
}

try { main(process.argv.slice(2)); }
catch (error) { console.error(error.message); process.exitCode = 1; }
