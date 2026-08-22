import {
  PieChart,
  Pie,
  Cell,
  Tooltip,
  ResponsiveContainer,
  Legend,
} from 'recharts';

/**
 * @typedef {Object} PieChartProps
 * @property {Array<Object>} data
 * @property {string} dataKey
 * @property {string} nameKey
 * @property {string} [title]
 * @property {number} [height]
 * @property {string[]} [colors]
 * @property {Function} [formatValue]
 * @property {number} [innerRadius]
 */

/**
 * @param {PieChartProps} props
 */
export function PieChartComponent({
  data,
  dataKey,
  nameKey,
  title,
  height = 300,
  colors = ['#0ea5e9', '#22c55e', '#f59e0b', '#ef4444', '#8b5cf6', '#ec4899', '#06b6d4', '#84cc16'],
  formatValue,
  innerRadius = 60,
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
          <PieChart>
            <Pie
              data={data}
              cx="50%"
              cy="50%"
              innerRadius={innerRadius}
              outerRadius={100}
              paddingAngle={2}
              dataKey={dataKey}
              nameKey={nameKey}
              label={({ name, percent }) => `${name} ${(percent * 100).toFixed(0)}%`}
              labelLine={false}
            >
              {data.map((_, index) => (
                <Cell key={`cell-${index}`} fill={COLORS[index % COLORS.length]} />
              ))}
            </Pie>
            <Tooltip
              contentStyle={{
                backgroundColor: '#fff',
                border: '1px solid #e5e7eb',
                borderRadius: '8px',
                boxShadow: '0 4px 6px -1px rgb(0 0 0 / 0.1)',
              }}
              formatter={(value) => [formatValue ? formatValue(value) : value.toLocaleString(), '']}
            />
            <Legend layout="vertical" />
          </PieChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}