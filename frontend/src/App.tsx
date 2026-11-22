import { Component, useState } from 'react';
import type { ErrorInfo, ReactNode } from 'react';
import {
  ArrowUpRight,
  BookOpen,
  CalendarDays,
  ChartNoAxesCombined,
  ChevronRight,
  CircleHelp,
  LayoutDashboard,
  Menu,
  RefreshCw,
  Settings2,
  Sprout,
  Timer,
  X,
} from 'lucide-react';
import { useWorkspace } from './app/Workspace';
import { Button, ErrorBox } from './components/ui';
import { OverviewPage } from './features/OverviewPage';
import { PlanningPage } from './features/planning/PlanningPage';
import { TaskDialog } from './features/planning/TaskDialog';
import { FocusPage } from './features/focus/FocusPage';
import { MemoryPage } from './features/memory/MemoryPage';
import { CardDialog } from './features/memory/CardDialog';
import { ReportsPage } from './features/reports/ReportsPage';
import { SettingsPage } from './features/SettingsPage';
import { clockText } from './lib/time';
import type { Page } from './lib/types';

const navigation = [
  { id: 'overview', title: '学习总览', note: '看见今天，也看见积累', icon: LayoutDashboard },
  { id: 'planning', title: '目标与计划', note: '把想做的事，变成清晰的下一步', icon: CalendarDays },
  { id: 'focus', title: '专注时刻', note: '为重要的事，留一段完整的时间', icon: Timer },
  { id: 'memory', title: '词汇记忆', note: '在合适的时候，与单词再见一面', icon: BookOpen },
  { id: 'reports', title: '学习报表', note: '让每一份投入，都有迹可循', icon: ChartNoAxesCombined },
] as const;

