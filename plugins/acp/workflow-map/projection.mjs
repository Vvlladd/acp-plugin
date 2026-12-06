// Only selected, bounded fields cross the browser boundary. Event prose is never projected.
const array = (value) => (Array.isArray(value) ? value : []);
const identifier = (value) =>
  typeof value === 'string' && /^[\w-]{1,100}$/.test(value) ? value : null;
const typed = (value, fallback = 'Unknown') =>
  typeof value === 'string' && /^[\w .+-]{1,100}$/.test(value) ? value : fallback;
const plain = (value, fallback = 'Task') =>
  typeof value === 'string' && value.trim()
    ? Array.from(value.replace(/[\u0000-\u001f\u007f]/g, ' '))
        .slice(0, 160)
        .join('')
    : fallback;
const nodeId = (kind, id) => `${kind}:${id}`;
const gitObjectId = (value) =>
  typeof value === 'string' && /^(?:[a-f0-9]{40}|[a-f0-9]{64})$/.test(value) ? value : null;
const decisionActor = (actor, leadDecision) => leadDecision === true ? 'Lead' : actor === 'mcp' ? 'MCP' : actor ? 'Human' : 'Decision';
const newest = (a, b) =>
  (b.startedAt || b.createdAt || b.lastActivityAt || '').localeCompare(
    a.startedAt || a.createdAt || a.lastActivityAt || '',
  ) ||
  String(a.attemptId || a.agentId || a.gateId).localeCompare(
    String(b.attemptId || b.agentId || b.gateId),
  );

function groupByRun(rows, idField) {
  const groups = new Map();
  for (const row of array(rows)) {
    if (!identifier(row?.runId) || (idField && !identifier(row[idField]))) continue;
    if (!groups.has(row.runId)) groups.set(row.runId, []);
    groups.get(row.runId).push(row);
  }
  return groups;
}

function activityLabel(event, agents, attempts) {
  const attempt = attempts.get(event.attemptId);
  const agent = agents.get(event.agentId || attempt?.agentId);
  const actor = agent ? typed(agent.role, 'Agent') : 'Agent';
  switch (event.kind) {
    case 'run.created':
      return 'Task created';
    case 'run.status':
      return `Task status: ${typed(event.status)}`;
    case 'loop.state':
      return `Workflow stage: ${typed(event.state)}`;
    case 'agent.progress':
      return `${actor} reported progress`;
    case 'agent.created':
      return `${actor} joined the task`;
    case 'agent.status':
      return `${actor} status: ${typed(event.status)}`;
    case 'attempt.started':
      return `${actor} started an attempt`;
    case 'attempt.finished':
      return `${actor} finished an attempt: ${typed(event.status)}`;
    case 'gate.created':
      return 'Decision requested';
    case 'run.lead_authorized':
      return 'Lead decisions enabled for this run';
    case 'worker.message':
      return `${event.followup ? 'Follow-up' : 'Task'} sent to ${actor}`;
    case 'gate.resolving':
      return `${decisionActor(event.by, event.leadDecision)} resolving`;
    case 'gate.resolved':
      return `Decision: ${typed(event.status)}`;
    case 'run.delegated':
      return 'Work delegated to another task';
    case 'plan.item':
      return `Plan item: ${typed(event.status)}`;
    case 'plan.created':
      return 'Plan created';
    case 'diff.frozen':
      return 'Review evidence frozen';
    case 'review.verdict':
      return `Review verdict: ${typed(event.verdict)}`;
    case 'verify.report':
      return `Verification: ${typed(event.status)}`;
    case 'security.verdict':
      return `Security verdict: ${typed(event.verdict)}`;
    case 'integrate.committed':
      return gitObjectId(event.sha) ? `Local commit ${event.sha.slice(0, 10)} created` : 'Changes integrated';
    case 'run.recovered':
      return 'Task recovered';
    default:
      return null;
  }
}

function modelName(agent, reportedId) {
  if (agent.provider === 'claude') {
    const match = /^claude-(opus|sonnet|haiku|fable)-(\d+)-(\d+)(?:-(\d{8}))?$/.exec(reportedId || agent.model);
    if (match) return `Claude ${match[1][0].toUpperCase()}${match[1].slice(1)} ${match[2]}.${match[3]}${match[4] ? ' (' + match[4] + ')' : ''}`;
  }
  if (agent.provider === 'claude' && ['opus', 'sonnet', 'haiku', 'fable'].includes(agent.model))
    return `Claude ${agent.model[0].toUpperCase()}${agent.model.slice(1)} (configured alias)`;
  return typed(agent.model);
}

