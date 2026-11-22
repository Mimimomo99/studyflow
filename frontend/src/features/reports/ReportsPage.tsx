import { useEffect, useState } from 'react';
import {
  BarChart3,
  BookOpen,
  CalendarDays,
  CheckCheck,
  Clock3,
  Download,
  Sparkles,
} from 'lucide-react';
import { useWorkspace } from '../../app/Workspace';
import { AIResult, GenerationState } from '../../components/AIResult';
import { FocusChart } from '../../components/LazyFocusChart';
import { Button, Empty, ErrorBox, Metric, SectionTitle } from '../../components/ui';
import { api, message } from '../../lib/api';
import { duration, minutes, percent, shiftDay, weekStart } from '../../lib/time';
import type { DailyReport, WeeklyReport } from '../../lib/types';

export function ReportsPage() {
  const workspace = useWorkspace();
  const [period, setPeriod] = useState<'daily' | 'weekly'>('weekly'),
    [date, setDate] = useState(workspace.day);
  const [daily, setDaily] = useState<DailyReport | null>(null),
    [weekly, setWeekly] = useState<WeeklyReport | null>(null);
  const [error, setError] = useState(''),
    [loading, setLoading] = useState(true);
  const start = period === 'weekly' ? weekStart(date) : date;
  useEffect(() => {
    let current = true;
    setLoading(true);
    void Promise.all([
      api.get<DailyReport>(`/reports/daily?date=${date}`),
      api.get<WeeklyReport>(`/reports/weekly?week_start=${weekStart(date)}`),
    ])
      .then(([day, week]) => {
        if (current) {
          setDaily(day);
          setWeekly(week);
          setError('');
        }
      })
      .catch((err) => {
        if (current) setError(message(err));
      })
      .finally(() => {
        if (current) setLoading(false);
      });
    return () => {
      current = false;
    };
  }, [
    date,
    workspace.daily?.focus_ms,
    workspace.daily?.planned_count,
    workspace.daily?.completed_on_time_count,
    workspace.daily?.review_count,
  ]);
  const stats = period === 'weekly' ? weekly?.totals : daily;
  const result = workspace.runs.find(
    (run) =>
      run.kind === 'learning_review' &&
      run.status === 'succeeded' &&
      run.input_snapshot.period === period &&
      run.input_snapshot.start === start,
  );
  const hasData = !!stats && !!(stats.focus_ms || stats.planned_count || stats.review_count);
  function download() {
    const days = period === 'daily' ? (daily ? [daily] : []) : weekly?.days || [];
    const lines = [
      ['日期', '计划数量', '按时完成', '专注分钟', '旧汇总分钟', '复习次数', '复习正确率'],
      ...days.map((day) => [
        day.date,
        day.planned_count,
        day.completed_on_time_count,
        minutes(day.focus_ms),
        minutes(day.legacy_focus_ms),
        day.review_count,
        day.review_accuracy == null ? '' : percent(day.review_accuracy),
      ]),
    ];
    const url = URL.createObjectURL(
      new Blob(['\uFEFF' + lines.map((row) => row.join(',')).join('\r\n')], {
        type: 'text/csv;charset=utf-8',
      }),
    );
    const element = document.createElement('a');
    element.href = url;
    element.download = `StudyFlow-${period === 'daily' ? '日报' : '周报'}-${start}.csv`;
    element.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
  const taskTotals = new Map<number, number>();
  for (const day of period === 'daily' ? (daily ? [daily] : []) : weekly?.days || [])
    for (const item of day.focus_by_task)
      taskTotals.set(item.task_id, (taskTotals.get(item.task_id) || 0) + item.focus_ms);
  return (
    <div className="page-stack">
      <div className="page-toolbar">
        <div className="segmented" aria-label="报表周期">
          <button
            className={period === 'daily' ? 'selected' : ''}
            onClick={() => setPeriod('daily')}
          >
            每日统计
          </button>
          <button
            className={period === 'weekly' ? 'selected' : ''}
            onClick={() => setPeriod('weekly')}
          >
            每周统计
          </button>
        </div>
        <div className="inline-actions">
          <label className="date-input">
            <CalendarDays size={17} />
            <input
              type="date"
              aria-label="报表日期"
              max={workspace.day}
              value={date}
              onChange={(event) => event.target.value && setDate(event.target.value)}
            />
          </label>
          <Button variant="secondary" onClick={download} disabled={!stats || loading}>
            <Download size={16} />
            导出报表
          </Button>
        </div>
      </div>
      {error && <ErrorBox>{error}</ErrorBox>}
      <div className="report-period">
        <span>
          {period === 'weekly'
            ? `${start.replaceAll('-', '.')} — ${shiftDay(start, 6).replaceAll('-', '.')}`
            : date.replaceAll('-', '.')}
        </span>
        <p>
          {period === 'weekly'
            ? '看见一周的投入，找到自己的节奏。'
            : '回看今天做了什么，想想明天怎样更好。'}
        </p>
      </div>
      <div className="metrics-grid">
        <Metric
          icon={<Clock3 size={18} />}
          label={period === 'weekly' ? '本周专注时长' : '当日专注时长'}
          value={duration(stats?.focus_ms || 0)}
          note={`完成 ${stats?.total_pomodoros || 0} 个番茄`}
          accent
        />
        <Metric
          icon={<CheckCheck size={18} />}
          label="计划完成率"
          value={stats?.completion_rate == null ? '—' : percent(stats.completion_rate)}
          note={`${stats?.completed_on_time_count || 0} / ${stats?.planned_count || 0} 项计划按时完成`}
        />
        <Metric
          icon={<BookOpen size={18} />}
          label="复习次数"
          value={
            <>
              {stats?.review_count || 0}
              <small> 次</small>
            </>
          }
          note={`其中补练 ${stats?.practice_review_count || 0} 次`}
        />
        <Metric
          icon={<BarChart3 size={18} />}
          label="复习正确率"
          value={stats?.review_accuracy == null ? '—' : percent(stats.review_accuracy)}
          note={`${stats?.correct_review_count || 0} 次正确回忆`}
        />
      </div>
      {!!stats?.completion_time_unknown_count && (
        <div className="info-banner">
          有 {stats.completion_time_unknown_count} 项旧任务缺少完成时间，完成率暂不估算。
        </div>
      )}
      {!!stats?.legacy_focus_ms && (
        <div className="info-banner">
          其中 {duration(stats.legacy_focus_ms)} 来自旧番茄钟汇总，这部分没有逐轮任务明细。
        </div>
      )}
      <div className="report-charts">
        <section className="panel">
          <SectionTitle title="专注时长趋势" note="时间不必填满，持续投入更有意义。" />
          {weekly && <FocusChart days={weekly.days} />}
        </section>
        <section className="panel">
          <SectionTitle title="时间投入到了哪里" note="按关联任务统计的有效专注时长。" />
          {taskTotals.size ? (
            <div className="time-distribution">
              {Array.from(taskTotals)
                .sort((a, b) => b[1] - a[1])
                .map(([id, value]) => (
                  <article key={id}>
                    <div>
                      <span>
                        {workspace.tasks.find((task) => task.id === id)?.title || '已归档任务'}
                      </span>
                      <strong>{duration(value)}</strong>
                    </div>
                    <div className="progress-track">
                      <i
                        style={{
                          width: `${Math.max(2, (value / Math.max(stats?.tracked_focus_ms || 1, value)) * 100)}%`,
                        }}
                      />
                    </div>
                  </article>
                ))}
            </div>
          ) : (
            <Empty
              compact
              title="还没有任务专注记录"
              description="从任务启动番茄钟后，就能看见时间分布。"
            />
          )}
        </section>
      </div>
      <section className="panel intelligent-review">
        <SectionTitle
          title="把记录，变成下一步的方向"
          note="智能助手会结合本周期的计划、专注和复习数据，生成中文复盘建议。"
          action={
            <Button
              onClick={() =>
                void workspace
                  .generate('learning_review', {
                    period,
                    ...(period === 'daily' ? { date } : { week_start: start }),
                  })
                  .catch(() => {})
              }
              busy={workspace.pendingAI?.kind === 'learning_review'}
              disabled={
                !hasData ||
                !workspace.aiStatus?.configured ||
                !!workspace.pendingAI ||
                workspace.runs.some((run) => run.status === 'running')
              }
            >
              <Sparkles size={17} />
              生成{period === 'daily' ? '每日' : '每周'}复盘
            </Button>
          }
        />
        {!workspace.aiStatus?.configured && (
          <div className="info-banner">
            智能助手还没有配置。
            <button className="text-button" onClick={() => workspace.navigate('settings')}>
              查看模型设置
            </button>
          </div>
        )}
        <GenerationState />
        {result ? (
          <AIResult run={result} />
        ) : (
          !workspace.pendingAI && (
            <Empty
              compact
              title={hasData ? '给自己的努力一次认真回看' : '先留下一点学习记录'}
              description={
                hasData
                  ? '点击生成复盘，从数据中发现值得继续与调整的地方。'
                  : '安排任务、开始专注或复习单词后，就可以生成复盘。'
              }
            />
          )
        )}
      </section>
      {weekly && (
        <section className="panel">
          <SectionTitle title="每天的学习记录" />
          <div className="table-scroll">
            <table className="data-table">
              <thead>
                <tr>
                  <th>日期</th>
                  <th>专注时长</th>
                  <th>计划完成</th>
                  <th>复习次数</th>
                  <th>正确率</th>
                </tr>
              </thead>
              <tbody>
                {weekly.days.map((day) => (
                  <tr key={day.date}>
                    <td>{day.date.slice(5).replace('-', '月')}日</td>
                    <td>{duration(day.focus_ms)}</td>
                    <td>
                      {day.completed_on_time_count} / {day.planned_count}
                    </td>
                    <td>{day.review_count} 次</td>
                    <td>{day.review_accuracy == null ? '—' : percent(day.review_accuracy)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}
    </div>
  );
}
