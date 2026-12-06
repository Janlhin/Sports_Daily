// 构建：SCSS -> CSS，TS -> JS，产物写入 build/
import { execFileSync } from 'node:child_process';
import { mkdirSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const bin = (name) => path.join(root, 'node_modules', '.bin', name);
const run = (name, args) => {
  execFileSync(bin(name), args, { cwd: root, stdio: 'inherit', shell: process.platform === 'win32' });
};

mkdirSync(path.join(root, 'build'), { recursive: true });

run('sass', [
  path.join(root, 'src', 'style.scss'),
  path.join(root, 'build', 'style.css'),
  '--style=compressed',
  '--no-source-map',
]);

run('esbuild', [
  path.join(root, 'src', 'app.ts'),
  '--bundle',
  '--format=iife',
  '--target=es2017',
  '--outfile=' + path.join(root, 'build', 'app.js'),
]);

console.log('build ok -> build/style.css, build/app.js');