// Project only counts and closed outcomes. Keep filenames, hashes and worker prose local.
function batchResults(checks, batches, role) {
  const matched = new Map();
  let failed = 0, blocked = 0, gaps = 0;
  for (const check of array(checks).filter(c => c?.role === role)) {
    if (!Number.isInteger(check.batch)) return { value: 'Inconsistent batch evidence' };
    const hash = batches[check.batch - 1]?.diffHash;
    if (matched.has(check.batch) ||
        typeof hash !== 'string' || !/^[a-f0-9]{64}$/.test(hash) || hash !== check.diffHash ||
        !['pass', 'fail', 'blocked'].includes(check.outcome)) {
      return { value: 'Inconsistent batch evidence' };
    }
    matched.set(check.batch, check);
    if (check.outcome === 'fail') failed++;
    if (check.outcome === 'blocked') blocked++;
    gaps += array(check.coverage?.skipped).length;
  }
  const parts = [`${matched.size} of ${batches.length} batch results`];
  if (failed) parts.push(`${failed} failed`);
  if (blocked) parts.push(`${blocked} blocked`);
  if (gaps) parts.push(`${gaps} gap${gaps === 1 ? '' : 's'} reported`);
  return { value: parts.join(' · '), first: matched.get(1) };
}

function visualCoverage(requested, images, first) {
  if (!requested) return 'Metadata only';
  if (Array.isArray(images) && images.length === 0) return 'No eligible target images';
  const seen = first?.coverage?.inspectedImages;
  if (!Array.isArray(images) || !Array.isArray(seen)) return 'Coverage unavailable';
  const eligible = new Set(images);
  if (eligible.size !== images.length || new Set(seen).size !== seen.length ||
      seen.some(path => typeof path !== 'string' || !eligible.has(path))) return 'Coverage unavailable';
  return `Reviewer reported viewing ${seen.length} of ${images.length} eligible images`;
}

function auditDetails(run) {
  const { steps, assignments, inspectImages } = run.execution;
  const snapshot = run.audit?.snapshot, evidence = snapshot?.evidence;
  const details = [];
  if (steps?.review && assignments?.reviewer)
    details.push({ label: 'Audit reviewer', value: modelName(assignments.reviewer) });
  const unavailable = value => [...details, { label: 'Audit coverage', value }];
  if (!snapshot) return unavailable('Snapshot unavailable');
  if (snapshot.version === 1) return unavailable('Legacy snapshot without batch coverage');
  if (snapshot.version !== 2 || !Array.isArray(snapshot.files) || !Array.isArray(evidence?.batches))
    return unavailable('Coverage unavailable');
  if (!snapshot.files.length && !evidence.batches.length) return unavailable('No changes to inspect');
  if (!snapshot.files.length || !evidence.batches.length) return unavailable('Inconsistent batch evidence');
  if (Number.isSafeInteger(evidence.binaryFiles) && evidence.binaryFiles >= 0)
    details.push({ label: 'Binary files', value: `${evidence.binaryFiles} with metadata` });
  if (steps?.verify) {
    const tests = array(run.audit.checks).filter(c => c?.role === 'verifier');
    const test = tests[0];
    const recorded = tests.length === 1 && typeof snapshot.diffHash === 'string' &&
      test.diffHash === snapshot.diffHash && ['pass', 'fail', 'blocked', 'nothing_to_run'].includes(test.outcome);
    details.push({ label: 'Tests', value: recorded ? test.outcome.replaceAll('_', ' ') : 'No matching result' });
  }
  for (const [enabled, role, label] of [
    [steps?.review, 'reviewer', 'Code review'],
    [steps?.security, 'security', 'Security review'],
  ]) {
    if (!enabled) continue;
    const result = batchResults(run.audit.checks, evidence.batches, role);
    details.push({ label, value: result.value });
    if (role === 'reviewer')
      details.push({ label: 'Visual inspection', value: visualCoverage(inspectImages, evidence.imageFiles, result.first) });
  }
  return details;
}

