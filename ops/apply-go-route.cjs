// The Paperclip process adapter supplies a short-lived run token.
const FREE = 'opencode/deepseek-v4.1-flash-free';
const ACTIVE_RUNS = new Set(['queued', 'running', 'scheduled_retry']);
const PRIORITY = { critical: 0, high: 1, medium: 2, low: 3 };

async function dispatchFreeIssue(api, { company, environment, label, runId, agentId }) {
  const workspace = 'companies/' + company;
  const runs = await api(workspace + '/heartbeat-runs?limit=50');
  if (runs.some(run => run.id !== runId && run.agentId !== agentId && ACTIVE_RUNS.has(run.status))) return;

  const issues = await api(workspace + '/issues?status=backlog&labelId=' + label);
  issues.sort((a, b) => (PRIORITY[a.priority] ?? 4) - (PRIORITY[b.priority] ?? 4)
    || String(a.createdAt).localeCompare(String(b.createdAt)));
  for (const entry of issues) {
    if (!entry.assigneeAgentId || entry.status !== 'backlog') continue;
    const issue = await api('issues/' + entry.id);
    if (issue.status !== 'backlog' || issue.executionRunId || issue.executionBlocker || issue.activeRecoveryAction
      || issue.blockedBy?.some(blocker => blocker.status !== 'done')) continue;
    const [interactions, approvals] = await Promise.all([
      api('issues/' + issue.id + '/interactions'),
      api('issues/' + issue.id + '/approvals'),
    ]);
    if (interactions.some(item => item.status === 'pending')
      || approvals.some(item => item.status !== 'approved')) continue;
    const agent = await api('agents/' + issue.assigneeAgentId);
    if (agent.adapterType !== 'opencode_local' || agent.defaultEnvironmentId !== environment
      || agent.lifecycleState !== 'ready' || agent.status === 'running') continue;

    const response = await fetch('https://models.dev/api.json', { redirect: 'error', signal: AbortSignal.timeout(10000) });
    if (!response.ok) throw Error('free catalog unavailable');
    const catalog = await response.json();
    const cost = catalog.opencode?.models?.[FREE.split('/')[1]]?.cost;
    if (cost?.input !== 0 || cost.output !== 0) return;
    const override = issue.assigneeAdapterOverrides ?? {};
    await api('issues/' + issue.id, {
      status: 'todo',
      assigneeAdapterOverrides: { ...override, adapterConfig: { timeoutSec: 720, ...override.adapterConfig, model: FREE } },
    });
    console.log(`Started ${issue.identifier} on the verified free route`);
    return;
  }
}

async function main() {
  const { PAPERCLIP_RUN_ID: runId, PAPERCLIP_API_KEY: token, NC_ROUTINE_ID: routineId, NC_AGENT_IDS: ids, NC_ENVIRONMENT_ID: environment } = process.env;
  const uuid = /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/;
  const agents = (ids ?? '').split(',');
  if (![runId, routineId, environment, ...agents].every(id => uuid.test(id)) || !token) throw Error('missing route setup');
  async function api(path, patch) {
    const headers = { 'X-Paperclip-Run-Id': runId, 'Content-Type': 'application/json' };
    headers.Authorization = ['Bearer', token].join(' ');
    const response = await fetch('http://127.0.0.1:3100/api/' + path, {
      method: patch ? 'PATCH' : 'GET', redirect: 'error', signal: AbortSignal.timeout(8000),
      headers,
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
  if (!payload) {
    const company = process.env.PAPERCLIP_COMPANY_ID;
    const agentId = process.env.PAPERCLIP_AGENT_ID;
    const label = process.env.NC_FREE_QUEUE_LABEL;
    if (![company, agentId, label].every(id => uuid.test(id))) throw Error('missing free queue setup');
    await dispatchFreeIssue(api, { company, environment, label, runId, agentId });
    await api('issues/' + issueId, { status: 'done' });
    return;
  }
  const event = JSON.parse(payload[1]);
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
