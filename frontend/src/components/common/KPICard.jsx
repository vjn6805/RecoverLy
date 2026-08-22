import { TrendingUp, TrendingDown, Minus } from 'lucide-react';

/**
 * @typedef {Object} KPICardProps
 * @property {string} title
 * @property {string|number} value
 * @property {number} [change]
 * @property {string} [changeLabel]
 * @property {React.ReactNode} [icon]
 * @property {string} [iconBg]
 * @property {string} [iconColor]
 * @property {'currency'|'percentage'|'number'} [format]
 */

/**
 * @param {KPICardProps} props
 */
export function KPICard({
  title,
  value,
  change,
  changeLabel = 'vs last period',
  icon,
  iconBg = 'bg-primary-100',
  iconColor = 'text-primary-600',
  format = 'number',
}) {
  const displayValue = typeof value === 'number' ? (
    format === 'currency' ? `₹${value.toLocaleString()}` :
    format === 'percentage' ? `${value.toFixed(1)}%` :
    value.toLocaleString()
  ) : value;

  const changeElement = change !== undefined && change !== 0 ? (
    <div className="kpi-change">
      {change > 0 ? (
        <>
          <TrendingUp className="w-4 h-4" />
          <span className="kpi-change-positive">+{change.toFixed(1)}%</span>
        </>
      ) : (
        <>
          <TrendingDown className="w-4 h-4" />
          <span className="kpi-change-negative">{change.toFixed(1)}%</span>
        </>
      )}
      <span className="text-gray-500">{changeLabel}</span>
    </div>
  ) : change === 0 ? (
    <div className="kpi-change">
      <Minus className="w-4 h-4 text-gray-400" />
      <span className="text-gray-500">No change</span>
    </div>
  ) : null;

  return (
    <div className="kpi-card">
      <div className="flex items-start justify-between">
        <div>
          <p className="kpi-label">{title}</p>
          <p className="kpi-value">{displayValue}</p>
          {changeElement}
        </div>
        {icon && (
          <div className={`p-3 rounded-xl ${iconBg} ${iconColor}`}>
            {icon}
          </div>
        )}
      </div>
    </div>
  );
}