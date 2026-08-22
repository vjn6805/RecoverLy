import { useState, useEffect, useCallback } from 'react';
import { Link } from 'react-router-dom';
import { AlertTriangle, RefreshCw, Filter, ChevronDown, ExternalLink, AlertCircle, HelpCircle, XCircle, Users, Shield, GitBranch } from 'lucide-react';
import { format } from 'date-fns';
import { dashboardApi } from '../api';
import { StatusBadge } from '../components/common';

const REVIEW_REASONS = [
  { value: '', label: 'All Reasons' },
  { value: 'disagreement', label: 'Agent Disagreement', icon: Users },
  { value: 'low_confidence', label: 'Low Confidence', icon: HelpCircle },
  { value: 'agent_error', label: 'Agent Error', icon: AlertCircle },
  { value: 'quorum_failure', label: 'Quorum Failure', icon: GitBranch },
  { value: 'policy_restriction', label: 'Policy Restriction', icon: Shield },
  { value: 'controller_review', label: 'Controller Review', icon: AlertTriangle },
];

export function HumanReview() {
  const [queue, setQueue] = useState({ items: [], total: 0 });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [pagination, setPagination] = useState({ skip: 0, limit: 20 });
  const [filterReason, setFilterReason] = useState('');

  const fetchQueue = useCallback(async () => {
    try {
      setLoading(true);
      setError(null);
      const data = await dashboardApi.getHumanReviewQueue(pagination.skip, pagination.limit);
      setQueue(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load review queue');
    } finally {
      setLoading(false);
    }
  }, [pagination.skip, pagination.limit]);

  useEffect(() => {
    fetchQueue();
  }, [fetchQueue]);

  const filteredItems = queue.items.filter((item) => {
    if (!filterReason) return true;
    const reason = item.review_reason.toLowerCase();
    if (filterReason === 'disagreement') return reason.includes('disagree') || reason.includes('disagreed');
    if (filterReason === 'low_confidence') return reason.includes('confidence') || reason.includes('insufficient');
    if (filterReason === 'agent_error') return reason.includes('error') || reason.includes('malformed');
    if (filterReason === 'quorum_failure') return reason.includes('quorum') || reason.includes('split');
    if (filterReason === 'policy_restriction') return reason.includes('policy') || reason.includes('stopping') || reason.includes('limit');
    if (filterReason === 'controller_review') return reason.includes('controller') || reason.includes('review');
    return true;
  });

  const getReasonIcon = (reason) => {
    const r = reason.toLowerCase();
    if (r.includes('disagree')) return <Users className="w-4 h-4" />;
    if (r.includes('confidence') || r.includes('insufficient')) return <HelpCircle className="w-4 h-4" />;
    if (r.includes('error') || r.includes('malformed')) return <AlertCircle className="w-4 h-4" />;
    if (r.includes('quorum') || r.includes('split')) return <GitBranch className="w-4 h-4" />;
    if (r.includes('policy') || r.includes('stopping') || r.includes('limit')) return <Shield className="w-4 h-4" />;
    return <AlertTriangle className="w-4 h-4" />;
  };

  const getReasonBadge = (reason) => {
    const r = reason.toLowerCase();
    if (r.includes('disagree')) return <StatusBadge status="partial_agreement" size="sm" />;
    if (r.includes('confidence') || r.includes('insufficient')) return <StatusBadge status="insufficient_confidence" size="sm" />;
    if (r.includes('error') || r.includes('malformed')) return <StatusBadge status="agent_error" size="sm" />;
    if (r.includes('quorum') || r.includes('split') || r.includes('reject')) return <StatusBadge status="quorum_rejected" size="sm" />;
    if (r.includes('policy') || r.includes('stopping') || r.includes('limit')) return <StatusBadge status="stopped" size="sm" />;
    return <StatusBadge status="needs_review" size="sm" />;
  };

  return (
    <div className="space-y-6">
      {/* Page Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-gray-900 flex items-center gap-2">
            <AlertTriangle className="w-6 h-6 text-warning-500" />
            Human Review Queue
          </h1>
          <p className="text-gray-500 mt-1">Cases requiring human intervention ({queue.total} total)</p>
        </div>
        <div className="flex items-center gap-2">
          <button onClick={fetchQueue} disabled={loading} className="btn-secondary">
            <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
          </button>
        </div>
      </div>

      {/* Filters */}
      <div className="card">
        <div className="card-body">
          <div className="flex flex-wrap items-center gap-4">
            <label className="flex items-center gap-2 text-sm font-medium text-gray-700">
              <Filter className="w-4 h-4" />
              Filter by reason:
            </label>
            <select
              value={filterReason}
              onChange={(e) => setFilterReason(e.target.value)}
              className="input w-auto"
            >
              {REVIEW_REASONS.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </select>
            <span className="text-sm text-gray-500">
              Showing {filteredItems.length} of {queue.items.length} cases
            </span>
          </div>
        </div>
      </div>

      {/* Review Queue Table */}
      <div className="card">
        {loading && queue.items.length === 0 ? (
          <div className="p-8 text-center">
            <RefreshCw className="w-8 h-8 text-primary-500 animate-spin mx-auto mb-4" />
            <p className="text-gray-500">Loading review queue...</p>
          </div>
        ) : error ? (
          <div className="p-8 text-center text-danger-500">
            <p>Failed to load review queue: {error}</p>
            <button onClick={fetchQueue} className="btn-primary mt-2">Retry</button>
          </div>
        ) : filteredItems.length === 0 ? (
          <div className="p-8 text-center text-gray-500">
            <AlertTriangle className="w-12 h-12 text-gray-300 mx-auto mb-4" />
            <p className="text-lg font-medium">No cases in review queue</p>
            <p className="mt-1">All cases are processing normally</p>
          </div>
        ) : (
          <>
            <div className="table-container">
              <table className="table">
                <thead>
                  <tr>
                    <th>Transaction</th>
                    <th>Amount</th>
                    <th>Failure Code</th>
                    <th>Type</th>
                    <th>Status</th>
                    <th>Review Reason</th>
                    <th>Diagnosis</th>
                    <th>Convergence</th>
                    <th>Quorum</th>
                    <th>Updated</th>
                    <th className="w-16">Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {filteredItems.map((item) => (
                    <tr key={item.case_id}>
                      <td>
                        <Link
                          to={`/cases/${item.case_id}`}
                          className="font-mono text-primary-600 hover:underline font-medium"
                        >
                          {item.transaction_id}
                        </Link>
                      </td>
                      <td className="font-mono">₹{item.amount.toLocaleString()}</td>
                      <td>
                        <span className="font-mono text-xs bg-gray-100 px-2 py-0.5 rounded">
                          {item.failure_code}
                        </span>
                      </td>
                      <td className="text-sm">{item.case_type.replace(/_/g, ' ')}</td>
                      <td><StatusBadge status={item.status} size="sm" /></td>
                      <td>
                        <div className="flex items-center gap-2">
                          {getReasonIcon(item.review_reason)}
                          <span className="text-sm text-gray-700 max-w-xs truncate">{item.review_reason}</span>
                          {getReasonBadge(item.review_reason)}
                        </div>
                      </td>
                      <td className="text-sm">{item.diagnosis ? item.diagnosis.replace(/_/g, ' ') : '—'}</td>
                      <td>
                        {item.convergence_status ? (
                          <StatusBadge status={item.convergence_status} size="sm" />
                        ) : (
                          <span className="text-gray-400 text-sm">—</span>
                        )}
                      </td>
                      <td>
                        {item.quorum_result ? (
                          <StatusBadge status={item.quorum_result} size="sm" />
                        ) : (
                          <span className="text-gray-400 text-sm">—</span>
                        )}
                      </td>
                      <td className="text-sm text-gray-500">
                        {format(new Date(item.updated_at), 'MMM dd, HH:mm')}
                      </td>
                      <td>
                        <Link
                          to={`/cases/${item.case_id}`}
                          className="btn-primary text-xs px-3 py-1"
                        >
                          Investigate
                          <ExternalLink className="w-3 h-3 ml-1" />
                        </Link>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {/* Pagination */}
            <div className="card-footer flex items-center justify-between">
              <div className="text-sm text-gray-500">
                Showing {pagination.skip + 1} to {Math.min(pagination.skip + pagination.limit, queue.total)} of {queue.total}
              </div>
              <div className="flex items-center gap-2">
                <button
                  className="btn-secondary text-sm"
                  onClick={() => setPagination((prev) => ({ ...prev, skip: Math.max(0, prev.skip - prev.limit) }))}
                  disabled={pagination.skip === 0 || loading}
                >
                  Previous
                </button>
                <button
                  className="btn-secondary text-sm"
                  onClick={() => setPagination((prev) => ({ ...prev, skip: prev.skip + prev.limit }))}
                  disabled={pagination.skip + pagination.limit >= queue.total || loading}
                >
                  Next
                </button>
              </div>
            </div>
          </>
        )}
      </div>
    </div>
  );
}