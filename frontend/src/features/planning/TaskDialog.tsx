import { useRef, useState } from 'react';
import type { FormEvent } from 'react';
import { useWorkspace, taskIsActive } from '../../app/Workspace';
import { Button, Dialog, ErrorBox } from '../../components/ui';
import { api, message, newKey } from '../../lib/api';
import type { Task } from '../../lib/types';

export function TaskDialog() {
  const workspace = useWorkspace();
  const editor = workspace.taskEditor!;
  const task = editor.task,
    kind = editor.kind;
  const label = kind === 'goal' ? '目标' : kind === 'phase' ? '阶段' : '任务';
  const [title, setTitle] = useState(task?.title || '');
  const [description, setDescription] = useState(task?.description || '');
  const [notes, setNotes] = useState(task?.notes || '');
  const [priority, setPriority] = useState(task?.priority || 'none');
  const [parent, setParent] = useState(String(task?.parent_id || editor.parentId || ''));
  const [minutes, setMinutes] = useState(
    String((task?.estimated_seconds || workspace.profile.focus_seconds) / 60),
  );
  const [planned, setPlanned] = useState(!!(task?.scheduled_plan || editor.date));
  const [date, setDate] = useState(task?.scheduled_plan?.plan_date || editor.date || workspace.day);
  const [busy, setBusy] = useState(false),
    [error, setError] = useState('');
  const key = useRef(newKey());
  const parents = workspace.tasks.filter(
    (item) =>
      item.kind === (kind === 'phase' ? 'goal' : 'phase') && taskIsActive(item, workspace.tasks),
  );
  async function submit(event: FormEvent) {
    event.preventDefault();
    setError('');
    if (!title.trim()) return setError(`请填写${label}名称。`);
    if (kind === 'phase' && !parent) return setError('请选择这个阶段所属的目标。');
    if (
      kind === 'task' &&
      (!Number.isFinite(Number(minutes)) || Number(minutes) <= 0 || Number(minutes) > 525600)
    )
      return setError('预计用时需要填写有效的分钟数。');
    if (kind === 'task' && planned && !date) return setError('请选择执行日期。');
    if (
      kind === 'task' &&
      planned &&
      date < workspace.day &&
      date !== task?.scheduled_plan?.plan_date
    )
      return setError('新计划请选择今天或未来日期。');
    setBusy(true);
    const body = {
      title: title.trim(),
      description,
      notes,
      priority,
      parent_id: parent ? Number(parent) : null,
      estimated_seconds: kind === 'task' ? Math.round(Number(minutes) * 60) : 0,
      ...(kind === 'task' && task?.status !== 'done' ? { plan_date: planned ? date : null } : {}),
    };
    try {
      if (task) await api.patch<Task>(`/tasks/${task.id}`, body);
      else await api.post<Task>('/tasks', { ...body, kind }, key.current);
      await workspace.reload();
      workspace.notify(`${label}已保存。`);
      workspace.setTaskEditor(null);
    } catch (err) {
      setError(message(err));
    } finally {
      setBusy(false);
    }
  }
  return (
    <Dialog
      title={`${task ? '编辑' : '新建'}${label}`}
      description={
        kind === 'goal'
          ? '先确定方向，再拆成阶段与可执行的小任务。'
          : '把下一步写清楚，让开始变得更容易。'
      }
      busy={busy}
      onClose={() => workspace.setTaskEditor(null)}
    >
      <form onSubmit={submit} noValidate>
        <label className="field">
          {label}名称
          <input
            autoFocus
            aria-label={`${label}名称`}
            value={title}
            onChange={(event) => setTitle(event.target.value)}
            placeholder={
              kind === 'goal'
                ? '例如：三个月提升英语能力'
                : kind === 'phase'
                  ? '例如：巩固基础词汇'
                  : '例如：复习 30 个高频单词'
            }
            maxLength={300}
            disabled={busy}
          />
        </label>
        {kind !== 'goal' && (
          <label className="field">
            {kind === 'phase' ? '所属目标' : '所属阶段'}
            <select
              aria-label={kind === 'phase' ? '所属目标' : '所属阶段'}
              value={parent}
              onChange={(event) => setParent(event.target.value)}
              disabled={busy}
            >
              <option value="">{kind === 'phase' ? '请选择目标' : '独立任务（不归入阶段）'}</option>
              {parents.map((item) => (
                <option key={item.id} value={item.id}>
                  {kind === 'task'
                    ? `${workspace.tasks.find((goal) => goal.id === item.parent_id)?.title || ''} · `
                    : ''}
                  {item.title}
                </option>
              ))}
            </select>
          </label>
        )}
        {kind === 'goal' && (
          <label className="field">
            目标说明
            <textarea
              aria-label="目标说明"
              value={description}
              onChange={(event) => setDescription(event.target.value)}
              rows={3}
              placeholder="为什么想完成它？你希望达到什么状态？"
              disabled={busy}
            />
          </label>
        )}
        {kind === 'task' && (
          <>
            <div className="form-grid">
              <label className="field">
                预计用时（分钟）
                <input
                  aria-label="预计用时（分钟）"
                  type="number"
                  min="1"
                  max="525600"
                  value={minutes}
                  onChange={(event) => setMinutes(event.target.value)}
                  disabled={busy}
                />
              </label>
              <label className="field">
                优先级
                <select
                  aria-label="优先级"
                  value={priority}
                  onChange={(event) => setPriority(event.target.value as Task['priority'])}
                  disabled={busy}
                >
                  <option value="none">不设置</option>
                  <option value="low">低优先级</option>
                  <option value="medium">中优先级</option>
                  <option value="high">高优先级</option>
                </select>
              </label>
            </div>
            {task?.status !== 'done' && (
              <>
                <label className="check-label">
                  <input
                    type="checkbox"
                    checked={planned}
                    onChange={(event) => setPlanned(event.target.checked)}
                    disabled={busy}
                  />
                  安排执行日期
                </label>
                {planned && (
                  <label className="field">
                    执行日期
                    <input
                      aria-label="执行日期"
                      type="date"
                      value={date}
                      min={workspace.day}
                      onChange={(event) => setDate(event.target.value)}
                      disabled={busy}
                    />
                  </label>
                )}
              </>
            )}
          </>
        )}
        <label className="field">
          备注
          <textarea
            aria-label="备注"
            value={notes}
            onChange={(event) => setNotes(event.target.value)}
            rows={3}
            placeholder="需要准备的内容或给自己的提醒（可选）"
            disabled={busy}
          />
        </label>
        {error && <ErrorBox>{error}</ErrorBox>}
        <div className="dialog-actions">
          <Button
            type="button"
            variant="secondary"
            onClick={() => workspace.setTaskEditor(null)}
            disabled={busy}
          >
            取消
          </Button>
          <Button type="submit" busy={busy}>
            保存{label}
          </Button>
        </div>
      </form>
    </Dialog>
  );
}