// A plan owns a child only through the daemon's durable link or an unambiguous
// recorded item. A shared title, lead, branch or creation time proves nothing.
function planMembership(runs, eventsByRun) {
  const byId = new Map(runs.map(run => [run.runId, run]));
  const fallback = new Map();
  for (const parent of runs) {
    for (const event of eventsByRun.get(parent.runId) || []) {
      if (event.kind !== 'plan.item' || !identifier(event.itemRunId) ||
          !typed(event.itemId, null) || (parent.lastSeq != null && event.seq > parent.lastSeq)) continue;
      const prior = fallback.get(event.itemRunId);
      const link = { planParentId: parent.runId, planItemId: event.itemId };
      fallback.set(event.itemRunId, prior === undefined ||
        (prior?.planParentId === parent.runId && prior.planItemId === event.itemId) ? link : null);
    }
  }
  const result = new Map();
  for (const run of runs) {
    const link = Object.hasOwn(run, 'planParentId')
      ? { planParentId: identifier(run.planParentId), planItemId: typed(run.planItemId, null) }
      : fallback.get(run.runId);
    if (link && byId.has(link.planParentId) && link.planParentId !== run.runId)
      result.set(run.runId, link);
  }
  return result;
}

function deliverySummary(record) {
  if (!['recorded', 'delivered', 'superseded'].includes(record?.disposition)) return null;
  const stale = record.disposition === 'recorded' && record.stale === true;
  return {
    disposition: record.disposition,
    stale,
    deliveredSha: gitObjectId(record.deliveredSha),
    checksPassed: !stale && record.checksPassed === true && !!gitObjectId(record.deliveredSha),
    remaining: [...new Set(array(record.remaining).map(item => {
      switch (item) {
        case 'manual_qa': return 'manual QA';
        case 'merge': return 'merge';
        case 'review': return 'review';
        case 'publish': return 'publication';
        default: return 'other host action';
      }
    }))],
  };
}

// Show only bounded identities and recorded comparison states. Never forward artifact
// text, provenance, paths or the worker's original result to the run picker.
function draftDetails(record) {
  const draft = record.draft;
  if (!draft) return [{ label: 'Recorded draft', value: 'Unavailable' }];
  const comparison = draft.matchesFrozenInventory === true ? 'Matches frozen source'
    : draft.matchesFrozenInventory === false ? 'Differs from frozen source' : 'Comparison unavailable';
  return [
    { label: 'Draft revision at recording', value: gitObjectId(draft.head) || 'Unavailable' },
    { label: 'Draft checkout at recording', value: comparison },
    { label: 'Frozen patch at recording', value: draft.patchVerified === true ? 'Hash verified' : 'Unavailable' },
  ];
}

function summaryDetails(repair) {
  const count = repair?.originalChars;
  if (!Number.isSafeInteger(count) || count <= 4000 || count > 65536) return [];
  return [{ label: 'Worker summary', value: `Shortened from ${count} characters. Full result saved in result.original.json.` }];
}

function nextDecision(run, gates, delivery) {
  const pending = gates.filter(g => g.status === 'pending');
  const lead = identifier(run.execution?.leadApprovalRunId);
  const human = pending.find(g => !lead || !['integrate', 'plan'].includes(g.kind));
  const gate = human || pending[0];
  if (gate) {
    const action = ({
      plan: 'decide the plan', integrate: 'review local integration',
      escalate: 'resolve the escalation', 'external-verification': 'review host checks in ACP on this Mac',
    })[gate.kind];
    return `${human ? 'You' : 'Lead'} · ${typeof action === 'string' ? action : 'review the pending decision'}`;
  }
  if (delivery?.stale) return 'You · record fresh host evidence for the changed run';
  if (delivery?.disposition === 'recorded') return ['You · review host evidence and decide closure',
    ...delivery.remaining].join(' · ');
  if (delivery?.remaining.length) return `You · ${delivery.remaining.join(', ')}`;
  if (delivery) return '';
  return run.status === 'blocked' ? 'You · inspect the blocker in the host' : '';
}

