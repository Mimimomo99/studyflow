import { useEffect, useRef, useState } from 'react';
import {
  Check,
  Database,
  ExternalLink,
  FileUp,
  RefreshCw,
  Save,
  ShieldCheck,
  Sparkles,
} from 'lucide-react';
import { useWorkspace } from '../app/Workspace';
import { Button, ErrorBox, SectionTitle } from '../components/ui';
import { api, message, newKey } from '../lib/api';
import { timestamp } from '../lib/time';

export function SettingsPage() {
  const workspace = useWorkspace();
  const [name, setName] = useState(workspace.profile.display_name),
    [focus, setFocus] = useState(workspace.profile.focus_seconds / 60);
  const [rest, setRest] = useState(workspace.profile.rest_seconds / 60),
    [theme, setTheme] = useState(workspace.profile.theme);
  const [cycle, setCycle] = useState(workspace.profile.auto_cycle),
    [busy, setBusy] = useState(false),
    [error, setError] = useState('');
  const [source, setSource] = useState<'shiguang' | 'pomodoro'>('shiguang');
  const [backup, setBackup] = useState<{ name: string; data: unknown; summary: string } | null>(
      null,
    ),
    [importing, setImporting] = useState(false),
    [importError, setImportError] = useState('');
  const [importResult, setImportResult] = useState('');
  const fileRef = useRef<HTMLInputElement>(null),
    importKey = useRef(newKey());
  useEffect(() => {
    const profile = workspace.profile;
    setName(profile.display_name);
    setFocus(profile.focus_seconds / 60);
    setRest(profile.rest_seconds / 60);
    setTheme(profile.theme);
    setCycle(profile.auto_cycle);
  }, [workspace.profile]);
  async function save(event: React.FormEvent) {
    event.preventDefault();
    setError('');
    if (
      !name.trim() ||
      !Number.isInteger(focus) ||
      focus < 1 ||
      focus > 180 ||
      !Number.isInteger(rest) ||
      rest < 1 ||
      rest > 180
    )
      return setError('请填写称呼，专注与休息时长需为 1～180 的整数。');
    setBusy(true);
    try {
      await api.patch('/settings', {
        display_name: name.trim(),
        focus_seconds: focus * 60,
        rest_seconds: rest * 60,
        theme,
        auto_cycle: cycle,
      });
      await workspace.reload();
      workspace.notify('设置已保存，下轮专注会使用新的时长。');
    } catch (err) {
      setError(message(err));
    } finally {
      setBusy(false);
    }
  }
  async function read(file?: File) {
    setBackup(null);
    setImportError('');
    setImportResult('');
    importKey.current = newKey();
    if (!file) return;
    if (file.size > 5 * 1024 * 1024) return setImportError('文件超过 5 MB，请先拆分备份。');
    try {
      const data = JSON.parse(await file.text());
      if (!data || typeof data !== 'object' || Array.isArray(data))
        throw new Error('请选择有效的 JSON 备份对象。');
      if (source === 'shiguang' && (data.version !== 1 || !Array.isArray(data.goals)))
        throw new Error('这不是原计划工具的备份，需要 version: 1 和 goals 数组。');
      if (
        source === 'pomodoro' &&
        (!data.settings || !data.stats || typeof data.stats !== 'object')
      )
        throw new Error('这不是原番茄钟的备份，需要 settings 和 stats 字段。');
      setBackup({
        name: file.name,
        data,
        summary:
          source === 'shiguang'
            ? `${data.goals.length} 个目标，包含原有阶段和任务`
            : `${Object.keys(data.stats).length} 天历史汇总，以及番茄钟设置`,
      });
    } catch (err) {
      setImportError(
        err instanceof SyntaxError ? 'JSON 格式有误，请使用应用导出的完整备份。' : message(err),
      );
    }
  }
  async function importData() {
    if (!backup || importing) return;
    setImporting(true);
    setImportError('');
    try {
      const result = await api.post<{
        created_nodes?: number;
        skipped_existing_nodes?: number;
        imported_days?: number;
      }>(`/imports/${source}`, backup.data, importKey.current);
      await workspace.reload();
      setImportResult(
        source === 'shiguang'
          ? `导入完成：新增 ${result.created_nodes || 0} 项，跳过 ${result.skipped_existing_nodes || 0} 项已有内容。`
          : '导入完成：历史汇总与番茄钟设置已保存。',
      );
      setBackup(null);
      if (fileRef.current) fileRef.current.value = '';
      workspace.notify('备份已导入。');
    } catch (err) {
      setImportError(message(err));
    } finally {
      setImporting(false);
    }
  }
  const connection = workspace.runs.find((run) => run.kind === 'connection_test');
  return (
    <div className="settings-layout">
      <div className="page-stack">
        <section className="panel">
          <SectionTitle
            title="按自己的节奏学习"
            note="设置保存在本机数据库中，刷新页面后依然有效。"
          />
          <form className="form-stack" onSubmit={(event) => void save(event)} noValidate>
            <label className="field">
              怎么称呼你
              <input
                value={name}
                onChange={(event) => setName(event.target.value)}
                maxLength={100}
                required
              />
            </label>
            <div className="form-grid">
              <label className="field">
                默认专注（分钟）
                <input
                  type="number"
                  min="1"
                  max="180"
                  value={focus || ''}
                  onChange={(event) => setFocus(Number(event.target.value))}
                />
              </label>
              <label className="field">
                默认休息（分钟）
                <input
                  type="number"
                  min="1"
                  max="180"
                  value={rest || ''}
                  onChange={(event) => setRest(Number(event.target.value))}
                />
              </label>
            </div>
            <label className="field">
              页面主题
              <select
                aria-label="页面主题"
                value={theme}
                onChange={(event) => setTheme(event.target.value as 'light' | 'dark')}
              >
                <option value="light">浅色 · 清晰明亮</option>
                <option value="dark">深色 · 安静专注</option>
              </select>
            </label>
            <label className="check-field">
              <input
                type="checkbox"
                checked={cycle}
                onChange={(event) => setCycle(event.target.checked)}
              />
              <span>
                <strong>自动进入休息与下一轮</strong>
                <small>
                  本轮完成后开始休息；休息结束后，继续同一个待完成任务。需保持页面打开。
                </small>
              </span>
            </label>
            <p className="field-note">当前统计时区：{workspace.profile.timezone}</p>
            {error && <ErrorBox>{error}</ErrorBox>}
            <div>
              <Button type="submit" busy={busy}>
                <Save size={17} />
                保存设置
              </Button>
            </div>
          </form>
        </section>
        <section className="panel">
          <SectionTitle
            title="迁移原来的学习记录"
            note="从旧工具导出 JSON 备份，在这里继续积累。"
          />
          <div className="form-stack">
            <label className="field">
              备份来源
              <select
                aria-label="备份来源"
                value={source}
                disabled={importing}
                onChange={(event) => {
                  setSource(event.target.value as typeof source);
                  setBackup(null);
                  setImportError('');
                  setImportResult('');
                  if (fileRef.current) fileRef.current.value = '';
                }}
              >
                <option value="shiguang">原计划管理工具</option>
                <option value="pomodoro">原番茄钟</option>
              </select>
            </label>
            <label className="file-picker">
              <FileUp size={24} />
              <strong>选择 JSON 备份文件</strong>
              <span>
                {source === 'shiguang'
                  ? '在旧应用「导入 / 导出」中导出的文件'
                  : '原番茄钟的 settings.json 文件'}
              </span>
              <input
                ref={fileRef}
                type="file"
                accept=".json,application/json"
                aria-label="选择 JSON 备份文件"
                disabled={importing}
                onChange={(event) => void read(event.target.files?.[0])}
              />
            </label>
            {backup && (
              <div className="import-preview">
                <strong>{backup.name}</strong>
                <p>{backup.summary}</p>
                <p>
                  {source === 'shiguang'
                    ? '按旧记录标识合并，已有目标和任务会保留。缺少的历史完成时间会标记为未知。'
                    : '导入会更新当前番茄钟设置，并按日期替换同来源的旧汇总；应用内专注明细会保留。'}
                </p>
                <Button busy={importing} onClick={() => void importData()}>
                  <Database size={16} />
                  确认导入备份
                </Button>
              </div>
            )}
            {importError && <ErrorBox>{importError}</ErrorBox>}
            {importResult && (
              <div className="success-box" role="status">
                <Check size={17} />
                {importResult}
              </div>
            )}
          </div>
        </section>
      </div>
      <aside className="page-stack">
        <section className="panel model-settings">
          <span className="callout-icon">
            <Sparkles size={23} />
          </span>
          <h2>智能学习助手</h2>
          <p>用错题生成双语助记，用学习记录生成复盘建议。</p>
          <span className={`tag ${workspace.aiStatus?.configured ? 'tag-green' : ''}`}>
            <span className="state-dot" />
            {workspace.aiStatus?.configured ? 'API 配置已就绪' : '等待配置'}
          </span>
          {workspace.aiStatus?.model && (
            <div className="model-name">
              <span>当前模型</span>
              <strong>{workspace.aiStatus.model}</strong>
            </div>
          )}
          <p className="field-note">
            API Key 从本机后端配置读取。保存配置后，刷新状态即可测试连接。
          </p>
          <div className="inline-actions">
            <Button
              variant="secondary"
              busy={workspace.pendingAI?.kind === 'connection_test'}
              disabled={
                !workspace.aiStatus?.configured ||
                !!workspace.pendingAI ||
                workspace.runs.some((run) => run.status === 'running')
              }
              onClick={() => void workspace.generate('connection_test').catch(() => {})}
            >
              测试模型连接
            </Button>
            <Button variant="ghost" onClick={() => void workspace.reload().catch(() => {})}>
              <RefreshCw size={15} />
              刷新状态
            </Button>
          </div>
          {connection && (
            <p
              className={connection.status === 'failed' ? 'error-text' : 'field-note'}
              role="status"
            >
              {connection.status === 'succeeded'
                ? `连接成功 · ${timestamp(connection.started_at, workspace.profile.timezone)}`
                : connection.status === 'running'
                  ? '正在测试连接…'
                  : connection.error_message || '连接失败，请检查配置。'}
            </p>
          )}
        </section>
        <div className="gentle-note">
          <ShieldCheck size={22} />
          <h3>你的记录，保存在本机</h3>
          <p>
            任务、专注与词汇保存在 SQLite
            数据库。使用智能功能时，会把相关的错题或报表数据发送给你配置的模型服务。
          </p>
        </div>
        <a className="developer-link" href="/docs" target="_blank" rel="noreferrer">
          <ExternalLink size={15} />
          开发者 API 文档
        </a>
      </aside>
    </div>
  );
}
