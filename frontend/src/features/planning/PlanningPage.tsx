import { useState } from 'react';
import {
  Archive,
  CalendarDays,
  ChevronLeft,
  ChevronRight,
  Plus,
  RotateCcw,
  Target,
  Pencil,
} from 'lucide-react';
import { taskIsActive, useWorkspace } from '../../app/Workspace';
import { Button, Empty, SectionTitle } from '../../components/ui';
import { api, message } from '../../lib/api';
import { dateLabel, percent, shiftDay } from '../../lib/time';
import type { Task } from '../../lib/types';
import { TaskRow } from './TaskRow';

export function PlanningPage() {
  const workspace = useWorkspace();
  const [view, setView] = useState<'day' | 'goals'>('day'),
    [selectedDate, setSelectedDate] = useState(workspace.day);
  const [filter, setFilter] = useState<'all' | 'todo' | 'done'>('all'),
    [showArchived, setShowArchived] = useState(false);
  const [goalId, setGoalId] = useState<number | null>(null);
  const tasks = workspace.tasks.filter(
    (task) => task.kind === 'task' && taskIsActive(task, workspace.tasks),
  );
  const dated = tasks.filter((task) => task.scheduled_plan?.plan_date === selectedDate);
  const inbox = tasks.filter((task) => !task.scheduled_plan && task.status !== 'done');
  const overdue = tasks.filter(
    (task) =>
      task.scheduled_plan &&
      task.scheduled_plan.plan_date < workspace.day &&
      task.status !== 'done',
  );
  const goal = workspace.tasks.find((task) => task.id === goalId);
  const goals = workspace.tasks.filter(
    (task) => task.kind === 'goal' && (showArchived ? !!task.archived_at : !task.archived_at),
  );
  const filtered = dated.filter(
    (task) =>
      filter === 'all' || (filter === 'done' ? task.status === 'done' : task.status !== 'done'),
  );
  async function archive(item: Task) {
    try {
      await api.patch(`/tasks/${item.id}`, { archived: !item.archived_at });
      await workspace.reload();
      workspace.notify(item.archived_at ? '内容已恢复。' : '内容已归档。');
      if (!item.archived_at) setGoalId(null);
    } catch (err) {
      workspace.notify(message(err), true);
    }
  }
  return (
    <div className="page-stack">
      <div className="page-toolbar">
        <div className="segmented" aria-label="计划视图">
          <button className={view === 'day' ? 'selected' : ''} onClick={() => setView('day')}>
            每日计划
          </button>
          <button className={view === 'goals' ? 'selected' : ''} onClick={() => setView('goals')}>
            长期目标
          </button>
        </div>
        <Button
          onClick={() =>
            workspace.setTaskEditor({
              kind: view === 'goals' ? 'goal' : 'task',
              date: view === 'day' ? selectedDate : undefined,
            })
          }
        >
          <Plus size={17} />
          {view === 'goals' ? '新建目标' : '添加任务'}
        </Button>
      </div>
      {view === 'day' ? (
        <>
          <div className="panel">
            <div className="panel-toolbar">
              <div className="date-navigation">
                <button
                  className="icon-button"
                  aria-label="前一天"
                  onClick={() => setSelectedDate(shiftDay(selectedDate, -1))}
                >
                  <ChevronLeft size={18} />
                </button>
                <label className="date-input">
                  <CalendarDays size={17} />
                  <input
                    type="date"
                    aria-label="计划日期"
                    value={selectedDate}
                    onChange={(event) => event.target.value && setSelectedDate(event.target.value)}
                  />
                </label>
                <button
                  className="icon-button"
                  aria-label="后一天"
                  onClick={() => setSelectedDate(shiftDay(selectedDate, 1))}
                >
                  <ChevronRight size={18} />
                </button>
                <button className="text-button" onClick={() => setSelectedDate(workspace.day)}>
                  回到今天
                </button>
              </div>
              <div className="mini-filter">
                {(
                  [
                    ['all', '全部'],
                    ['todo', '待完成'],
                    ['done', '已完成'],
                  ] as const
                ).map(([key, text]) => (
                  <button
                    key={key}
                    onClick={() => setFilter(key)}
                    className={filter === key ? 'active' : ''}
                  >
                    {text}
                  </button>
                ))}
              </div>
            </div>
            <div className="list-heading">
              <h2>{dateLabel(selectedDate, workspace.profile.timezone)}的安排</h2>
              <span>
                {dated.filter((task) => task.status === 'done').length} / {dated.length} 项已完成
              </span>
            </div>
            {filtered.length ? (
              filtered.map((task) => <TaskRow key={task.id} task={task} showArchive />)
            ) : (
              <Empty
                title={dated.length ? '这个筛选下没有任务' : '给这一天安排一件重要的事'}
                description="把目标拆成具体行动，再为它留出一段专注时间。"
                action={
                  <Button
                    variant="secondary"
                    onClick={() => workspace.setTaskEditor({ kind: 'task', date: selectedDate })}
                  >
                    <Plus size={16} />
                    添加任务
                  </Button>
                }
              />
            )}
          </div>
          <div className="two-columns">
            <section className="panel">
              <SectionTitle title="待安排" note={`${inbox.length} 项任务还没有执行日期`} />
              {inbox.length ? (
                inbox.map((task) => <TaskRow key={task.id} task={task} showArchive />)
              ) : (
                <Empty
                  compact
                  title="待办都安排妥当了"
                  description="未设置日期的新任务会出现在这里。"
                />
              )}
            </section>
            <section className="panel">
              <SectionTitle
                title="需要重新安排"
                note={`${overdue.length} 项逾期任务，按自己的节奏调整`}
              />
              {overdue.length ? (
                overdue.map((task) => <TaskRow key={task.id} task={task} />)
              ) : (
                <Empty compact title="没有逾期任务" description="每一步都可以从今天重新开始。" />
              )}
            </section>
          </div>
        </>
      ) : goal ? (
        <>
          <button className="back-button" onClick={() => setGoalId(null)}>
            <ChevronLeft size={17} />
            全部目标
          </button>
          <section className="goal-detail panel">
            <div className="section-title">
              <div>
                <span className="eyebrow">长期目标</span>
                <h2>{goal.title}</h2>
                <p>{goal.description || '沿着每一个阶段，稳步推进。'}</p>
              </div>
              <div className="inline-actions">
                <Button
                  variant="secondary"
                  onClick={() => workspace.setTaskEditor({ kind: 'goal', task: goal })}
                >
                  <Pencil size={15} />
                  编辑目标
                </Button>
                <Button variant="ghost" onClick={() => void archive(goal)}>
                  {goal.archived_at ? <RotateCcw size={16} /> : <Archive size={16} />}
                  {goal.archived_at ? '恢复目标' : '归档'}
                </Button>
              </div>
            </div>
            <div className="progress-label">
              <span>各阶段平均进度</span>
              <strong>{percent(goal.progress ?? 0)}</strong>
            </div>
            <div className="progress-track">
              <i style={{ width: `${(goal.progress || 0) * 100}%` }} />
            </div>
            <p className="subtle">
              {goal.completed_tasks || 0} / {goal.total_tasks || 0} 项任务已完成
            </p>
          </section>
          {workspace.tasks
            .filter(
              (task) => task.parent_id === goal.id && task.kind === 'phase' && !task.archived_at,
            )
            .map((phase) => (
              <section key={phase.id} className="panel phase-panel">
                <SectionTitle
                  title={phase.title}
                  note={`${phase.completed_tasks || 0} / ${phase.total_tasks || 0} 项任务完成`}
                  action={
                    <div className="inline-actions">
                      <button
                        className="icon-button"
                        aria-label={`编辑阶段：${phase.title}`}
                        onClick={() => workspace.setTaskEditor({ kind: 'phase', task: phase })}
                      >
                        <Pencil size={16} />
                      </button>
                      {!goal.archived_at && (
                        <Button
                          variant="ghost"
                          onClick={() =>
                            workspace.setTaskEditor({
                              kind: 'task',
                              parentId: phase.id,
                              date: workspace.day,
                            })
                          }
                        >
                          <Plus size={16} />
                          添加任务
                        </Button>
                      )}
                    </div>
                  }
                />
                {workspace.tasks
                  .filter(
                    (task) =>
                      task.parent_id === phase.id && task.kind === 'task' && !task.archived_at,
                  )
                  .map((task) => (
                    <TaskRow key={task.id} task={task} showArchive />
                  ))}
                {!phase.total_tasks && (
                  <p className="phase-empty">为这个阶段添加第一个可执行任务。</p>
                )}
              </section>
            ))}
          {!goal.archived_at && (
            <button
              className="add-phase"
              onClick={() => workspace.setTaskEditor({ kind: 'phase', parentId: goal.id })}
            >
              <Plus size={19} />
              添加一个阶段
            </button>
          )}
        </>
      ) : (
        <>
          <SectionTitle
            title={showArchived ? '已归档的目标' : '让每一个目标，都有清楚的下一步'}
            note="按阶段拆解，关注每天的行动与长期的积累。"
            action={
              <Button variant="ghost" onClick={() => setShowArchived(!showArchived)}>
                <Archive size={16} />
                {showArchived ? '查看进行中' : '已归档'}
              </Button>
            }
          />
          {goals.length ? (
            <div className="goal-grid">
              {goals.map((item) => (
                <button className="goal-card" key={item.id} onClick={() => setGoalId(item.id)}>
                  <div className="goal-card-top">
                    <span className="goal-icon">
                      <Target size={22} />
                    </span>
                    <span className={`tag ${item.status === 'done' ? 'tag-green' : ''}`}>
                      {item.archived_at ? '已归档' : item.status === 'done' ? '已完成' : '进行中'}
                    </span>
                  </div>
                  <h3>{item.title}</h3>
                  <p>{item.description || '从一个小步骤开始，为重要的事持续投入。'}</p>
                  <div className="progress-label">
                    <span>阶段平均进度</span>
                    <strong>{percent(item.progress ?? 0)}</strong>
                  </div>
                  <div className="progress-track">
                    <i style={{ width: `${(item.progress || 0) * 100}%` }} />
                  </div>
                  <small>
                    {item.completed_tasks || 0} / {item.total_tasks || 0} 项任务完成
                  </small>
                </button>
              ))}
            </div>
          ) : (
            <div className="panel">
              <Empty
                title={showArchived ? '暂时没有归档目标' : '从一个值得投入的目标开始'}
                description="例如提升英语能力、准备考试，或完成自己的项目。"
                action={
                  !showArchived && (
                    <Button onClick={() => workspace.setTaskEditor({ kind: 'goal' })}>
                      <Plus size={17} />
                      创建第一个目标
                    </Button>
                  )
                }
              />
            </div>
          )}
          {showArchived &&
            workspace.tasks.some((task) => task.kind === 'task' && !!task.archived_at) && (
              <div className="panel">
                <SectionTitle title="已归档的独立任务" />
                {workspace.tasks
                  .filter((task) => task.kind === 'task' && !!task.archived_at)
                  .map((task) => (
                    <TaskRow key={task.id} task={task} showArchive />
                  ))}
              </div>
            )}
        </>
      )}
    </div>
  );
}
