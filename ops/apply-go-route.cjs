// The Paperclip process adapter supplies a short-lived run token.
const FREE = 'opencode/deepseek-v4.1-flash-free';

async function main() {
  const { PAPERCLIP_RUN_ID: runId, PAPERCLIP_API_KEY: token, NC_ROUTINE_ID: routineId, NC_AGENT_IDS: ids, NC_ENVIRONMENT_ID: environment } = process.env;
  const uuid = /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/;
  const agents = (ids ?? '').split(',');
  if (![runId, routineId, environment, ...agents].every(id => uuid.test(id)) || !token) throw Error('missing route setup');
  async function api(path, patch) {
    const response = await fetch('http://127.0.0.1:3100/api/' + path, {
      method: patch ? 'PATCH' : 'GET', redirect: 'error', signal: AbortSignal.timeout(8000),
      headers: { Authorization: 'Bearer ' + token, 'X-Paperclip-Run-Id': runId, 'Content-Type': 'application/json' },
      body: patch ? JSON.stringify(patch) : undefined,
    });
    if (!response.ok) throw Error('Paperclip request failed (' + response.status + ')');
    return response.json();
  }
  const run = await api('heartbeat-runs/' + runId);
  const issueId = run.issueId ?? run.contextSnapshot?.issueId;
  if (!uuid.test(issueId)) throw Error('missing routine issue');
  const issue = await api('issues/' + issueId);
  if (issue.originKind !== 'routine_execution' || issue.originId !== routineId) throw Error('unexpected routine');
  const payload = [...issue.description.matchAll(/```json\s*([\s\S]*?)```/g)].at(-1);
  const event = JSON.parse(payload?.[1] ?? '{}');
  const age = Date.now() - Date.parse(event.checkedAt);
  if (event.kind !== 'nc-go-quota' || !['limited', 'available'].includes(event.mode) || !(age >= 0 && age <= 900000)) {
    throw Error('missing or stale allowance event');
  }
  for (const id of agents) {
    const path = 'agents/' + id;
    const agent = await api(path);
    if (agent.adapterType !== 'opencode_local' || agent.defaultEnvironmentId !== environment) continue;
    const { model, ncPreviousGoModel: previous } = agent.adapterConfig;
    if (event.mode === 'limited' && !previous && model?.startsWith('opencode-go/')) {
      await api(path, { adapterConfig: { model: FREE, ncPreviousGoModel: model } });
      console.log(agent.name + ': using verified free model');
    } else if (event.mode === 'available' && previous?.startsWith('opencode-go/')) {
      await api(path, { adapterConfig: { ...(model === FREE ? { model: previous } : {}), ncPreviousGoModel: null } });
      console.log(agent.name + ': Go allowance restored');
    }
  }
  await api('issues/' + issueId, { status: 'done' });
}

main().catch(error => {
  console.error('Quota route deferred: ' + (error instanceof SyntaxError ? 'invalid payload' : error.message));
  process.exitCode = 1;
});
