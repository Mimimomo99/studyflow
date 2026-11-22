import { useEffect, useState } from 'react';
import { BookOpen, Coffee, Pause, Play, Square, Timer, CheckCheck, Clock3 } from 'lucide-react';
import { taskIsActive, useWorkspace } from '../../app/Workspace';
import { Button, Dialog, Empty, Metric, SectionTitle } from '../../components/ui';
import { api } from '../../lib/api';
import { clockText, duration, timestamp } from '../../lib/time';
import type { Focus, List } from '../../lib/types';

export function FocusPage() {
  const workspace = useWorkspace();
  const [minutes, setMinutes] = useState(workspace.profile.focus_seconds / 60);
  const [history, setHistory] = useState<Focus[]>([]),
    [confirmStop, setConfirmStop] = useState(false);
  const available = workspace.tasks.filter(
    (task) => task.kind === 'task' && task.status !== 'done' && taskIsActive(task, workspace.tasks),
  );
  useEffect(() => {
    setMinutes(workspace.profile.focus_seconds / 60);
  }, [workspace.profile.focus_seconds]);
  useEffect(() => {
    if (!workspace.focus && !workspace.selectedTask && available.length)
      workspace.selectTask(available[0].id);
  }, [workspace.focus, workspace.selectedTask, available.length]);
  useEffect(() => {
    let current = true;
    void api
      .get<List<Focus>>('/focus-sessions?limit=8')
      .then((result) => {
        if (current) setHistory(result.items);
      })
      .catch(() => {});
    return () => {
      current = false;
    };
  }, [workspace.focus?.id, workspace.focus?.status, workspace.daily?.total_pomodoros]);
  const currentTask = workspace.tasks.find(
    (task) => task.id === (workspace.focus?.task_id || workspace.selectedTask),
  );
  const active = !!workspace.focus,
    resting = !!workspace.rest;
  const left = active || resting ? workspace.remaining : minutes * 60000;
  const total = resting
    ? workspace.profile.rest_seconds * 1000
    : active
      ? workspace.focus!.target_seconds * 1000
      : minutes * 60000;
  const progress = total ? Math.min(1, Math.max(0, (total - left) / total)) : 0;
  async function begin() {
    if (!currentTask || !Number.isFinite(minutes) || minutes < 1 || minutes > 180) return;
    const plan = currentTask.scheduled_plan;
    try {
      await workspace.startFocus(
        currentTask.id,
        Math.round(minutes * 60),
        plan?.status === 'planned' && plan.plan_date <= workspace.day ? plan.id : null,
      );
    } catch {
      /* Shared feedback. */
    }
  }
  return (
    <div className="page-stack">
      <div className="focus-layout">
        <section className={`panel timer-panel ${resting ? 'is-resting' : ''}`}>
          <div className="timer-heading">
            <span className="tag tag-green">
              <span className="state-dot" />
              {resting
                ? '给自己一点休息'
                : active
                  ? workspace.focus!.status === 'paused'
                    ? '已暂停'
                    : '正在专注'
                  : '准备开始'}
            </span>
            <span className="subtle">
              {resting ? '休息不计入专注时长' : '一段时间，只做一件事'}
            </span>
          </div>
          <div className="timer-ring">
            <svg viewBox="0 0 300 300" aria-hidden="true">
              <circle className="timer-ring-track" cx="150" cy="150" r="131" />
              <circle
                className="timer-ring-progress"
                cx="150"
                cy="150"
                r="131"
                strokeDasharray={`${progress * 823.1} 823.1`}
              />
            </svg>
            <div className="timer-face">
              <span>
                {resting
                  ? '放松一下，再出发'
                  : active
                    ? workspace.focus!.status === 'paused'
                      ? '按自己的节奏继续'
                      : '让注意力回到当下'
                    : '为重要的事留一点时间'}
              </span>
              <strong role="timer" aria-label="剩余时间">
                {clockText(left)}
              </strong>
              <small>
                {resting
                  ? `${workspace.profile.rest_seconds / 60} 分钟休息`
                  : `${active ? workspace.focus!.target_seconds / 60 : minutes || 0} 分钟专注`}
              </small>
            </div>
          </div>
          <div className="timer-task-caption">
            {resting ? <Coffee size={17} /> : <Timer size={17} />}
            <span>
              {resting ? '起身走走，看看远处' : currentTask?.title || '选择一个任务，让专注有方向'}
            </span>
          </div>
          <div className="timer-buttons">
            {resting ? (
              <Button variant="secondary" onClick={workspace.skipRest}>
                结束休息
              </Button>
            ) : active ? (
              <>
                <Button
                  busy={workspace.busyFocus}
                  onClick={() =>
                    void workspace
                      .focusAction(workspace.focus!.status === 'paused' ? 'resume' : 'pause')
                      .catch(() => {})
                  }
                >
                  {workspace.focus!.status === 'paused' ? <Play size={18} /> : <Pause size={18} />}
                  {workspace.focus!.status === 'paused' ? '继续专注' : '暂停专注'}
                </Button>
                <Button
                  variant="secondary"
                  disabled={workspace.busyFocus}
                  onClick={() => setConfirmStop(true)}
                >
                  <Square size={16} />
                  结束本轮
                </Button>
              </>
            ) : (
              <>
                <Button
                  onClick={() => void begin()}
                  busy={workspace.busyFocus}
                  disabled={!currentTask || minutes < 1 || minutes > 180}
                >
                  <Play size={18} />
                  开始专注
                </Button>
                <Button variant="secondary" onClick={workspace.startRest}>
                  <Coffee size={17} />
                  休息一下
                </Button>
              </>
            )}
          </div>
          {active && (
            <button
              className="text-button review-in-focus"
              onClick={() => workspace.navigate('memory')}
            >
              <BookOpen size={16} />
              在本轮专注中复习单词
            </button>
          )}
        </section>
        <aside className="page-stack">
          <section className="panel">
            <SectionTitle title="本轮安排" note="专注记录将自动关联到选择的任务。" />
            <label className="field">
              专注任务
              <select
                aria-label="专注任务"
                disabled={active || resting}
                value={workspace.focus?.task_id || workspace.selectedTask || ''}
                onChange={(event) => workspace.selectTask(Number(event.target.value) || null)}
              >
                <option value="">选择一个待完成任务</option>
                {available.map((task) => (
                  <option key={task.id} value={task.id}>
                    {task.title}
                  </option>
                ))}
              </select>
            </label>
            {!available.length && (
              <Button
                variant="ghost"
                onClick={() => workspace.setTaskEditor({ kind: 'task', date: workspace.day })}
              >
                先添加一个任务
              </Button>
            )}
            <label className="field">
              专注时长（分钟）
              <input
                type="number"
                aria-label="专注时长（分钟）"
                min="1"
                max="180"
                value={active ? workspace.focus!.target_seconds / 60 : minutes || ''}
                onChange={(event) => setMinutes(Number(event.target.value))}
                disabled={active || resting}
              />
            </label>
            <div className="duration-presets">
              {[15, 25, 45, 60].map((value) => (
                <button
                  key={value}
                  disabled={active || resting}
                  onClick={() => setMinutes(value)}
                  className={minutes === value ? 'selected' : ''}
                >
                  {value} 分钟
                </button>
              ))}
            </div>
            <p className="field-note">1～180 分钟。暂停和休息会从有效专注时长中排除。</p>
          </section>
          <div className="focus-metrics">
            <Metric
              icon={<Clock3 size={18} />}
              label="今日累计专注"
              value={duration(workspace.daily?.focus_ms || 0)}
            />
            <Metric
              icon={<CheckCheck size={18} />}
              label="今日完成番茄"
              value={
                <>
                  {workspace.daily?.total_pomodoros || 0}
                  <small> 个</small>
                </>
              }
            />
          </div>
          <div className="gentle-note">
            <Coffee size={20} />
            <p>
              专注结束后，给自己 {workspace.profile.rest_seconds / 60}{' '}
              分钟休息。完成一轮后，再确认任务是否已经完成。
            </p>
          </div>
        </aside>
      </div>
      <section className="panel">
        <SectionTitle title="最近的专注" note="每一次投入，都有迹可循。" />
        {history.length ? (
          <div className="focus-history">
            {history.map((item) => (
              <article key={item.id}>
                <span className={`history-icon ${item.status === 'completed' ? 'finished' : ''}`}>
                  <Timer size={18} />
                </span>
                <div>
                  <strong>
                    {workspace.tasks.find((task) => task.id === item.task_id)?.title ||
                      '已归档任务'}
                  </strong>
                  <small>{timestamp(item.started_at, workspace.profile.timezone)}</small>
                </div>
                <span className="history-time">{duration(item.elapsed_ms)}</span>
                <span className={`tag ${item.status === 'completed' ? 'tag-green' : ''}`}>
                  {
                    {
                      running: '进行中',
                      paused: '已暂停',
                      completed: '已完成',
                      interrupted: '已中断',
                    }[item.status]
                  }
                </span>
              </article>
            ))}
          </div>
        ) : (
          <Empty
            compact
            title="还没有专注记录"
            description="从一轮专注开始，积累自己的学习节奏。"
          />
        )}
      </section>
      {confirmStop && (
        <Dialog
          title="结束本轮专注？"
          description="已经投入的有效时长会保留，本轮将记为中断。"
          busy={workspace.busyFocus}
          onClose={() => setConfirmStop(false)}
        >
          <div className="dialog-actions">
            <Button
              variant="secondary"
              onClick={() => setConfirmStop(false)}
              disabled={workspace.busyFocus}
            >
              继续保留
            </Button>
            <Button
              variant="danger"
              busy={workspace.busyFocus}
              onClick={() =>
                void workspace
                  .focusAction('interrupt')
                  .then(() => setConfirmStop(false))
                  .catch(() => {})
              }
            >
              结束并保存时长
            </Button>
          </div>
        </Dialog>
      )}
    </div>
  );
}
