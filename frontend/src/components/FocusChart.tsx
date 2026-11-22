import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import type { DailyReport } from '../lib/types';
import { minutes } from '../lib/time';

export function FocusChart({ days }: { days: DailyReport[] }) {
  const data = days.map((day) => ({
    date: day.date.slice(5).replace('-', '/'),
    tracked: minutes(day.tracked_focus_ms),
    legacy: minutes(day.legacy_focus_ms),
  }));
  const total = days.reduce((sum, day) => sum + day.focus_ms, 0);
  return (
    <div className="chart-wrap" aria-label="七天专注时长柱状图">
      <div className="chart-container">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={data} margin={{ top: 10, right: 4, bottom: 0, left: -20 }} barSize={24}>
            <CartesianGrid strokeDasharray="3 5" vertical={false} stroke="var(--line)" />
            <XAxis
              dataKey="date"
              axisLine={false}
              tickLine={false}
              tick={{ fontSize: 12, fill: 'var(--muted)' }}
              dy={9}
            />
            <YAxis
              allowDecimals={false}
              axisLine={false}
              tickLine={false}
              tick={{ fontSize: 12, fill: 'var(--muted)' }}
              domain={total ? [0, 'auto'] : [0, 60]}
            />
            <Tooltip
              cursor={{ fill: 'var(--soft)' }}
              formatter={(value, name) => [
                `${Number(value || 0)} 分钟`,
                name === 'tracked' ? '专注时长' : '旧番茄钟汇总',
              ]}
              contentStyle={{
                background: 'var(--panel)',
                color: 'var(--text)',
                border: '1px solid var(--line)',
                borderRadius: 10,
                fontSize: 14,
              }}
            />
            <Bar
              dataKey="tracked"
              stackId="focus"
              fill="#43866a"
              radius={[4, 4, 0, 0]}
              isAnimationActive={false}
            />
            <Bar
              dataKey="legacy"
              stackId="focus"
              fill="#b3cbbd"
              radius={[4, 4, 0, 0]}
              isAnimationActive={false}
            />
          </BarChart>
        </ResponsiveContainer>
      </div>
      <div className="chart-caption">
        <span>单位：分钟</span>
        <span>
          {total ? '每一段投入，都会留下痕迹' : '完成第一轮专注后，这里会出现你的学习轨迹'}
        </span>
      </div>
      <table className="sr-only">
        <caption>每日专注时长</caption>
        <thead>
          <tr>
            <th>日期</th>
            <th>分钟</th>
          </tr>
        </thead>
        <tbody>
          {days.map((day) => (
            <tr key={day.date}>
              <td>{day.date}</td>
              <td>{minutes(day.focus_ms)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