export function projectWorkflow(snapshot = {}, events = [], reported = new Map(), focus = null) {
  const runs = array(snapshot.runs).filter((run) => identifier(run?.runId));
  const agentsByRun = groupByRun(snapshot.agents, 'agentId');
  const attemptsByRun = groupByRun(snapshot.attempts, 'attemptId');
  const gatesByRun = groupByRun(snapshot.gates, 'gateId');
  const rank = (run) =>
    (gatesByRun.get(run.runId) || []).some((g) => g.status === 'pending')
      ? 2
      : ['running', 'active'].includes(run.status)
        ? 1
        : 0;
  runs.sort(
    (a, b) =>
      rank(b) - rank(a) ||
      (b.createdAt || '').localeCompare(a.createdAt || '') ||
      a.runId.localeCompare(b.runId),
  );
  const visibleRuns = focus ? runs.filter(run => run.runId === focus).slice(0, 1) : runs.slice(0, 100);
  const runMap = new Map(visibleRuns.map((run) => [run.runId, run]));
  const uniqueEvents = new Map();
  for (const event of [...array(snapshot.events), ...array(events)]) {
    if (identifier(event?.runId) && Number.isSafeInteger(event.seq) && event.seq >= 0) {
      uniqueEvents.set(`${event.runId}:${event.seq}`, event);
    }
  }
  const eventsByRun = groupByRun([...uniqueEvents.values()]);
  const membership = planMembership(runs, eventsByRun);
  const summaries = new Map((focus ? visibleRuns : runs.slice(0, 2000)).map(run => {
    const id = run.runId;
    const hostDelivery = deliverySummary(run.hostDelivery);
    const gates = gatesByRun.get(id) || [];
    return [id, {
      id, title: plain(run.task?.title), status: typed(run.status),
      lastSeq: Number.isSafeInteger(run.lastSeq) ? run.lastSeq : 0,
      createdAt: typeof run.createdAt === 'string' ? run.createdAt.slice(0, 40) : '',
      attemptCount: (attemptsByRun.get(id) || []).length,
      nextAction: nextDecision(run, gates, hostDelivery),
      pendingGate: gates.some(g => ['pending', 'resolving'].includes(g.status)),
      ...(hostDelivery ? { hostDelivery } : {}),
      ...membership.get(id),
    }];
  }));
  const closed = new Set(runs.filter(run => run.status === 'externally_closed').map(run => run.runId));
  const durableChildren = new Map();
  for (const run of visibleRuns) {
    const link = membership.get(run.runId);
    if (!link || !run.planParentId) continue;
    if (!durableChildren.has(link.planParentId)) durableChildren.set(link.planParentId, []);
    durableChildren.get(link.planParentId).push([run.runId, link]);
  }
  for (const [childId, link] of membership) {
    const parent = summaries.get(link.planParentId);
    if (parent?.status === 'blocked' && !parent.pendingGate && !parent.hostDelivery &&
        closed.has(childId))
      parent.nextAction = 'You · review blocked plan dependencies in the host';
  }
  // Older snapshots omit relationship fields. Recover only from creation events belonging to
  // the same run and agent, bounded by that run's recorded sequence; never guess from another run.
  for (const run of visibleRuns) {
    if (!Number.isSafeInteger(run.lastSeq) || run.lastSeq < 0) continue;
    const created = new Map();
    for (const event of eventsByRun.get(run.runId) || []) {
      if (event.kind === 'agent.created' && event.seq <= run.lastSeq && identifier(event.agentId)
          && !created.has(event.agentId)) created.set(event.agentId, event);
    }
    const agents = agentsByRun.get(run.runId);
    if (!agents) continue;
    agentsByRun.set(run.runId, agents.map((agent) => {
      const event = created.get(agent.agentId);
      if (!event || event.role !== agent.role) return agent;
      return {
        ...agent,
        ...(!Object.hasOwn(agent, 'origin') && ['lead', 'control-plane'].includes(event.origin)
          ? { origin: event.origin } : {}),
        ...(!Object.hasOwn(agent, 'parentAgentId') && identifier(event.parentAgentId)
          ? { parentAgentId: event.parentAgentId } : {}),
      };
    }));
  }
  const modelByAgent = new Map();
  for (const [runId, agents] of agentsByRun) {
    const recent = new Map();
    for (const attempt of [...(attemptsByRun.get(runId) || [])].sort(newest)) {
      if (!recent.has(attempt.agentId)) recent.set(attempt.agentId, attempt);
    }
    for (const agent of agents) {
      const attempt = recent.get(agent.agentId);
      modelByAgent.set(agent, modelName(agent, attempt && reported.get(runId + '/' + attempt.attemptId)));
    }
  }
  const projected = visibleRuns.map((run) => {
    const id = run.runId;
    const agents = [...(agentsByRun.get(id) || [])].sort(
      (a, b) =>
        Number(b.processState === 'running') - Number(a.processState === 'running') || newest(a, b),
    );
    const attempts = [...(attemptsByRun.get(id) || [])].sort(
      (a, b) => Number(b.status === 'running') - Number(a.status === 'running') || newest(a, b),
    );
    const gates = [...(gatesByRun.get(id) || [])].sort(
      (a, b) => Number(b.status === 'pending') - Number(a.status === 'pending') || newest(a, b),
    );
    const ownEvents = (eventsByRun.get(id) || [])
      .filter((event) => run.lastSeq == null || event.seq <= run.lastSeq)
      .sort((a, b) => a.seq - b.seq);
    const agentMap = new Map(agents.map((agent) => [agent.agentId, agent]));
    const attemptMap = new Map(attempts.map((attempt) => [attempt.attemptId, attempt]));
    const nodes = [],
      edges = [],
      keys = new Set(),
      edgeKeys = new Set();
    let omitted = 0;
    function add(node) {
      if (keys.has(node.id)) return;
      if (nodes.length >= 250) {
        omitted++;
        return;
      }
      keys.add(node.id);
      nodes.push(node);
    }
    function edge(from, to, kind, label) {
      const key = `${from}\0${to}\0${kind}`;
      if (!keys.has(from) || !keys.has(to) || edgeKeys.has(key) || edges.length >= 500) return;
      edgeKeys.add(key);
      edges.push({ from, to, kind, label });
    }
    const { title, hostDelivery, nextAction } = summaries.get(id);
    const leadApproved = identifier(run.execution?.leadApprovalRunId) !== null;
    add({
      id: nodeId('run', id),
      kind: 'run',
      title,
      subtitle: 'Task',
      status: typed(run.status),
      leadApproved,
      canAuthorizeLead: !hostDelivery && !['cancelled', 'integrated', 'completed', 'failed', 'externally_closed'].includes(run.status)
        && !['audit', 'debate'].includes(run.execution?.mode)
        && (!run.execution?.leadOwnerRunId || run.execution.leadOwnerRunId === id)
        && (run.execution?.terminalLeadRequested === true || agents.some((a) => a.role === 'lead')),
      details: [
        { label: 'Run ID', value: id },
        ...(hostDelivery ? [
          { label: 'Host delivery', value: hostDelivery.stale ? 'Historical evidence' : hostDelivery.disposition },
          { label: hostDelivery.stale ? 'Previous host revision' : 'Host revision', value: hostDelivery.deliveredSha || 'Unavailable' },
          ...draftDetails(run.hostDelivery),
          { label: 'Host checks', value: hostDelivery.stale ? 'The run changed. Record fresh host evidence.'
            : hostDelivery.checksPassed ? 'Reported passing' : 'Passing checks unconfirmed' },
        ] : []),
        ...(nextAction ? [{ label: 'Next action', value: nextAction }] : []),
        ...(run.execution?.mode === 'audit' ? auditDetails(run) : [
          { label: 'Decision authority', value: identifier(run.execution?.leadApprovalRunId) ? 'Lead approved for this run' : 'Human approval by default' },
        ]),
      ],
    });
    const owner = run.execution?.leadOwnerRunId || id;
    const roleModel = (runId, role) => {
      const matches = (agentsByRun.get(runId) || []).filter(agent => agent.role === role);
      return matches.length === 1 ? modelByAgent.get(matches[0]) : null;
    };
    // Reserve decisions first, then active agents and recent attempts.
    for (const gate of gates) {
      const kind = typed(gate.kind);
      const awaitingLead = gate.status === 'pending' && leadApproved && ['plan', 'integrate'].includes(kind);
      const sha = kind === 'integrate' && gate.status === 'approved' && gitObjectId(gate.sha);
      const actor = decisionActor(gate.resolvedBy, gate.leadDecision);
      const settled = ['approved', 'denied'].includes(gate.status);
      const outcome = settled && gate.resolvedBy
        ? `${gate.status === 'approved' ? 'Approved' : 'Denied'} ${actor === 'Lead' ? 'by the lead' : actor === 'Human' ? 'by a person' : 'through MCP'}` : null;
      add({
        id: nodeId('gate', gate.gateId),
        kind: 'gate',
        gateId: gate.gateId,
        gateKind: kind,
        title: kind === 'integrate' ? 'Integration decision'
          : kind === 'external-verification' ? 'Host verification' : `${kind} decision`,
        awaitingLead,
        subtitle: outcome || (gate.resolvedBy ? `${actor} decision`
          : awaitingLead ? 'Waiting for the lead' : 'Decision'),
        status: typed(gate.status),
        details: [
          ...(sha ? [{ label: 'Local commit', value: sha }] : []),
          ...[['Run lead', roleModel(owner, 'lead')], ['Run builder', roleModel(id, 'builder')]]
            .filter(([, value]) => value).map(([label, value]) => ({label, value})),
          ...(kind === 'integrate' && run.steps?.review === false ? [{ label: 'Separate reviewer', value: 'Not selected' }] : []),
        ],
      });
      edge(nodeId('run', id), nodeId('gate', gate.gateId), 'decision', 'Decision');
    }
    const leads = agents.filter((agent) => agent.role === 'lead');
    const leadNode = leads.length === 1 ? nodeId('agent', leads[0].agentId) : null;
    const candidateCount = Math.max(agents.length, attempts.length);
    for (let index = 0; index < candidateCount; index++) {
      const agent = agents[index];
      if (agent) {
        const permissionWait = attempts.some((a) => a.agentId === agent.agentId && a.error?.code === 'native_permission_required');
        add({
          id: nodeId('agent', agent.agentId),
          kind: 'agent',
          agentId: agent.agentId,
          role: typed(agent.role, 'Agent'),
          title: typed(agent.role, 'Agent'),
          subtitle: 'Agent',
          status: permissionWait ? 'waiting_for_native_permission' : typed(agent.processState),
          details: [
            { label: 'Provider', value: typed(agent.provider) },
            { label: 'Model', value: modelByAgent.get(agent) },
            { label: 'Stage', value: typed(agent.turnState) },
            ...(permissionWait ? [{ label: 'Native access', value: 'A required action was denied or requested. Worker-specific grant verification is unavailable; this worker cannot resume.' }] : []),
          ],
        });
      }
      const attempt = attempts[index];
      if (attempt) {
        const role = typed(agentMap.get(attempt.agentId)?.role, 'Agent');
        add({
          id: nodeId('attempt', attempt.attemptId),
          kind: 'attempt',
          title: `${role} ${typed(attempt.kind, 'work')} attempt`,
          subtitle: `Attempt ${attempt.attemptId.slice(0, 8)}`,
          status: typed(attempt.status),
          details: [
            { label: 'Attempt ID', value: attempt.attemptId },
            { label: 'Kind', value: typed(attempt.kind) },
            ...summaryDetails(attempt.summaryRepair),
            ...(attempt.startedAt ? [{ label: 'Started', value: attempt.startedAt }] : []),
            ...(attempt.finishedAt ? [{ label: 'Finished', value: attempt.finishedAt }] : []),
          ],
        });
      }
    }
    for (const agent of agents) {
      const target = nodeId('agent', agent.agentId);
      const parent = identifier(agent.parentAgentId) ? nodeId('agent', agent.parentAgentId) : null;
      const source = parent || (agent.origin === 'lead' && agent.role !== 'lead' ? leadNode : null);
      if (source && keys.has(source)) edge(source, target, 'delegation', 'Delegated');
      else edge(nodeId('run', id), target, 'membership', agent.role === 'lead' ? 'Coordinates' : 'Member');
    }
    // Connect after adding all nodes, because a recent attempt's agent may be later in the list.
    for (const attempt of attempts)
      edge(
        nodeId('agent', attempt.agentId),
        nodeId('attempt', attempt.attemptId),
        'attempt',
        'Attempt',
      );
    const planTargets = new Map();
    for (const event of ownEvents) {
      if (event.kind === 'plan.item' && identifier(event.itemId) && identifier(event.itemRunId))
        planTargets.set(event.itemId, event.itemRunId);
    }
    for (const event of ownEvents) {
      if (
        ['review.verdict', 'verify.report', 'security.verdict'].includes(event.kind) &&
        identifier(event.builderAttemptId) &&
        identifier(event.attemptId)
      ) {
        edge(
          nodeId('attempt', event.builderAttemptId),
          nodeId('attempt', event.attemptId),
          'evidence',
          'Checked',
        );
      }
      if (
        event.kind === 'agent.created' &&
        identifier(event.agentId) &&
        identifier(event.parentAgentId)
      ) {
        edge(
          nodeId('agent', event.parentAgentId),
          nodeId('agent', event.agentId),
          'delegation',
          'Delegated',
        );
      }
      if (
        event.kind === 'run.delegated' &&
        identifier(event.delegatedRunId) &&
        event.delegatedRunId !== id &&
        runMap.has(event.delegatedRunId)
      ) {
        const target = nodeId('delegation', `run-${event.delegatedRunId}`);
        const workers = (agentsByRun.get(event.delegatedRunId) || []).filter((agent) =>
          event.target === 'worker' && agent.role === event.role && agent.origin === 'lead' && !agent.parentAgentId);

        add({
          id: target,
          kind: 'delegation',
          title: plain(runMap.get(event.delegatedRunId).task?.title),
          subtitle:
            event.target === 'plan' ? 'Delegated plan' : `Delegated ${typed(event.role, 'task')}`,
          status: typed(runMap.get(event.delegatedRunId).status),
          details: [],
          targetRunId: event.delegatedRunId,
          ...(workers.length === 1 ? { workerAgentId: workers[0].agentId, workerRole: typed(workers[0].role) } : {}),
        });
        edge(leadNode && keys.has(leadNode) ? leadNode : nodeId('run', id), target, 'delegation', 'Delegated');
      }
      if (event.kind === 'plan.item' && identifier(event.itemId)) {
        if (
          identifier(event.itemRunId) &&
          planTargets.get(event.itemId) === event.itemRunId &&
          event.itemRunId !== id &&
          membership.get(event.itemRunId)?.planParentId === id &&
          membership.get(event.itemRunId)?.planItemId === event.itemId &&
          runMap.has(event.itemRunId)
        ) {
          const target = nodeId('delegation', `plan-${event.itemId}`);
          add({
            id: target,
            kind: 'delegation',
            title: plain(runMap.get(event.itemRunId).task?.title),
            subtitle: `Plan item ${typed(event.itemId)}`,
            status: typed(runMap.get(event.itemRunId).status),
            details: [],
            targetRunId: event.itemRunId,
          });
          edge(nodeId('run', id), target, 'plan', 'Plan item');
        }
        if (identifier(event.gateId))
          edge(nodeId('run', id), nodeId('gate', event.gateId), 'plan', 'Plan decision');
      }
    }
    for (const [childId, link] of durableChildren.get(id) || []) {
      if (nodes.some(n => n.kind === 'delegation' && n.targetRunId === childId)) continue;
      const target = nodeId('delegation', `child-${childId}`);
      add({ id: target, kind: 'delegation', title: plain(runMap.get(childId).task?.title),
        subtitle: `Plan item ${link.planItemId || ''}`.trim(), status: typed(runMap.get(childId).status),
        details: [], targetRunId: childId });
      edge(nodeId('run', id), target, 'plan', 'Plan item');
    }
    const activity = ownEvents
      .map((event) => ({ event, label: activityLabel(event, agentMap, attemptMap) }))
      .filter((item) => item.label)
      .slice(-40)
      .reverse()
      .map(({ event, label }) => {
        const target =
          ['gate', 'attempt', 'agent']
            .map((kind) => nodeId(kind, event[`${kind}Id`]))
            .find((key) => keys.has(key)) || nodeId('run', id);
        return {
          id: `${id}:${event.seq}`,
          label,
          at: typeof event.ts === 'string' ? event.ts.slice(0, 40) : '',
          nodeId: target,
        };
      });
    return {
      ...summaries.get(id),
      nodes,
      edges,
      activity,
      omitted,
    };
  });
  return { runs: projected, history: [...summaries.values()], historyOmitted: Math.max(0, runs.length - summaries.size) };
}
