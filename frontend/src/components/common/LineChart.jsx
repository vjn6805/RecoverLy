import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Legend,
  Area,
} from 'recharts';

/**
 * @typedef {Object} LineChartProps
 * @property {Array<Object>} data
 * @property {string} xKey
 * @property {Array<{dataKey: string, name: string, color: string}>} lines
 * @property {string} [title]
 * @property {number} [height]
 * @property {Function} [formatValue]
 */

/**
 * @param {LineChartProps} props
 */
export function LineChartComponent({
  data,
  xKey,
  lines,
  title,
  height = 300,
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

  return (
    <div className="card">
      {title && <div className="card-header"><h3 className="font-semibold text-gray-900">{title}</h3></div>}
      <div className="card-body" style={{ height: `${height - 60}px` }}>
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={data} margin={{ top: 10, right: 30, left: 0, bottom: 0 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" />
            <XAxis
              dataKey={xKey}
              tick={{ fontSize: 12, fill: '#6b7280' }}
              axisLine={{ stroke: '#e5e7eb' }}
              tickLine={false}
            />
            <YAxis
              tick={{ fontSize: 12, fill: '#6b7280' }}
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
              formatter={(value, name) => {
                const line = lines.find(l => l.name === name);
                return [formatValue ? formatValue(value) : value.toLocaleString(), line?.name || name];
              }}
            />
            <Legend />
            {lines.map((line, index) => (
              <Line
                key={line.dataKey}
                type="monotone"
                dataKey={line.dataKey}
                name={line.name}
                stroke={line.color}
                strokeWidth={2}
                dot={false}
                activeDot={{ r: 6 }}
              />
            ))}
          </LineChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}