import { useState, useEffect, useCallback } from 'react';
import { useParams, Link } from 'react-router-dom';
import { ArrowLeft, RefreshCw, Play, AlertTriangle, CheckCircle, XCircle, Clock, Zap, Users, FileText, Shield, GitBranch, History, ChevronDown, ChevronUp, ExternalLink } from 'lucide-react';
import { format } from 'date-fns';
import { casesApi } from '../api';
import { StatusBadge } from '../components/common';

const SECTIONS = [
  { id: 'payment', label: 'Payment Details', icon: FileText },
  { id: 'agents', label: 'Blackboard Agents', icon: Users },
  { id: 'diagnosis', label: 'Controller Diagnosis', icon: Zap },
  { id: 'policy', label: 'Policy Decision', icon: Shield },
  { id: 'quorum', label: 'Quorum Gate', icon: GitBranch },
  { id: 'saga', label: 'Saga Timeline', icon: History },
  { id: 'outcome', label: 'Outcome', icon: CheckCircle },
  { id: 'audit', label: 'Audit Trail', icon: FileText },
];

export function CaseDetail() {
  const { caseId } = useParams();
  const [caseData, setCaseData] = useState(null);
  const [agents, setAgents] = useState([]);
  const [diagnosis, setDiagnosis] = useState(null);
  const [policy, setPolicy] = useState(null);
  const [quorum, setQuorum] = useState(null);
  const [saga, setSaga] = useState(null);
  const [outcome, setOutcome] = useState(null);
  const [events, setEvents] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [activeSection, setActiveSection] = useState('payment');
  const [expandedSections, setExpandedSections] = useState(new Set(SECTIONS.map(s => s.id)));

  const fetchData = useCallback(async () => {
    if (!caseId) return;
    try {
      setLoading(true);
      setError(null);
      const [
        caseRes,
        agentsRes,
        diagnosisRes,
        policyRes,
        quorumRes,
        sagaRes,
        outcomeRes,
        eventsRes,
      ] = await Promise.all([
        casesApi.get(caseId).catch(() => null),
        casesApi.getAgents(caseId).catch(() => []),
        casesApi.getDiagnosis(caseId).catch(() => null),
        casesApi.getPolicy(caseId).catch(() => null),
        casesApi.getQuorum(caseId).catch(() => ({ votes: [], gate: null })),
        casesApi.getSaga(caseId).catch(() => null),
        casesApi.getOutcome(caseId).catch(() => null),
        casesApi.getEvents(caseId).catch(() => []),
      ]);
      setCaseData(caseRes);
      setAgents(agentsRes);
      setDiagnosis(diagnosisRes);
      setPolicy(policyRes);
      setQuorum(quorumRes);
      setSaga(sagaRes);
      setOutcome(outcomeRes);
      setEvents(eventsRes);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load case details');
    } finally {
      setLoading(false);
    }
  }, [caseId]);

  useEffect(() => {
    fetchData();
  }, [fetchData]);

  const toggleSection = (sectionId) => {
    setExpandedSections((prev) => {
      const next = new Set(prev);
      if (next.has(sectionId)) {
        next.delete(sectionId);
      } else {
        next.add(sectionId);
      }
      return next;
    });
  };

  if (loading && !caseData) {
    return (
      <div className="space-y-6">
        <div className="flex items-center gap-4">
          <Link to="/cases" className="btn-secondary">
            <ArrowLeft className="w-4 h-4 mr-2" />
            Back to Cases
          </Link>
        </div>
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {[...Array(8)].map((_, i) => (
            <div key={i} className="card animate-pulse h-64"></div>
          ))}
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="card p-8 text-center">
        <AlertTriangle className="w-12 h-12 text-danger-500 mx-auto mb-4" />
        <h2 className="text-xl font-semibold text-gray-900 mb-2">Failed to load case</h2>
        <p className="text-gray-500 mb-4">{error}</p>
        <button onClick={fetchData} className="btn-primary">
          <RefreshCw className="w-4 h-4 mr-2" />
          Retry
        </button>
      </div>
    );
  }

  if (!caseData) {
    return (
      <div className="card p-8 text-center text-gray-500">
        <p>Case not found</p>
      </div>
    );
  }

  const formatCurrency = (amount) => `₹${amount.toLocaleString()}`;

  const renderSection = (section) => {
    const isExpanded = expandedSections.has(section.id);
    const Icon = section.icon;

    switch (section.id) {
      case 'payment':
        return (
          <div>
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
              <div className="bg-gray-50 p-4 rounded-lg">
                <p className="text-sm text-gray-500">Transaction ID</p>
                <p className="font-mono font-medium text-gray-900">{caseData.transaction_id}</p>
              </div>
              <div className="bg-gray-50 p-4 rounded-lg">
                <p className="text-sm text-gray-500">Amount</p>
                <p className="font-mono font-medium text-gray-900 text-lg">{formatCurrency(caseData.amount)}</p>
              </div>
              <div className="bg-gray-50 p-4 rounded-lg">
                <p className="text-sm text-gray-500">Currency</p>
                <p className="font-medium text-gray-900">{caseData.currency}</p>
              </div>
              <div className="bg-gray-50 p-4 rounded-lg">
                <p className="text-sm text-gray-500">Payment Method</p>
                <p className="font-medium text-gray-900">{caseData.payment_method}</p>
              </div>
              <div className="bg-gray-50 p-4 rounded-lg col-span-1 md:col-span-2">
                <p className="text-sm text-gray-500">Failure Code</p>
                <p className="font-mono font-medium text-gray-900">{caseData.failure_code}</p>
              </div>
              <div className="bg-gray-50 p-4 rounded-lg col-span-1 md:col-span-2">
                <p className="text-sm text-gray-500">Case Type</p>
                <p className="font-medium text-gray-900">{caseData.case_type.replace(/_/g, ' ')}</p>
              </div>
              <div className="bg-gray-50 p-4 rounded-lg">
                <p className="text-sm text-gray-500">Merchant</p>
                <p className="font-mono text-sm text-gray-900">{caseData.merchant_id}</p>
              </div>
              <div className="bg-gray-50 p-4 rounded-lg">
                <p className="text-sm text-gray-500">Customer</p>
                <p className="font-mono text-sm text-gray-900">{caseData.customer_id}</p>
              </div>
              <div className="bg-gray-50 p-4 rounded-lg">
                <p className="text-sm text-gray-500">Issuer Bank</p>
                <p className="font-medium text-gray-900">{caseData.issuer_bank || '—'}</p>
              </div>
              <div className="bg-gray-50 p-4 rounded-lg">
                <p className="text-sm text-gray-500">Checkout Step</p>
                <p className="font-medium text-gray-900">{caseData.checkout_step_where_it_failed || '—'}</p>
              </div>
              <div className="bg-gray-50 p-4 rounded-lg">
                <p className="text-sm text-gray-500">Retry Count</p>
                <p className="font-medium text-gray-900">{caseData.retry_count_so_far}</p>
              </div>
              <div className="bg-gray-50 p-4 rounded-lg">
                <p className="text-sm text-gray-500">Status</p>
                <p><StatusBadge status={caseData.status} size="md" /></p>
              </div>
            </div>
          </div>
        );

      case 'agents':
        return (
          <div className="space-y-4">
            {agents.length === 0 ? (
              <p className="text-gray-500 text-center py-8">No agent analyses found</p>
            ) : (
              agents.map((agent) => (
                <div key={agent.id} className="card p-4">
                  <div className="flex items-start justify-between gap-4">
                    <div className="flex items-center gap-3">
                      <div className="w-10 h-10 bg-primary-100 rounded-lg flex items-center justify-center">
                        <Users className="w-5 h-5 text-primary-600" />
                      </div>
                      <div>
                        <h4 className="font-semibold text-gray-900 capitalize">{agent.agent_type.toLowerCase().replace(/_/g, ' ')}</h4>
                        <p className="text-sm text-gray-500">Hypothesis: <span className="font-mono text-primary-600">{agent.hypothesis}</span></p>
                      </div>
                    </div>
                    <div className="flex items-center gap-4 text-sm">
                      <span className="font-medium">Confidence: <span className="font-mono">{(agent.confidence * 100).toFixed(1)}%</span></span>
                      <StatusBadge status={agent.hypothesis} size="sm" />
                    </div>
                  </div>
                  {agent.reasoning && (
                    <div className="mt-4 p-3 bg-gray-50 rounded-lg">
                      <p className="text-sm text-gray-500">Reasoning: {agent.reasoning}</p>
                    </div>
                  )}
                  {agent.evidence_summary && Object.keys(agent.evidence_summary).length > 0 && (
                    <details className="mt-4">
                      <summary className="text-sm text-gray-500 cursor-pointer">Evidence Summary</summary>
                      <pre className="mt-2 p-3 bg-gray-100 rounded text-xs overflow-x-auto font-mono">
                        {JSON.stringify(agent.evidence_summary, null, 2)}
                      </pre>
                    </details>
                  )}
                  {agent.error && (
                    <div className="mt-4 p-3 bg-danger-50 rounded-lg text-danger-600 text-sm">
                      Error: {agent.error}
                    </div>
                  )}
                </div>
              ))
            )}
          </div>
        );

      case 'diagnosis':
        if (!diagnosis) {
          return <p className="text-gray-500 text-center py-8">No diagnosis found</p>;
        }
        return (
          <div className="space-y-4">
            <div className="card p-4">
              <div className="flex items-center justify-between">
                <div>
                  <h4 className="font-semibold text-gray-900">Final Diagnosis</h4>
                  <p className="text-sm text-gray-500">Category: <span className="font-mono text-primary-600">{diagnosis.category}</span></p>
                </div>
                <div className="text-right">
                  <p className="font-medium">Confidence: <span className="font-mono">{(diagnosis.confidence * 100).toFixed(1)}%</span></p>
                  <StatusBadge status={diagnosis.convergence_status} size="md" />
                </div>
              </div>
              <div className="mt-4 grid grid-cols-1 md:grid-cols-3 gap-4">
                <div className="bg-gray-50 p-3 rounded-lg">
                  <p className="text-sm text-gray-500">Convergence</p>
                  <p className="font-medium capitalize">{diagnosis.convergence_status.replace(/_/g, ' ')}</p>
                </div>
                <div className="bg-gray-50 p-3 rounded-lg">
                  <p className="text-sm text-gray-500">Requires Quorum</p>
                  <p className="font-medium">{diagnosis.requires_quorum ? 'Yes' : 'No'}</p>
                </div>
                <div className="bg-gray-50 p-3 rounded-lg">
                  <p className="text-sm text-gray-500">Escalated to Human</p>
                  <p className="font-medium">{diagnosis.escalated_to_human ? 'Yes' : 'No'}</p>
                </div>
              </div>
            </div>

            {diagnosis.controller_reasoning && (
              <div className="card p-4">
                <h4 className="font-semibold text-gray-900 mb-2">Controller Reasoning</h4>
                <p className="text-gray-700">{diagnosis.controller_reasoning}</p>
              </div>
            )}

            <div className="card p-4">
              <h4 className="font-semibold text-gray-900 mb-2">Agreeing Agents</h4>
              <div className="flex flex-wrap gap-2">
                {(diagnosis.agreeing_agents || []).map((a) => (
                  <span key={a} className="badge-success">{a.replace(/_/g, ' ')}</span>
                ))}
                {(diagnosis.agreeing_agents || []).length === 0 && (
                  <span className="text-gray-500 text-sm">None</span>
                )}
              </div>
            </div>

            <div className="card p-4">
              <h4 className="font-semibold text-gray-900 mb-2">Disagreeing Agents</h4>
              <div className="flex flex-wrap gap-2">
                {(diagnosis.disagreeing_agents || []).map((a) => (
                  <span key={a} className="badge-danger">{a.replace(/_/g, ' ')}</span>
                ))}
                {(diagnosis.disagreeing_agents || []).length === 0 && (
                  <span className="text-gray-500 text-sm">None</span>
                )}
              </div>
            </div>
          </div>
        );

      case 'policy':
        if (!policy) {
          return <p className="text-gray-500 text-center py-8">No policy decision found</p>;
        }
        return (
          <div className="space-y-4">
            <div className="card p-4">
              <div className="flex items-center justify-between">
                <div>
                  <h4 className="font-semibold text-gray-900">Policy Decision</h4>
                  <p className="text-sm text-gray-500">Category: <span className="font-mono">{policy.diagnosis_category}</span></p>
                </div>
                <StatusBadge status={policy.status} size="lg" />
              </div>
              <div className="mt-4 grid grid-cols-1 md:grid-cols-3 gap-4">
                <div className="bg-gray-50 p-3 rounded-lg">
                  <p className="text-sm text-gray-500">Requires Quorum</p>
                  <p className="font-medium">{policy.requires_quorum ? 'Yes' : 'No'}</p>
                </div>
                <div className="bg-gray-50 p-3 rounded-lg">
                  <p className="text-sm text-gray-500">Max Retries</p>
                  <p className="font-medium">{policy.max_retries ?? '—'}</p>
                </div>
                <div className="bg-gray-50 p-3 rounded-lg">
                  <p className="text-sm text-gray-500">Max Contacts</p>
                  <p className="font-medium">{policy.max_contacts ?? '—'}</p>
                </div>
              </div>
            </div>

            {policy.escalation_reason && (
              <div className="card p-4 border-danger-200">
                <h4 className="font-semibold text-danger-600 mb-2 flex items-center gap-2">
                  <AlertTriangle className="w-5 h-5" />
                  Escalation Reason
                </h4>
                <p className="text-gray-700">{policy.escalation_reason}</p>
              </div>
            )}

            <div className="card p-4">
              <h4 className="font-semibold text-gray-900 mb-2">Allowed Actions</h4>
              <div className="flex flex-wrap gap-2">
                {(policy.allowed_actions || []).length > 0 ? (
                  (policy.allowed_actions || []).map((a) => (
                    <span key={a} className="badge-success">{a.replace(/_/g, ' ')}</span>
                  ))
                ) : (
                  <span className="text-gray-500 text-sm">None</span>
                )}
              </div>
            </div>

            {policy.blocked_actions && policy.blocked_actions.length > 0 && (
              <div className="card p-4">
                <h4 className="font-semibold text-gray-900 mb-2">Blocked Actions</h4>
                <div className="flex flex-wrap gap-2">
                  {policy.blocked_actions.map((a) => (
                    <span key={a} className="badge-danger">{a.replace(/_/g, ' ')}</span>
                  ))}
                </div>
              </div>
            )}

            {policy.stopping_rules_triggered && policy.stopping_rules_triggered.length > 0 && (
              <div className="card p-4 border-warning-200">
                <h4 className="font-semibold text-warning-600 mb-2 flex items-center gap-2">
                  <AlertTriangle className="w-5 h-5" />
                  Stopping Rules Triggered
                </h4>
                <ul className="list-disc list-inside text-gray-700 space-y-1">
                  {policy.stopping_rules_triggered.map((r) => (
                    <li key={r} className="text-sm">{r.replace(/_/g, ' ')}</li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        );

      case 'quorum':
        if (!quorum || (!quorum.votes?.length && !quorum.gate)) {
          return <p className="text-gray-500 text-center py-8">No quorum data found</p>;
        }
        return (
          <div className="space-y-4">
            {quorum.gate && (
              <div className="card p-4">
                <div className="flex items-center justify-between">
                  <div>
                    <h4 className="font-semibold text-gray-900">Quorum Gate Result</h4>
                    <p className="text-sm text-gray-500">Action: <span className="font-mono">{quorum.gate.action_being_verified}</span></p>
                  </div>
                  <StatusBadge status={quorum.gate.result} size="lg" />
                </div>
                <div className="mt-4 grid grid-cols-1 md:grid-cols-4 gap-4">
                  <div className="bg-gray-50 p-3 rounded-lg text-center">
                    <p className="text-2xl font-bold text-success-600">{quorum.gate.safe_votes}</p>
                    <p className="text-sm text-gray-500">Safe Votes</p>
                  </div>
                  <div className="bg-gray-50 p-3 rounded-lg text-center">
                    <p className="text-2xl font-bold text-danger-600">{quorum.gate.unsafe_votes}</p>
                    <p className="text-sm text-gray-500">Unsafe Votes</p>
                  </div>
                  <div className="bg-gray-50 p-3 rounded-lg text-center">
                    <p className="text-2xl font-bold text-warning-600">{quorum.gate.abstain_votes}</p>
                    <p className="text-sm text-gray-500">Abstain</p>
                  </div>
                  <div className="bg-gray-50 p-3 rounded-lg text-center">
                    <p className="text-2xl font-bold text-gray-600">{quorum.gate.total_verifiers}</p>
                    <p className="text-sm text-gray-500">Total Verifiers</p>
                  </div>
                </div>
                {quorum.gate.final_reasoning && (
                  <div className="mt-4 p-3 bg-gray-50 rounded-lg">
                    <p className="text-sm text-gray-500">Final Reasoning: {quorum.gate.final_reasoning}</p>
                  </div>
                )}
              </div>
            )}

            <div className="card p-4">
              <h4 className="font-semibold text-gray-900 mb-2">Individual Votes</h4>
              {quorum.votes && quorum.votes.length > 0 ? (
                <div className="space-y-2">
                  {quorum.votes.map((vote) => (
                    <div key={vote.id} className="flex items-center justify-between p-3 bg-gray-50 rounded-lg">
                      <div className="flex items-center gap-3">
                        <div className="w-8 h-8 rounded-full bg-primary-100 flex items-center justify-center text-primary-600 font-medium">
                          V{vote.verifier_id}
                        </div>
                        <div>
                          <p className="font-medium text-gray-900">Verifier {vote.verifier_id}</p>
                          <p className="text-sm text-gray-500">Confidence: {(vote.confidence * 100).toFixed(1)}%</p>
                        </div>
                      </div>
                      <div className="flex items-center gap-3">
                        <StatusBadge status={vote.decision} size="md" />
                        {vote.reasoning && (
                          <span className="text-sm text-gray-500 max-w-md">{vote.reasoning}</span>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              ) : (
                <p className="text-gray-500 text-center py-4">No individual votes recorded</p>
              )}
            </div>
          </div>
        );

      case 'saga':
        if (!saga) {
          return <p className="text-gray-500 text-center py-8">No saga execution found</p>;
        }
        return (
          <div className="space-y-4">
            <div className="card p-4">
              <div className="flex items-center justify-between">
                <div>
                  <h4 className="font-semibold text-gray-900">Saga Execution</h4>
                  <p className="text-sm text-gray-500">ID: <span className="font-mono text-xs">{saga.id}</span></p>
                </div>
                <div className="flex items-center gap-4">
                  <StatusBadge status={saga.current_state} size="md" />
                  {saga.is_terminal && (
                    <span className="badge-success">Terminal</span>
                  )}
                </div>
              </div>
              <div className="mt-4 grid grid-cols-1 md:grid-cols-4 gap-4">
                <div className="bg-gray-50 p-3 rounded-lg text-center">
                  <p className="text-2xl font-bold text-gray-900">{saga.total_steps}</p>
                  <p className="text-sm text-gray-500">Total Steps</p>
                </div>
                <div className="bg-gray-50 p-3 rounded-lg text-center">
                  <p className="text-2xl font-bold text-success-600">{saga.completed_steps}</p>
                  <p className="text-sm text-gray-500">Completed</p>
                </div>
                <div className="bg-gray-50 p-3 rounded-lg text-center">
                  <p className="text-2xl font-bold text-danger-600">{saga.failed_steps}</p>
                  <p className="text-sm text-gray-500">Failed</p>
                </div>
                <div className="bg-gray-50 p-3 rounded-lg text-center">
                  <p className="text-2xl font-bold text-warning-600">{saga.compensation_steps}</p>
                  <p className="text-sm text-gray-500">Compensations</p>
                </div>
              </div>
              {saga.terminal_reason && (
                <div className="mt-4 p-3 bg-gray-50 rounded-lg">
                  <p className="text-sm text-gray-500">Terminal Reason: {saga.terminal_reason}</p>
                </div>
              )}
            </div>

            <div className="card p-4">
              <h4 className="font-semibold text-gray-900 mb-2">Step Timeline</h4>
              {saga.steps && saga.steps.length > 0 ? (
                <div className="space-y-3">
                  {saga.steps.map((step) => (
                    <div key={step.id} className="flex items-center gap-4 p-3 bg-gray-50 rounded-lg">
                      <div className="w-8 h-8 rounded-full bg-primary-100 flex items-center justify-center text-primary-600 font-medium flex-shrink-0">
                        {step.step_number}
                      </div>
                      <div className="flex-1 min-w-0">
                        <p className="font-medium text-gray-900 capitalize">{step.step_type.replace(/_/g, ' ')}</p>
                        <p className="text-sm text-gray-500">
                          {step.started_at && format(new Date(step.started_at), 'HH:mm:ss')}
                          {step.completed_at && ` → ${format(new Date(step.completed_at), 'HH:mm:ss')}`}
                        </p>
                      </div>
                      <StatusBadge status={step.status} size="sm" />
                      {step.error && (
                        <span className="text-sm text-danger-600 max-w-md">{step.error}</span>
                      )}
                    </div>
                  ))}
                </div>
              ) : (
                <p className="text-gray-500 text-center py-4">No steps executed yet</p>
              )}
            </div>
          </div>
        );

      case 'outcome':
        if (!outcome) {
          return <p className="text-gray-500 text-center py-8">No outcome found</p>;
        }
        return (
          <div className="space-y-4">
            <div className="card p-4">
              <div className="flex items-center justify-between">
                <div>
                  <h4 className="font-semibold text-gray-900">Recovery Outcome</h4>
                  <p className="text-sm text-gray-500">ID: <span className="font-mono text-xs">{outcome.id}</span></p>
                </div>
                <StatusBadge status={outcome.status} size="lg" />
              </div>
              <div className="mt-4 grid grid-cols-1 md:grid-cols-3 gap-4">
                <div className="bg-gray-50 p-3 rounded-lg">
                  <p className="text-sm text-gray-500">Recovered Amount</p>
                  <p className="font-bold text-success-600 text-xl">{formatCurrency(outcome.recovered_amount)}</p>
                </div>
                <div className="bg-gray-50 p-3 rounded-lg">
                  <p className="text-sm text-gray-500">Recovery Probability Used</p>
                  <p className="font-medium">{outcome.recovery_probability_used ? `${(outcome.recovery_probability_used * 100).toFixed(1)}%` : '—'}</p>
                </div>
                <div className="bg-gray-50 p-3 rounded-lg">
                  <p className="text-sm text-gray-500">Simulation Seed</p>
                  <p className="font-mono text-xs">{outcome.simulation_seed || '—'}</p>
                </div>
              </div>
              {outcome.final_failure_reason && (
                <div className="mt-4 p-3 bg-danger-50 rounded-lg text-danger-600 text-sm">
                  Failure Reason: {outcome.final_failure_reason}
                </div>
              )}
            </div>

            {outcome.simulation_details && (
              <details className="card p-4">
                <summary className="font-semibold text-gray-900 cursor-pointer">Simulation Details</summary>
                <pre className="mt-2 p-3 bg-gray-100 rounded text-xs overflow-x-auto font-mono">
                  {JSON.stringify(outcome.simulation_details, null, 2)}
                </pre>
              </details>
            )}

            {outcome.attempts_made && outcome.attempts_made.length > 0 && (
              <div className="card p-4">
                <h4 className="font-semibold text-gray-900 mb-2">Attempts Made</h4>
                <ul className="space-y-2">
                  {outcome.attempts_made.map((attempt, i) => (
                    <li key={i} className="text-sm text-gray-700 p-2 bg-gray-50 rounded">
                      {JSON.stringify(attempt)}
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        );

      case 'audit':
        return (
          <div className="space-y-4">
            <div className="flex items-center justify-between">
              <h4 className="font-semibold text-gray-900">Audit Trail ({events.length} events)</h4>
              <button
                onClick={() => navigator.clipboard.writeText(JSON.stringify(events, null, 2))}
                className="btn-secondary text-sm"
              >
                Copy JSON
              </button>
            </div>
            {events.length === 0 ? (
              <p className="text-gray-500 text-center py-8">No audit events found</p>
            ) : (
              <div className="space-y-2 max-h-96 overflow-y-auto scrollbar-thin">
                {events.map((event) => (
                  <div key={event.id} className="p-3 bg-gray-50 rounded-lg border border-gray-100">
                    <div className="flex items-start justify-between gap-4">
                      <div className="flex items-center gap-3">
                        <div className="w-8 h-8 bg-primary-100 rounded flex items-center justify-center">
                          <Zap className="w-4 h-4 text-primary-600" />
                        </div>
                        <div>
                          <p className="font-medium text-gray-900">{event.event_type}</p>
                          <p className="text-sm text-gray-500">
                            Actor: {event.actor} • {format(new Date(event.timestamp), 'MMM dd, HH:mm:ss.SSS')}
                          </p>
                        </div>
                      </div>
                      <div className="flex items-center gap-2 text-xs text-gray-500 font-mono">
                        {event.correlation_id && (
                          <span className="bg-gray-200 px-2 py-0.5 rounded">{event.correlation_id.slice(0, 8)}...</span>
                        )}
                      </div>
                    </div>
                    {event.payload && (
                      <details className="mt-2">
                        <summary className="text-sm text-gray-500 cursor-pointer">Payload</summary>
                        <pre className="mt-1 p-2 bg-gray-100 rounded text-xs overflow-x-auto font-mono max-h-40 overflow-y-auto">
                          {JSON.stringify(event.payload, null, 2)}
                        </pre>
                      </details>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
        );

      default:
        return null;
    }
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-4">
          <Link to="/cases" className="btn-secondary">
            <ArrowLeft className="w-4 h-4 mr-2" />
            Back
          </Link>
          <div>
            <h1 className="text-2xl font-bold text-gray-900">
              {caseData.transaction_id}
            </h1>
            <div className="flex items-center gap-3 mt-1">
              <StatusBadge status={caseData.status} size="md" />
              <span className="text-sm text-gray-500 font-mono">{caseData.id}</span>
            </div>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <button onClick={fetchData} disabled={loading} className="btn-secondary">
            <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
          </button>
        </div>
      </div>

      {/* Section Navigation */}
      <div className="card">
        <div className="border-b border-gray-100 overflow-x-auto">
          <nav className="flex gap-1 px-4" aria-label="Case sections">
            {SECTIONS.map((section) => (
              <button
                key={section.id}
                onClick={() => setActiveSection(section.id)}
                className={`flex items-center gap-2 px-4 py-3 text-sm font-medium border-b-2 transition-colors whitespace-nowrap ${
                  activeSection === section.id
                    ? 'border-primary-500 text-primary-600'
                    : 'border-transparent text-gray-500 hover:text-gray-700 hover:bg-gray-50'
                }`}
              >
                <section.icon className="w-4 h-4" />
                {section.label}
              </button>
            ))}
          </nav>
        </div>

        {/* Section Content */}
        <div className="p-6">
          {SECTIONS.find(s => s.id === activeSection) && renderSection(SECTIONS.find(s => s.id === activeSection))}
        </div>
      </div>
    </div>
  );
}