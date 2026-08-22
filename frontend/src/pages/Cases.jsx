import { useState, useEffect, useCallback } from 'react';
import { Link } from 'react-router-dom';
import { Search, Filter, ChevronDown, RefreshCw, ArrowUpDown } from 'lucide-react';
import { format } from 'date-fns';
import { casesApi } from '../api';
import { StatusBadge } from '../components/common';

const STATUS_OPTIONS = [
  'ingested', 'created', 'diagnosing', 'diagnosed', 'needs_review',
  'policy_approved', 'quorum_pending', 'quorum_approved', 'quorum_rejected',
  'executing', 'waiting_retry', 'contacting_customer', 'completed', 'stopped', 'escalated', 'failed'
];

const CASE_TYPE_OPTIONS = ['payment_failure', 'overdue_receivable', 'chargeback', 'refund_request'];
const FAILURE_CODE_OPTIONS = [
  'insufficient_funds', 'issuer_down', 'risk_block', 'user_abandoned',
  'overdue_receivable', 'card_expired', 'invalid_card', 'do_not_honor',
  'processing_error', 'network_timeout', 'fraud_suspected', 'limit_exceeded',
  'invalid_merchant', 'currency_mismatch', 'unknown'
];

export function Cases() {
  const [cases, setCases] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [pagination, setPagination] = useState({ skip: 0, limit: 20, total: 0 });
  const [filters, setFilters] = useState({
    status: '',
    case_type: '',
    failure_code: '',
    search: '',
  });
  const [sortConfig, setSortConfig] = useState({ key: 'created_at', direction: 'desc' });

  const fetchCases = useCallback(async () => {
    try {
      setLoading(true);
      setError(null);
      const data = await casesApi.list({
        skip: pagination.skip,
        limit: pagination.limit,
        status: filters.status || undefined,
        case_type: filters.case_type || undefined,
        failure_code: filters.failure_code || undefined,
      });
      setCases(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load cases');
    } finally {
      setLoading(false);
    }
  }, [pagination.skip, pagination.limit, filters]);

  useEffect(() => {
    fetchCases();
  }, [fetchCases]);

  const handleSort = (key) => {
    setSortConfig((prev) => ({
      key,
      direction: prev.key === key && prev.direction === 'asc' ? 'desc' : 'asc',
    }));
  };

  const sortedCases = [...cases].sort((a, b) => {
    if (a[sortConfig.key] < b[sortConfig.key]) return sortConfig.direction === 'asc' ? -1 : 1;
    if (a[sortConfig.key] > b[sortConfig.key]) return sortConfig.direction === 'asc' ? 1 : -1;
    return 0;
  });

  const handleFilterChange = (key, value) => {
    setFilters((prev) => ({ ...prev, [key]: value }));
    setPagination((prev) => ({ ...prev, skip: 0 }));
  };

  const handleSearch = (e) => {
    e.preventDefault();
    setPagination((prev) => ({ ...prev, skip: 0 }));
  };

  const formatCurrency = (amount) => `₹${amount.toLocaleString()}`;

  return (
    <div className="space-y-6">
      {/* Page Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Cases</h1>
          <p className="text-gray-500 mt-1">Manage and investigate payment failure cases</p>
        </div>
      </div>

      {/* Filters */}
      <div className="card">
        <div className="card-body">
          <form onSubmit={handleSearch} className="space-y-4">
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
              {/* Search */}
              <div className="relative">
                <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-5 h-5 text-gray-400" />
                <input
                  type="text"
                  placeholder="Search transaction ID..."
                  value={filters.search}
                  onChange={(e) => handleFilterChange('search', e.target.value)}
                  className="input pl-10"
                />
              </div>

              {/* Status Filter */}
              <select
                value={filters.status}
                onChange={(e) => handleFilterChange('status', e.target.value)}
                className="input"
              >
                <option value="">All Statuses</option>
                {STATUS_OPTIONS.map((status) => (
                  <option key={status} value={status}>
                    {status.replace(/_/g, ' ')}
                  </option>
                ))}
              </select>

              {/* Case Type Filter */}
              <select
                value={filters.case_type}
                onChange={(e) => handleFilterChange('case_type', e.target.value)}
                className="input"
              >
                <option value="">All Case Types</option>
                {CASE_TYPE_OPTIONS.map((type) => (
                  <option key={type} value={type}>
                    {type.replace(/_/g, ' ')}
                  </option>
                ))}
              </select>

              {/* Failure Code Filter */}
              <select
                value={filters.failure_code}
                onChange={(e) => handleFilterChange('failure_code', e.target.value)}
                className="input"
              >
                <option value="">All Failure Codes</option>
                {FAILURE_CODE_OPTIONS.map((code) => (
                  <option key={code} value={code}>
                    {code.replace(/_/g, ' ')}
                  </option>
                ))}
              </select>

              {/* Actions */}
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => setFilters({ status: '', case_type: '', failure_code: '', search: '' })}
                  className="btn-secondary text-sm"
                >
                  <Filter className="w-4 h-4 mr-1" />
                  Clear
                </button>
                <button type="button" onClick={fetchCases} className="btn-secondary" disabled={loading}>
                  <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
                </button>
              </div>
            </div>
          </form>
        </div>
      </div>

      {/* Cases Table */}
      <div className="card">
        {loading && cases.length === 0 ? (
          <div className="p-8 text-center">
            <RefreshCw className="w-8 h-8 text-primary-500 animate-spin mx-auto mb-4" />
            <p className="text-gray-500">Loading cases...</p>
          </div>
        ) : error ? (
          <div className="p-8 text-center text-danger-500">
            <p>Failed to load cases: {error}</p>
            <button onClick={fetchCases} className="btn-primary mt-2">Retry</button>
          </div>
        ) : cases.length === 0 ? (
          <div className="p-8 text-center text-gray-500">
            <p>No cases found matching your criteria</p>
          </div>
        ) : (
          <>
            <div className="card-header flex items-center justify-between border-b border-gray-100">
              <h3 className="font-semibold text-gray-900">
                Cases ({pagination.total || cases.length})
              </h3>
            </div>
            <div className="table-container">
              <table className="table">
                <thead>
                  <tr>
                    {[
                      { key: 'transaction_id', label: 'Transaction ID' },
                      { key: 'merchant_id', label: 'Merchant' },
                      { key: 'customer_id', label: 'Customer' },
                      { key: 'amount', label: 'Amount' },
                      { key: 'currency', label: 'Currency' },
                      { key: 'payment_method', label: 'Method' },
                      { key: 'failure_code', label: 'Failure Code' },
                      { key: 'case_type', label: 'Type' },
                      { key: 'status', label: 'Status' },
                      { key: 'created_at', label: 'Created' },
                    ].map((col) => (
                      <th
                        key={col.key}
                        className="cursor-pointer select-none hover:bg-gray-100"
                        onClick={() => handleSort(col.key)}
                      >
                        <div className="flex items-center gap-1">
                          {col.label}
                          {sortConfig.key === col.key && (
                            <ArrowUpDown className="w-4 h-4 text-gray-400" />
                          )}
                        </div>
                      </th>
                    ))}
                    <th className="w-12">Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {sortedCases.map((caseItem) => (
                    <tr key={caseItem.id}>
                      <td>
                        <Link
                          to={`/cases/${caseItem.id}`}
                          className="font-mono text-primary-600 hover:underline font-medium"
                        >
                          {caseItem.transaction_id}
                        </Link>
                      </td>
                      <td className="font-mono text-sm">{caseItem.merchant_id}</td>
                      <td className="font-mono text-sm">{caseItem.customer_id}</td>
                      <td className="font-mono font-medium">{formatCurrency(caseItem.amount)}</td>
                      <td>{caseItem.currency}</td>
                      <td className="text-sm">{caseItem.payment_method}</td>
                      <td>
                        <span className="font-mono text-xs bg-gray-100 px-2 py-0.5 rounded">
                          {caseItem.failure_code}
                        </span>
                      </td>
                      <td className="text-sm">{caseItem.case_type.replace(/_/g, ' ')}</td>
                      <td><StatusBadge status={caseItem.status} size="sm" /></td>
                      <td className="text-sm text-gray-500">
                        {format(new Date(caseItem.created_at), 'MMM dd, HH:mm')}
                      </td>
                      <td>
                        <Link
                          to={`/cases/${caseItem.id}`}
                          className="text-primary-600 hover:text-primary-700 text-sm font-medium"
                        >
                          View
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
                Showing {pagination.skip + 1} to {Math.min(pagination.skip + pagination.limit, pagination.total)} of {pagination.total}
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
                  disabled={pagination.skip + pagination.limit >= (pagination.total || 0) || loading}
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