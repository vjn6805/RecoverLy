/**
 * @typedef {Object} StatusBadgeProps
 * @property {string} status
 * @property {'sm'|'md'|'lg'} [size]
 */

const statusConfig = {
  // Case statuses
  ingested: { label: 'Ingested', className: 'badge-gray' },
  created: { label: 'Created', className: 'badge-gray' },
  diagnosing: { label: 'Diagnosing', className: 'badge-info' },
  diagnosed: { label: 'Diagnosed', className: 'badge-info' },
  needs_review: { label: 'Needs Review', className: 'badge-warning' },
  policy_approved: { label: 'Policy Approved', className: 'badge-success' },
  quorum_pending: { label: 'Quorum Pending', className: 'badge-warning' },
  quorum_approved: { label: 'Quorum Approved', className: 'badge-success' },
  quorum_rejected: { label: 'Quorum Rejected', className: 'badge-danger' },
  executing: { label: 'Executing', className: 'badge-info' },
  waiting_retry: { label: 'Waiting Retry', className: 'badge-warning' },
  contacting_customer: { label: 'Contacting Customer', className: 'badge-info' },
  completed: { label: 'Completed', className: 'badge-success' },
  stopped: { label: 'Stopped', className: 'badge-danger' },
  escalated: { label: 'Escalated', className: 'badge-danger' },
  failed: { label: 'Failed', className: 'badge-danger' },

  // Convergence statuses
  agreed: { label: 'Agreed', className: 'badge-success' },
  partial_agreement: { label: 'Partial Agreement', className: 'badge-info' },
  disagreed: { label: 'Disagreed', className: 'badge-warning' },
  insufficient_confidence: { label: 'Insufficient Confidence', className: 'badge-warning' },
  agent_error: { label: 'Agent Error', className: 'badge-danger' },

  // Policy statuses (approved, rejected, stopped, escalated already defined above)
  // Quorum results (approved, rejected already defined above)
  pending: { label: 'Pending', className: 'badge-warning' },

  // Outcome statuses (recovered, failed, stopped, escalated already defined above)
};

const sizeClasses = {
  sm: 'px-2 py-0.5 text-xs',
  md: 'px-2.5 py-0.5 text-xs',
  lg: 'px-3 py-1 text-sm',
};

/**
 * @param {StatusBadgeProps} props
 */
export function StatusBadge({ status, size = 'md' }) {
  const config = statusConfig[status.toLowerCase()] || { label: status, className: 'badge-gray' };
  return (
    <span className={`inline-flex items-center ${sizeClasses[size]} rounded-full font-medium ${config.className}`}>
      {config.label}
    </span>
  );
}