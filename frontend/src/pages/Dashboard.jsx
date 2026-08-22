import { useState, useEffect, useCallback } from 'react';
import { Link } from 'react-router-dom';
import { RefreshCw, TrendingUp, DollarSign, Target, CheckCircle, AlertTriangle, ExternalLink } from 'lucide-react';
import { format, subDays } from 'date-fns';
import { dashboardApi, metricsApi } from '../api';
import { KPICard, BarChartComponent, LineChartComponent, PieChartComponent, StatusBadge } from '../components/common';

export function Dashboard() {
  const [overview, setOverview] = useState(null);
  const [metrics, setMetrics] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [lastRefreshed, setLastRefreshed] = useState(null);

  const fetchData = useCallback(async () => {
    try {
      setLoading(true);
      setError(null);
      const [overviewData, metricsData] = await Promise.all([
        dashboardApi.getOverview(),
        metricsApi.getDashboard(),
      ]);
      setOverview(overviewData);
      setMetrics(metricsData);
      setLastRefreshed(new Date());
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load dashboard data');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchData();
    const handleRefresh = () => fetchData();
    window.addEventListener('dashboard:refresh', handleRefresh);
    return () => window.removeEventListener('dashboard:refresh', handleRefresh);
  }, [fetchData]);

  if (loading && !overview) {
    return (
      <div className="space-y-6">
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6 gap-4">
          {[...Array(6)].map((_, i) => (
            <div key={i} className="kpi-card animate-pulse">
              <div className="h-4 bg-gray-200 rounded w-3/4 mb-4"></div>
              <div className="h-8 bg-gray-200 rounded w-1/2"></div>
            </div>
          ))}
        </div>
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 mt-6">
          <div className="card animate-pulse h-96"></div>
          <div className="card animate-pulse h-96"></div>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="card p-8 text-center">
        <AlertTriangle className="w-12 h-12 text-danger-500 mx-auto mb-4" />
        <h2 className="text-xl font-semibold text-gray-900 mb-2">Failed to load dashboard</h2>
        <p className="text-gray-500 mb-4">{error}</p>
        <button onClick={fetchData} className="btn-primary">
          <RefreshCw className="w-4 h-4 mr-2" />
          Retry
        </button>
      </div>
    );
  }

  const kpi = overview?.kpi || {};
  const breakdowns = metrics?.breakdowns || {};
  const recentActivity = overview?.recent_activity || [];
  const caseFeed = overview?.case_feed || [];

  // Prepare chart data
  const recoveryByDiagnosis = breakdowns.recovery_by_diagnosis
    ? Object.entries(breakdowns.recovery_by_diagnosis).map(([name, data]) => ({
        name: name.replace(/_/g, ' '),
        recovered: data.recovered || 0,
        count: data.count || 0,
        rate: data.rate || 0,
      }))
    : [];

  const failureDistribution = breakdowns.failure_distribution
    ? Object.entries(breakdowns.failure_distribution).map(([name, count]) => ({
        name: name.replace(/_/g, ' '),
        count: count,
      }))
    : [];

  const aiAgreement = breakdowns.ai_agreement_distribution
    ? Object.entries(breakdowns.ai_agreement_distribution).map(([name, count]) => ({
        name: name.replace(/_/g, ' '),
        count: count,
      }))
    : [];

  const outcomeDistribution = breakdowns.outcome_distribution
    ? Object.entries(breakdowns.outcome_distribution).map(([name, count]) => ({
        name: name.replace(/_/g, ' '),
        count: count,
      }))
    : [];

  // Generate timeline data for recovered revenue over time (mock for now)
  const timelineData = Array.from({ length: 30 }, (_, i) => {
    const date = subDays(new Date(), 29 - i);
    return {
      date: format(date, 'MMM dd'),
      recovered: Math.random() * 50000,
    };
  });

  return (
    <div className="space-y-6">
      {/* Page Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Dashboard</h1>
          <p className="text-gray-500 mt-1">Payment recovery operations overview</p>
        </div>
        <div className="flex items-center gap-3">
          <span className="text-sm text-gray-500 hidden sm:block">
            Last updated: {lastRefreshed ? format(lastRefreshed, 'HH:mm:ss') : '—'}
          </span>
        </div>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6 gap-4">
        <KPICard
          title="Total Failed Payments"
          value={kpi.total_failed_payments || 0}
          icon={<Target className="w-6 h-6" />}
          iconBg="bg-primary-100"
          iconColor="text-primary-600"
          format="number"
        />
        <KPICard
          title="₹ Recovered"
          value={kpi.total_recovered || 0}
          icon={<DollarSign className="w-6 h-6" />}
          iconBg="bg-success-100"
          iconColor="text-success-600"
          format="currency"
        />
        <KPICard
          title="Recovery Rate"
          value={kpi.recovery_rate || 0}
          icon={<TrendingUp className="w-6 h-6" />}
          iconBg="bg-success-100"
          iconColor="text-success-600"
          format="percentage"
        />
        <KPICard
          title="Diagnosis Accuracy"
          value={kpi.diagnosis_accuracy || 0}
          icon={<Target className="w-6 h-6" />}
          iconBg="bg-purple-100"
          iconColor="text-purple-600"
          format="percentage"
        />
        <KPICard
          title="Auto-Resolved"
          value={kpi.auto_resolved || 0}
          icon={<CheckCircle className="w-6 h-6" />}
          iconBg="bg-success-100"
          iconColor="text-success-600"
          format="number"
        />
        <KPICard
          title="Human Escalations"
          value={kpi.human_escalations || 0}
          icon={<AlertTriangle className="w-6 h-6" />}
          iconBg="bg-warning-100"
          iconColor="text-warning-600"
          format="number"
        />
      </div>

      {/* Charts Row 1 */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <BarChartComponent
          title="Recovery by Diagnosis"
          data={recoveryByDiagnosis}
          dataKey="recovered"
          nameKey="name"
          height={350}
          formatValue={(v) => `₹${v.toLocaleString()}`}
        />
        <BarChartComponent
          title="Failure Distribution"
          data={failureDistribution}
          dataKey="count"
          nameKey="name"
          height={350}
          colors={['#ef4444', '#f59e0b', '#0ea5e9', '#22c55e', '#8b5cf6', '#ec4899']}
        />
      </div>

      {/* Charts Row 2 */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <LineChartComponent
          title="Recovered Revenue Over Time (30 days)"
          data={timelineData}
          xKey="date"
          lines={[{ dataKey: 'recovered', name: 'Recovered (₹)', color: '#0ea5e9' }]}
          height={350}
          formatValue={(v) => `₹${v.toLocaleString()}`}
        />
        <div className="grid grid-cols-1 gap-4">
          <PieChartComponent
            title="AI Agreement Distribution"
            data={aiAgreement}
            dataKey="count"
            nameKey="name"
            height={300}
            innerRadius={50}
          />
          <PieChartComponent
            title="Outcome Distribution"
            data={outcomeDistribution}
            dataKey="count"
            nameKey="name"
            height={300}
            innerRadius={50}
          />
        </div>
      </div>

      {/* Recent Activity & Case Feed */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Recent Activity */}
        <div className="card">
          <div className="card-header flex items-center justify-between">
            <h3 className="font-semibold text-gray-900">Live Activity Feed</h3>
          </div>
          <div className="card-body p-0 max-h-96 overflow-y-auto scrollbar-thin">
            {recentActivity.length === 0 ? (
              <div className="p-8 text-center text-gray-500">No recent activity</div>
            ) : (
              <ul className="divide-y divide-gray-100">
                {recentActivity.slice(0, 20).map((activity) => (
                  <li key={activity.id} className="px-6 py-4 hover:bg-gray-50 transition-colors">
                    <div className="flex items-start gap-3">
                      <div className="w-2 h-2 mt-2 bg-primary-500 rounded-full flex-shrink-0" />
                      <div className="flex-1 min-w-0">
                        <p className="text-sm font-medium text-gray-900">{activity.summary}</p>
                        <p className="text-xs text-gray-500 mt-0.5">
                          {activity.transaction_id} • {format(new Date(activity.timestamp), 'MMM dd, HH:mm:ss')}
                        </p>
                      </div>
                      <StatusBadge status={activity.event_type} size="sm" />
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>

        {/* Case Feed */}
        <div className="card">
          <div className="card-header flex items-center justify-between">
            <h3 className="font-semibold text-gray-900">Recent Cases</h3>
            <Link to="/cases" className="text-sm text-primary-600 hover:text-primary-700 font-medium">
              View all <ExternalLink className="w-3.5 h-3.5 inline-block ml-1" />
            </Link>
          </div>
          <div className="card-body p-0">
            {caseFeed.length === 0 ? (
              <div className="p-8 text-center text-gray-500">No cases found</div>
            ) : (
              <div className="table-container">
                <table className="table">
                  <thead>
                    <tr>
                      <th>Transaction</th>
                      <th>Amount</th>
                      <th>Failure</th>
                      <th>Diagnosis</th>
                      <th>Status</th>
                      <th>Recovered</th>
                    </tr>
                  </thead>
                  <tbody>
                    {caseFeed.slice(0, 10).map((caseItem) => (
                      <tr key={caseItem.case_id}>
                        <td>
                          <Link to={`/cases/${caseItem.case_id}`} className="font-mono text-primary-600 hover:underline">
                            {caseItem.transaction_id}
                          </Link>
                        </td>
                        <td className="font-mono">₹{caseItem.amount.toLocaleString()}</td>
                        <td>
                          <span className="font-mono text-xs bg-gray-100 px-2 py-0.5 rounded">
                            {caseItem.failure_code}
                          </span>
                        </td>
                        <td>{caseItem.diagnosis ? caseItem.diagnosis.replace(/_/g, ' ') : '—'}</td>
                        <td><StatusBadge status={caseItem.status} size="sm" /></td>
                        <td className="font-mono font-medium text-success-600">
                          ₹{caseItem.recovered_amount.toLocaleString()}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}