export function App() {
  const workspace = useWorkspace();
  const [menu, setMenu] = useState(false);
  const current = navigation.find((item) => item.id === workspace.page) || {
    title: '偏好设置',
    note: '建立属于自己的学习节奏',
  };
  function navigate(page: Page) {
    workspace.navigate(page);
    setMenu(false);
  }
  const date = new Intl.DateTimeFormat('zh-CN', {
    timeZone: workspace.profile.timezone,
    month: 'long',
    day: 'numeric',
    weekday: 'long',
  }).format(new Date(workspace.now));
  return (
    <div className="app-shell">
      <a className="skip-link" href="#main-content">
        跳到主要内容
      </a>
      {menu && (
        <button className="sidebar-backdrop" aria-label="关闭导航" onClick={() => setMenu(false)} />
      )}
      <aside className={`sidebar ${menu ? 'is-open' : ''}`} aria-label="主要导航">
        <a className="brand" href="#/overview" onClick={() => setMenu(false)}>
          <span className="brand-mark">
            <Sprout size={25} strokeWidth={1.8} />
          </span>
          <div>
            <strong>StudyFlow</strong>
            <small>个人智能学习工作台</small>
          </div>
        </a>
        <button
          className="icon-button mobile-close"
          aria-label="关闭菜单"
          onClick={() => setMenu(false)}
        >
          <X size={20} />
        </button>
        <p className="nav-label">学习空间</p>
        <nav>
          {navigation.map((item) => (
            <button
              key={item.id}
              className={`nav-item ${workspace.page === item.id ? 'active' : ''}`}
              aria-current={workspace.page === item.id ? 'page' : undefined}
              onClick={() => navigate(item.id)}
            >
              <item.icon size={19} />
              <span>{item.title}</span>
              {item.id === 'memory' && workspace.dueCount > 0 && (
                <small>{workspace.dueCount}</small>
              )}
              {workspace.page === item.id && <ChevronRight size={15} className="nav-arrow" />}
            </button>
          ))}
        </nav>
        <div className="sidebar-bottom">
          {workspace.focus || workspace.rest ? (
            <button className="sidebar-focus" onClick={() => navigate('focus')}>
              <span className="state-dot" />
              <span>
                {workspace.rest
                  ? '休息中'
                  : workspace.focus?.status === 'paused'
                    ? '专注已暂停'
                    : '正在专注'}
                <strong>{clockText(workspace.remaining)}</strong>
              </span>
              <ArrowUpRight size={18} />
            </button>
          ) : (
            <div className="sidebar-tip">
              <Sprout size={22} />
              <p>
                每天一点，
                <br />
                让成长自然发生。
              </p>
            </div>
          )}
          <button
            className={`nav-item ${workspace.page === 'settings' ? 'active' : ''}`}
            onClick={() => navigate('settings')}
            aria-current={workspace.page === 'settings' ? 'page' : undefined}
          >
            <Settings2 size={19} />
            <span>偏好设置</span>
          </button>
          <div className="local-label">
            <span className="state-dot" />
            本地工作空间<span>v0.4</span>
          </div>
        </div>
      </aside>
      <div className="main-shell">
        <header className="topbar">
          <div className="breadcrumb">
            <button
              className="icon-button menu-button"
              aria-label="打开导航"
              onClick={() => setMenu(true)}
            >
              <Menu size={21} />
            </button>
            <span>我的学习空间</span>
            <ChevronRight size={14} />
            <strong>{current.title}</strong>
          </div>
          <div className="topbar-right">
            <span className="today-label">{date}</span>
            <button
              className="avatar"
              aria-label="个人偏好设置"
              onClick={() => navigate('settings')}
            >
              {workspace.profile.display_name.slice(0, 1)}
            </button>
          </div>
        </header>
        <main id="main-content" tabIndex={-1}>
          <div className="page-heading">
            <div>
              <h1>{current.title}</h1>
              <p>{current.note}</p>
            </div>
            <span className="workspace-tag">
              <span className="state-dot" />
              属于你的学习节奏
            </span>
          </div>
          {workspace.error && (
            <ErrorBox>
              <span>暂时无法同步记录：{workspace.error}</span>
              <Button variant="ghost" onClick={() => void workspace.reload().catch(() => {})}>
                <RefreshCw size={15} />
                重新连接
              </Button>
            </ErrorBox>
          )}
          {workspace.loading ? (
            <div className="initial-loading" role="status">
              <Sprout size={35} />
              <h2>正在打开你的学习空间</h2>
              <p>整理任务、词汇与专注记录…</p>
            </div>
          ) : workspace.page === 'overview' ? (
            <OverviewPage />
          ) : workspace.page === 'planning' ? (
            <PlanningPage />
          ) : workspace.page === 'focus' ? (
            <FocusPage />
          ) : workspace.page === 'memory' ? (
            <MemoryPage />
          ) : workspace.page === 'reports' ? (
            <ReportsPage />
          ) : (
            <SettingsPage />
          )}
          <footer className="page-footer">
            <span>StudyFlow · 让学习有方向，让投入被看见</span>
            <button onClick={() => navigate('settings')}>
              <CircleHelp size={14} />
              设置与帮助
            </button>
          </footer>
        </main>
      </div>
      {workspace.taskEditor && (
        <TaskDialog
          key={
            workspace.taskEditor.task?.id ||
            `${workspace.taskEditor.kind}-${workspace.taskEditor.parentId || 0}`
          }
        />
      )}
      {workspace.wordEditor && (
        <CardDialog key={workspace.wordEditor === 'new' ? 'new' : workspace.wordEditor.id} />
      )}
    </div>
  );
}

export class AppErrorBoundary extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false };
  static getDerivedStateFromError() {
    return { failed: true };
  }
  componentDidCatch(_error: Error, _info: ErrorInfo) {
    /* Do not log personal records or model configuration. */
  }
  render() {
    return this.state.failed ? (
      <div className="fatal-error">
        <Sprout size={36} />
        <h1>页面暂时遇到问题</h1>
        <p>已保存的记录仍在本机，可以刷新后继续。</p>
        <Button onClick={() => location.reload()}>重新打开学习空间</Button>
      </div>
    ) : (
      this.props.children
    );
  }
}
