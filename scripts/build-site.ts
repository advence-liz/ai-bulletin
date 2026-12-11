import fs from 'node:fs';
import path from 'node:path';
import { spawnSync } from 'node:child_process';

const root = process.cwd();
const output = path.join(root, 'dist');
fs.mkdirSync(path.join(output,'digests'), {recursive:true});
for (const name of fs.readdirSync('issues')) {
  if (!/^\d{4}-\d{2}-\d{2}\.md$/.test(name)) continue;
  const date = name.slice(0,-3);
  const directory = path.join(output,'digests',date);
  fs.mkdirSync(directory,{recursive:true});
  fs.copyFileSync(path.join('issues',name),path.join(directory,'ai-daily.md'));
}
fs.copyFileSync('vendor/agents-radar/index.html',path.join(output,'index.html'));
fs.copyFileSync('vendor/agents-radar/LICENSE',path.join(output,'LICENSE-agents-radar.txt'));
fs.writeFileSync(path.join(output,'.nojekyll'),'');
const result = spawnSync(process.execPath, ['--import','tsx',path.join(root,'vendor/agents-radar/src/generate-manifest.ts')], {
  cwd:output, env:process.env, stdio:'inherit', timeout:30_000,
});
if (result.status !== 0) throw result.error ?? new Error('Upstream manifest generation failed');
console.log('Static reader built in dist; no remote publication performed.');
