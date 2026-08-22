import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Cell,
  Legend,
} from 'recharts';

/**
 * @typedef {Object} BarChartProps
 * @property {Array<Object>} data
 * @property {string} dataKey
 * @property {string} nameKey
 * @property {string} [title]
 * @property {number} [height]
 * @property {string[]} [colors]
 * @property {Function} [formatValue]
 */

/**
 * @param {BarChartProps} props
 */
export function BarChartComponent({
  data,
  dataKey,
  nameKey,
  title,
  height = 300,
  colors = ['#0ea5e9', '#22c55e', '#f59e0b', '#ef4444', '#8b5cf6', '#ec4899'],
  formatValue,
}) {
  if (!data || data.length === 0) {
    return (
      <div className="card" style={{ height: `${height}px` }}>
        <div className="flex items-center justify-center h-full text-gray-500">
          No data available
        </div>
      </div>
    );
  }

  const COLORS = colors;

  return (
    <div className="card">
      {title && <div className="card-header"><h3 className="font-semibold text-gray-900">{title}</h3></div>}
      <div className="card-body" style={{ height: `${height - 60}px` }}>
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={data} layout="vertical" margin={{ top: 10, right: 10, left: 10, bottom: 10 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" vertical={false} />
            <XAxis type="number" tick={{ fontSize: 12, fill: '#6b7280' }} axisLine={false} tickLine={false} />
            <YAxis
              type="category"
              dataKey={nameKey}
              width={120}
              tick={{ fontSize: 12, fill: '#374151' }}
              axisLine={false}
              tickLine={false}
            />
            <Tooltip
              contentStyle={{
                backgroundColor: '#fff',
                border: '1px solid #e5e7eb',
                borderRadius: '8px',
                boxShadow: '0 4px 6px -1px rgb(0 0 0 / 0.1)',
              }}
              formatter={(value) => [formatValue ? formatValue(value) : value.toLocaleString(), dataKey]}
            />
            <Legend />
            <Bar
              dataKey={dataKey}
              radius={[0, 4, 4, 0]}
              maxBarSize={40}
            >
              {data.map((_, index) => (
                <Cell key={`cell-${index}`} fill={COLORS[index % COLORS.length]} />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}