import fs from 'node:fs';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { checkIssues, checkReports, PRODUCTS_MODELS_REPORT } from './publication-gate.ts';
import { auditDirectory } from './draft-editorial.ts';

const root = process.cwd();
// Validate and freeze all bytes before touching deployable output (including legacy edits).
const issues = checkIssues(root);
const reports = checkReports(root);
const lock = path.join(await auditDirectory('.audit-data',root),'.site-build.lock');
try {fs.mkdirSync(lock);} catch {throw new Error('Build output lock held; operator inspection required');}
try {
  const output = path.join(root, 'dist');
  if (fs.existsSync(output)) {
    const stat=fs.lstatSync(output);
    if (!stat.isDirectory() || stat.isSymbolicLink()) throw new Error('Build output must be a real generated directory');
    fs.readdirSync(output); // Inspect the generated target before clearing stale digests/assets.
    fs.rmSync(output,{recursive:true});
  }
  fs.mkdirSync(path.join(output,'digests'), {recursive:true});
  for (const {date,markdown} of issues) {
    const directory = path.join(output,'digests',date);
    fs.mkdirSync(directory,{recursive:true});
    fs.writeFileSync(path.join(directory,'ai-daily.md'),markdown);
  }
  for (const {date,markdown} of reports) {
    const directory = path.join(output,'digests',date);
    fs.mkdirSync(directory,{recursive:true});
    fs.writeFileSync(path.join(directory,`${PRODUCTS_MODELS_REPORT}.md`),markdown);
  }
  fs.copyFileSync('vendor/agents-radar/index.html',path.join(output,'index.html'));
  fs.copyFileSync('vendor/agents-radar/LICENSE',path.join(output,'LICENSE-agents-radar.txt'));
  fs.writeFileSync(path.join(output,'.nojekyll'),'');
  const result = spawnSync(process.execPath, ['--import','tsx',path.join(root,'vendor/agents-radar/src/generate-manifest.ts')], {
    cwd:output, env:process.env, stdio:'inherit', timeout:30_000,
  });
  if (result.status !== 0) throw result.error ?? new Error('Upstream manifest generation failed');
  console.log('Static reader built in dist; no remote publication performed.');
} finally {fs.rmSync(lock,{recursive:true});}
