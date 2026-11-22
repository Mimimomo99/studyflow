import {
  BookOpen,
  CheckCheck,
  Clock3,
  Plus,
  Play,
  Sparkles,
  Target,
  CalendarDays,
} from 'lucide-react';
import { taskIsActive, useWorkspace } from '../app/Workspace';
import { Button, Empty, Metric, SectionTitle } from '../components/ui';
import { FocusChart } from '../components/LazyFocusChart';
import { duration, percent } from '../lib/time';
import { TaskRow } from './planning/TaskRow';

export function OverviewPage() {
  const workspace = useWorkspace();
  const active = workspace.tasks.filter(
    (task) => task.kind === 'task' && taskIsActive(task, workspace.tasks),
  );
  const todayTasks = active.filter((task) => task.scheduled_plan?.plan_date === workspace.day);
  const next =
    todayTasks.find((task) => task.status !== 'done') ||
    active.find((task) => task.status !== 'done');
  const goals = workspace.tasks
    .filter((task) => task.kind === 'goal' && !task.archived_at)
    .slice(0, 3);
  const report = workspace.daily;
  const allDone = todayTasks.length > 0 && todayTasks.every((task) => task.status === 'done');
  async function begin() {
    if (workspace.focus) return workspace.navigate('focus');
    if (!next) return workspace.setTaskEditor({ kind: 'task', date: workspace.day });
    try {
      await workspace.startFocus(
        next.id,
        undefined,
        next.scheduled_plan?.status === 'planned' && next.scheduled_plan.plan_date <= workspace.day
          ? next.scheduled_plan.id
          : null,
      );
      workspace.navigate('focus');
    } catch {
      /* Shared error feedback. */
    }
  }
  return (
    <div className="page-stack">
      <section className="welcome-card">
        <div className="welcome-copy">
          <span className="eyebrow">给今天一点清晰的方向</span>
          <h2>
            {next
              ? '专注当下，积累每一步。'
              : allDone
                ? '今天的计划，已经完成了。'
                : '从一个小计划，开始今天。'}
          </h2>
          <p>
            {next ? (
              <>
                接下来，留一点时间给 <strong>{next.title}</strong>
              </>
            ) : allDone ? (
              '给自己的努力一点肯定，也为休息和回顾留出空间。'
            ) : (
              '把想做的事写下来，为它留出一段不被打扰的时间。'
            )}
          </p>
          <div className="inline-actions">
            <Button busy={workspace.busyFocus} onClick={() => void begin()}>
              {next || workspace.focus ? <Play size={17} /> : <Plus size={17} />}
              {workspace.focus
                ? '回到当前专注'
                : next
                  ? '开始专注'
                  : allDone
                    ? '安排下一步'
                    : '安排第一个任务'}
            </Button>
            <Button variant="ghost" onClick={() => workspace.navigate('planning')}>
              查看今日计划
            </Button>
          </div>
        </div>
        <div className="welcome-art" aria-label="今日计划进度">
          <svg viewBox="0 0 160 160" aria-hidden="true">
            <circle cx="80" cy="80" r="65" className="welcome-ring-bg" />
            <circle
              cx="80"
              cy="80"
              r="65"
              className="welcome-ring"
              strokeDasharray={`${Math.max(0, report?.completion_rate || 0) * 408.4} 408.4`}
            />
          </svg>
          <div>
            <strong>
              {report?.completed_on_time_count || 0}
              <small> / {report?.planned_count || 0}</small>
            </strong>
            <span>今日计划完成</span>
          </div>
        </div>
      </section>
      <div className="metrics-grid">
        <Metric
          icon={<Clock3 size={18} />}
          label="今日专注"
          value={duration(report?.focus_ms || 0)}
          note={`${report?.total_pomodoros || 0} 个番茄已完成`}
          accent
        />
        <Metric
          icon={<CheckCheck size={18} />}
          label="计划完成率"
          value={report?.completion_rate == null ? '—' : percent(report.completion_rate)}
          note={
            report?.completion_time_unknown_count
              ? '部分旧完成时间未知'
              : `${report?.completed_on_time_count || 0} / ${report?.planned_count || 0} 项计划按时完成`
          }
        />
        <Metric
          icon={<BookOpen size={18} />}
          label="今日复习"
          value={
            <>
              {report?.review_count || 0}
              <small> 次</small>
            </>
          }
          note={`${workspace.dueCount} 个单词等待复习`}
        />
        <Metric
          icon={<Target size={18} />}
          label="进行中的目标"
          value={
            <>
              {
                workspace.tasks.filter(
                  (task) => task.kind === 'goal' && !task.archived_at && task.status !== 'done',
                ).length
              }
              <small> 个</small>
            </>
          }
          note="从长期目标走向每天的行动"
        />
      </div>
      <div className="dashboard-grid">
        <div className="page-stack">
          <section className="panel">
            <SectionTitle
              title="今天要做的事"
              note="把重要的事放在眼前，一次完成一小步。"
              action={
                <button
                  className="text-button"
                  onClick={() => workspace.setTaskEditor({ kind: 'task', date: workspace.day })}
                >
                  <Plus size={16} />
                  添加任务
                </button>
              }
            />
            {todayTasks.length ? (
              todayTasks.slice(0, 5).map((task) => <TaskRow key={task.id} task={task} />)
            ) : (
              <Empty
                title="今天的计划，等你来写"
                description="从一件能在一轮专注内完成的小事开始。"
                action={
                  <Button
                    variant="secondary"
                    onClick={() => workspace.setTaskEditor({ kind: 'task', date: workspace.day })}
                  >
                    <Plus size={16} />
                    添加今天的任务
                  </Button>
                }
              />
            )}
            {todayTasks.length > 5 && (
              <button className="list-more" onClick={() => workspace.navigate('planning')}>
                查看全部 {todayTasks.length} 项任务
              </button>
            )}
          </section>
          <section className="panel">
            <SectionTitle
              title="这一周的专注轨迹"
              note="看见持续投入，也为休息留出空间。"
              action={
                <button className="text-button" onClick={() => workspace.navigate('reports')}>
                  查看报表
                </button>
              }
            />
            {workspace.weekly && <FocusChart days={workspace.weekly.days} />}
          </section>
        </div>
        <aside className="page-stack">
          <section className="memory-callout">
            <span className="callout-icon">
              <BookOpen size={23} />
            </span>
            <span className="eyebrow">把记忆交给节奏</span>
            <h2>
              {workspace.dueCount
                ? `${workspace.dueCount} 个单词，等你再见一面`
                : workspace.wordCount
                  ? '这一刻，复习都安排好了'
                  : '一点一滴，建立自己的词库'}
            </h2>
            <p>根据你的回忆表现安排复习，用语境和故事帮助理解。</p>
            <Button
              variant="secondary"
              onClick={() =>
                workspace.wordCount ? workspace.navigate('memory') : workspace.setWordEditor('new')
              }
            >
              {workspace.wordCount ? '开始词汇复习' : '添加第一个单词'}
            </Button>
            <div className="callout-footer">
              <span>已收录 {workspace.wordCount} 个词</span>
              <span>待巩固 {workspace.mistakeCount} 个</span>
            </div>
          </section>
          <section className="panel">
            <SectionTitle
              title="长期目标"
              action={
                <button
                  className="icon-button"
                  aria-label="新建长期目标"
                  onClick={() => workspace.setTaskEditor({ kind: 'goal' })}
                >
                  <Plus size={18} />
                </button>
              }
            />
            {goals.length ? (
              goals.map((goal) => (
                <div className="mini-goal" key={goal.id}>
                  <div>
                    <Target size={16} />
                    <strong>{goal.title}</strong>
                    <span>{percent(goal.progress ?? 0)}</span>
                  </div>
                  <div className="progress-track">
                    <i style={{ width: `${(goal.progress || 0) * 100}%` }} />
                  </div>
                </div>
              ))
            ) : (
              <div className="small-empty">
                <CalendarDays size={24} />
                <p>
                  为正在努力的方向，
                  <br />
                  建立一个长期目标。
                </p>
                <button
                  className="text-button"
                  onClick={() => workspace.setTaskEditor({ kind: 'goal' })}
                >
                  创建目标
                </button>
              </div>
            )}
          </section>
          <section className="reflection-card">
            <Sparkles size={20} />
            <h3>给努力一次复盘</h3>
            <p>从完成率和专注记录中，找到适合自己的下一步。</p>
            <button className="text-button" onClick={() => workspace.navigate('reports')}>
              查看智能复盘
            </button>
          </section>
        </aside>
      </div>
    </div>
  );
}
