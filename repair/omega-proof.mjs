// Run the investigator or proof agent using the installed Omega CLI's OAuth resolver.
import { execFile } from 'node:child_process';
import { readFile, readdir, writeFile } from 'node:fs/promises';
import { dirname, join } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { promisify } from 'node:util';

const model = 'gpt-5.6-terra';
const root = dirname(dirname(fileURLToPath(import.meta.url)));
const run = promisify(execFile);
const log = (type, fields = {}) => console.log(JSON.stringify({
  protocol: 'omega-events/v1', type, at: new Date().toISOString(), ...fields,
}));

async function verify({ python, candidate, receipt, project }) {
  let output;
  let exitCode = 0;
  try {
    output = await run(python, ['-m', 'verifier', ...(project ? ['--project', project] : ['--provider', 'offline']), '--candidate-dir', candidate], {
      cwd: root, env: { PATH: process.env.PATH }, timeout: 90_000, maxBuffer: 256_000,
    });
  } catch (error) {
    if (![1, 2].includes(error.code)) throw new Error('The independent verifier could not execute.');
    exitCode = error.code;
    output = error;
  }
  const report = JSON.parse(output.stdout);
  await writeFile(receipt, JSON.stringify({ exit_code: exitCode, report }), { flag: 'wx', mode: 0o600 });
  return {
    status: report.status,
    provider: report.provider,
    checks: report.results[0].checks.map(({ check, passed }) => ({ check, passed })),
  };
}

try {
  process.stdin.setEncoding('utf8');
  let data = '';
  for await (const chunk of process.stdin) data += chunk;
  const request = JSON.parse(data);
  const { role, installation } = request;
  if (role !== 'investigator' && role !== 'verifier') throw new Error('Unknown Omega worker role.');
  const manifest = JSON.parse(await readFile(join(installation, 'package.json'), 'utf8'));
  if (manifest.name !== '@future-agi/omega' || manifest.version !== '1.9.0') {
    throw new Error('The installed Omega worker adapter requires @future-agi/omega 1.9.0.');
  }
  const chunks = join(installation, 'chunks');
  const candidates = (await readdir(chunks)).filter((name) => /^backend-provider-[\w-]+\.mjs$/.test(name));
  if (candidates.length !== 1) throw new Error('Could not locate the installed Omega OAuth resolver.');
  const { resolveBackendProvider } = await import(pathToFileURL(join(chunks, candidates[0])));
  const { OmegaRuntime, ProviderRegistry, ToolRegistry, defineTool } =
    await import(pathToFileURL(join(installation, 'hub-core.mjs')));
  const backend = await resolveBackendProvider(['--backend', 'openai', '--model', model], process.env);
  if (!backend.ok) throw new Error('Omega could not resolve the existing OpenAI login.');
  let proof;
  const name = 'samaritan_verify_candidate';
  const isVerifier = role === 'verifier';
  const tools = new ToolRegistry();
  if (isVerifier) {
    tools.register(defineTool({
      name,
      description: 'Run the independent checks on the saved candidate. Takes no arguments.',
      inputSchema: { type: 'object', properties: {}, additionalProperties: false },
      async execute() {
        log('tool.started', { tool: name });
        proof ??= verify(request);
        const result = await proof;
        log('tool.completed', { tool: name, status: result.status });
        return result;
      },
    }));
  }
  const runtime = new OmegaRuntime({
    providers: new ProviderRegistry().register(backend.provider), tools, maxTurns: 4,
    trace: { record(event) {
      if (event.kind === 'run.started') log('run.started', { run_id: event.runId, model });
    }, list: () => [] },
  });
  const outcome = await runtime.run({
    id: `samaritan-${role}`, name: `Samaritan ${role}`, model: backend.provider.id,
    tools: isVerifier ? [name] : [],
    instructions: isVerifier
      ? 'Trigger the independent verifier and report what its tool returned. Do not guess the result.'
      : 'You investigate broken API integrations.',
  }, { input: isVerifier ? `Call ${name} now with no arguments. Then summarize the tool result.` : request.input });
  if (isVerifier && !proof) {
    log('tool.missing', { output: outcome.content });
    throw new Error('Omega finished without invoking its verification tool.');
  }
  if (isVerifier) await proof;
  log('run.finished', { status: 'completed', output: outcome.content });
} catch (error) {
  log('run.finished', { status: 'failed', error: error.message });
  process.exitCode = 1;
}
