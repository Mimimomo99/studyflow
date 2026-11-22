import { useState } from 'react';
import { Archive, CalendarDays, Clock3, Pencil, Play, RotateCcw } from 'lucide-react';
import { taskIsActive, useWorkspace } from '../../app/Workspace';
import { api, message } from '../../lib/api';
import { dateLabel } from '../../lib/time';
import type { Task } from '../../lib/types';

export function TaskRow({ task, showArchive = false }: { task: Task; showArchive?: boolean }) {
  const workspace = useWorkspace(),
    [busy, setBusy] = useState(false);
  const active = taskIsActive(task, workspace.tasks),
    done = task.status === 'done';
  const plan = task.scheduled_plan;
  const overdue = !done && !!plan && plan.plan_date < workspace.day;
  const phase = workspace.tasks.find((item) => item.id === task.parent_id);
  const goal = workspace.tasks.find((item) => item.id === phase?.parent_id);
  async function update(body: unknown, text?: string) {
    setBusy(true);
    try {
      await api.patch(`/tasks/${task.id}`, body);
      await workspace.reload();
      if (text) workspace.notify(text);
    } catch (err) {
      workspace.notify(message(err), true);
    } finally {
      setBusy(false);
    }
  }
  async function start() {
    if (workspace.focus?.task_id === task.id) return workspace.navigate('focus');
    try {
      await workspace.startFocus(
        task.id,
        undefined,
        plan?.status === 'planned' && plan.plan_date <= workspace.day ? plan.id : null,
      );
      workspace.navigate('focus');
    } catch {
      /* Global focus action reports the cause. */
    }
  }
  return (
    <article className={`task-row ${done ? 'is-done' : ''}`}>
      <input
        className="task-check"
        type="checkbox"
        aria-label={`${done ? '恢复任务' : '完成任务'}：${task.title}`}
        checked={done}
        disabled={busy || !active || workspace.focus?.task_id === task.id}
        onChange={() => void update({ status: done ? 'todo' : 'done' })}
      />
      <div className="task-content">
        <span className="task-title">{task.title}</span>
        <div className="task-meta">
          {task.priority !== 'none' && (
            <span className={`priority priority-${task.priority}`}>
              {({ low: '低', medium: '中', high: '高' } as const)[task.priority]}优先级
            </span>
          )}
          <span>{goal ? `${goal.title} · ${phase?.title}` : '独立任务'}</span>
          {plan && (
            <span className={overdue ? 'overdue-text' : ''}>
              <CalendarDays size={12} />
              {dateLabel(plan.plan_date, workspace.profile.timezone)}
              {overdue ? ' · 逾期' : ''}
            </span>
          )}
          {!!task.estimated_seconds && (
            <span>
              <Clock3 size={12} />
              {Math.round(task.estimated_seconds / 60)} 分钟
            </span>
          )}
        </div>
        {task.notes && <p className="task-note">{task.notes}</p>}
      </div>
      <div className="task-actions">
        {!done && active && (
          <button
            className={`icon-button ${workspace.focus?.task_id === task.id ? 'active-focus' : ''}`}
            aria-label={`为${task.title}开始专注`}
            title="开始专注"
            onClick={() => void start()}
            disabled={busy || workspace.busyFocus}
          >
            <Play size={16} />
          </button>
        )}
        <button
          className="icon-button"
          aria-label={`编辑任务：${task.title}`}
          title="编辑任务"
          onClick={() => workspace.setTaskEditor({ task, kind: 'task' })}
          disabled={busy}
        >
          <Pencil size={16} />
        </button>
        {showArchive && (
          <button
            className="icon-button"
            aria-label={`${task.archived_at ? '恢复' : '归档'}任务：${task.title}`}
            title={task.archived_at ? '恢复任务' : '归档任务'}
            onClick={() =>
              void update(
                { archived: !task.archived_at },
                task.archived_at ? '任务已恢复。' : '任务已归档。',
              )
            }
            disabled={busy}
          >
            {task.archived_at ? <RotateCcw size={16} /> : <Archive size={16} />}
          </button>
        )}
      </div>
    </article>
  );
}
