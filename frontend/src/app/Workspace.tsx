import { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react';
import type { ReactNode } from 'react';
import { all, api, ApiError, message, newKey } from '../lib/api';
import { today, weekStart } from '../lib/time';
import type {
  AgentRun,
  AIStatus,
  Card,
  DailyReport,
  Focus,
  List,
  Page,
  Plan,
  Profile,
  Task,
  WeeklyReport,
} from '../lib/types';

export interface TaskEditor {
  task?: Task;
  kind: Task['kind'];
  parentId?: number;
  date?: string;
}
interface Rest {
  id: string;
  deadline: number;
  taskId: number;
  planId: number | null;
  cycle: boolean;
}
interface PendingAI {
  kind: AgentRun['kind'];
  body: unknown;
  key: string;
}
interface Workspace {
  profile: Profile;
  tasks: Task[];
  plans: Plan[];
  daily: DailyReport | null;
  weekly: WeeklyReport | null;
  wordCount: number;
  dueCount: number;
  mistakeCount: number;
  aiStatus: AIStatus | null;
  runs: AgentRun[];
  loading: boolean;
  error: string;
  now: number;
  day: string;
  page: Page;
  navigate: (page: Page) => void;
  reload: () => Promise<void>;
  notify: (text: string, error?: boolean) => void;
  taskEditor: TaskEditor | null;
  setTaskEditor: (value: TaskEditor | null) => void;
  wordEditor: Card | 'new' | null;
  setWordEditor: (value: Card | 'new' | null) => void;
  focus: Focus | null;
  remaining: number;
  busyFocus: boolean;
  rest: Rest | null;
  selectedTask: number | null;
  selectTask: (id: number | null) => void;
  startFocus: (taskId: number, seconds?: number, planId?: number | null) => Promise<void>;
  focusAction: (action: 'pause' | 'resume' | 'interrupt') => Promise<void>;
  startRest: () => void;
  skipRest: () => void;
  pendingAI: PendingAI | null;
  generate: (kind: AgentRun['kind'], body?: unknown) => Promise<AgentRun>;
  aiError: string;
  retryAI: () => Promise<AgentRun>;
  refreshRuns: () => Promise<void>;
}
const Context = createContext<Workspace | null>(null);
const pages: Page[] = ['overview', 'planning', 'focus', 'memory', 'reports', 'settings'];
function readPage(): Page {
  const key = location.hash.replace(/^#\/?/, '') as Page;
  return pages.includes(key) ? key : 'overview';
}
function readRest(): Rest | null {
  try {
    const value = JSON.parse(localStorage.getItem('studyflow-rest') || 'null');
    return value &&
      typeof value.deadline === 'number' &&
      value.deadline > Date.now() &&
      typeof value.id === 'string' &&
      typeof value.taskId === 'number'
      ? value
      : null;
  } catch {
    return null;
  }
}

export function WorkspaceProvider({ children }: { children: ReactNode }) {
  const [profile, setProfile] = useState<Profile>({
    id: 1,
    display_name: '本地用户',
    timezone: 'Asia/Shanghai',
    focus_seconds: 1500,
    rest_seconds: 300,
    theme: 'light',
    auto_cycle: false,
  });
  const profileRef = useRef(profile);
  profileRef.current = profile;
  const [tasks, setTasks] = useState<Task[]>([]),
    [plans, setPlans] = useState<Plan[]>([]);
  const [daily, setDaily] = useState<DailyReport | null>(null),
    [weekly, setWeekly] = useState<WeeklyReport | null>(null);
  const [wordCount, setWordCount] = useState(0),
    [dueCount, setDueCount] = useState(0),
    [mistakeCount, setMistakeCount] = useState(0);
  const [aiStatus, setAIStatus] = useState<AIStatus | null>(null),
    [runs, setRuns] = useState<AgentRun[]>([]);
  const [loading, setLoading] = useState(true),
    [error, setError] = useState(''),
    [now, setNow] = useState(Date.now());
  const [page, setPage] = useState<Page>(readPage),
    [taskEditor, setTaskEditor] = useState<TaskEditor | null>(null);
  const [wordEditor, setWordEditor] = useState<Card | 'new' | null>(null);
  const [toasts, setToasts] = useState<{ id: string; text: string; error: boolean }[]>([]);
  const notify = useCallback((text: string, failure = false) => {
    const id = newKey();
    setToasts((items) => [...items.slice(-2), { id, text, error: failure }]);
    setTimeout(() => setToasts((items) => items.filter((item) => item.id !== id)), 5000);
  }, []);
  const loadSequence = useRef(0);
  const reload = useCallback(async () => {
    const sequence = ++loadSequence.current;
    try {
      const user = await api.get<Profile>('/settings');
      const day = today(user.timezone);
      const [taskRows, planRows, report, week, words, due, wrong, model, history] =
        await Promise.all([
          all<Task>('/tasks?include_archived=true'),
          all<Plan>(`/plans?date=${day}`),
          api.get<DailyReport>(`/reports/daily?date=${day}`),
          api.get<WeeklyReport>(`/reports/weekly?week_start=${weekStart(day)}`),
          api.get<List<Card>>('/vocabulary?limit=1'),
          api.get<List<Card>>('/reviews/due?limit=1'),
          api.get<List<unknown>>('/reviews/mistakes?limit=1'),
          api.get<AIStatus>('/ai/status'),
          api.get<List<AgentRun>>('/ai/runs?limit=20'),
        ]);
      if (sequence !== loadSequence.current) return;
      setProfile(user);
      setTasks(taskRows);
      setPlans(planRows);
      setDaily(report);
      setWeekly(week);
      setWordCount(words.total);
      setDueCount(due.total);
      setMistakeCount(wrong.total);
      setAIStatus(model);
      setRuns(history.items);
      setError('');
    } catch (err) {
      if (sequence === loadSequence.current) setError(message(err));
      throw err;
    } finally {
      if (sequence === loadSequence.current) setLoading(false);
    }
  }, []);
  useEffect(() => {
    void reload().catch(() => {});
  }, [reload]);
  useEffect(() => {
    document.documentElement.dataset.theme = profile.theme;
  }, [profile.theme]);
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 500);
    return () => clearInterval(timer);
  }, []);
  useEffect(() => {
    const changed = () => setPage(readPage());
    window.addEventListener('hashchange', changed);
    return () => window.removeEventListener('hashchange', changed);
  }, []);
  const navigate = useCallback((value: Page) => {
    location.hash = `/${value}`;
    setPage(value);
    window.scrollTo({ top: 0 });
  }, []);
  const day = today(profile.timezone);
  const loadedDay = useRef(day);
  useEffect(() => {
    if (loadedDay.current !== day) {
      loadedDay.current = day;
      void reload().catch(() => {});
    }
  }, [day, reload]);

  const [focus, setFocus] = useState<Focus | null>(null),
    focusRef = useRef<Focus | null>(null);
  const [receivedAt, setReceivedAt] = useState(Date.now()),
    [busyFocus, setBusyFocus] = useState(false);
  const busyFocusRef = useRef(false),
    seenCompletions = useRef(new Set<number>()),
    focusSequence = useRef(0);
  const [selectedTask, selectTask] = useState<number | null>(null),
    [rest, setRest] = useState<Rest | null>(readRest);
  const lastTask = useRef<{ id: number; planId: number | null } | null>(null);
  const saveRest = useCallback((value: Rest | null) => {
    setRest(value);
    try {
      if (value) localStorage.setItem('studyflow-rest', JSON.stringify(value));
      else localStorage.removeItem('studyflow-rest');
    } catch {
      /* Countdown remains available in memory. */
    }
  }, []);
  const beginRest = useCallback(
    (taskId: number, planId: number | null) => {
      saveRest({
        id: newKey(),
        deadline: Date.now() + profileRef.current.rest_seconds * 1000,
        taskId,
        planId,
        cycle: profileRef.current.auto_cycle,
      });
    },
    [saveRest],
  );
  const assignFocus = useCallback(
    (value: Focus | null) => {
      focusRef.current = value;
      setFocus(value);
      setReceivedAt(Date.now());
      if (value) {
        saveRest(null);
        selectTask(value.task_id);
        lastTask.current = { id: value.task_id, planId: value.plan_id };
      }
    },
    [saveRest],
  );
  const syncFocus = useCallback(async () => {
    const sequence = ++focusSequence.current;
    const result = await api.get<{ session: Focus | null }>('/focus-sessions/active');
    if (sequence !== focusSequence.current || busyFocusRef.current) return;
    const previous = focusRef.current;
    assignFocus(result.session);
    if (
      previous &&
      previous.id !== result.session?.id &&
      !seenCompletions.current.has(previous.id)
    ) {
      seenCompletions.current.add(previous.id);
      const finished = await api.get<Focus>(`/focus-sessions/${previous.id}`);
      if (finished.status === 'completed') {
        notify('这一轮专注完成了，给自己一点休息时间。');
        if (!result.session && profileRef.current.auto_cycle)
          beginRest(finished.task_id, finished.plan_id);
      }
      void reload().catch(() => {});
    }
  }, [assignFocus, beginRest, notify, reload]);
  useEffect(() => {
    let pending = false;
    const poll = async () => {
      if (pending || busyFocusRef.current) return;
      pending = true;
      try {
        await syncFocus();
      } catch {
        /* Visible mutations and initial load report connectivity errors. */
      } finally {
        pending = false;
      }
    };
    void poll();
    const timer = setInterval(() => void poll(), 1000);
    const visible = () => {
      if (!document.hidden) void poll();
    };
    document.addEventListener('visibilitychange', visible);
    return () => {
      clearInterval(timer);
      document.removeEventListener('visibilitychange', visible);
    };
  }, [syncFocus]);
  const startFocus = useCallback(
    async (taskId: number, seconds?: number, planId?: number | null) => {
      if (busyFocusRef.current) return;
      busyFocusRef.current = true;
      setBusyFocus(true);
      ++focusSequence.current;
      try {
        const result = await api.post<Focus>('/focus-sessions', {
          task_id: taskId,
          ...(seconds ? { target_seconds: seconds } : {}),
          ...(planId ? { plan_id: planId } : {}),
        });
        assignFocus(result);
        saveRest(null);
        notify('专注已开始，今天的投入会自动记录。');
        void reload().catch(() => {});
      } catch (err) {
        notify(message(err), true);
        throw err;
      } finally {
        busyFocusRef.current = false;
        setBusyFocus(false);
      }
    },
    [assignFocus, saveRest, notify, reload],
  );
  const focusAction = useCallback(
    async (action: 'pause' | 'resume' | 'interrupt') => {
      const current = focusRef.current;
      if (!current || busyFocusRef.current) return;
      busyFocusRef.current = true;
      setBusyFocus(true);
      ++focusSequence.current;
      try {
        const result = await api.post<Focus>(`/focus-sessions/${current.id}/${action}`);
        if (action === 'interrupt') {
          seenCompletions.current.add(current.id);
          assignFocus(null);
          notify('本轮已结束，投入的专注时长已保留。');
        } else assignFocus(result);
        void reload().catch(() => {});
      } catch (err) {
        notify(message(err), true);
        throw err;
      } finally {
        busyFocusRef.current = false;
        setBusyFocus(false);
      }
    },
    [assignFocus, notify, reload],
  );
  const endingRest = useRef(false);
  useEffect(() => {
    if (!rest || now < rest.deadline || endingRest.current) return;
    endingRest.current = true;
    saveRest(null);
    notify('休息结束，可以开始下一轮了。');
    if (rest.cycle)
      void startFocus(rest.taskId, undefined, rest.planId)
        .catch(() => {})
        .finally(() => {
          endingRest.current = false;
        });
    else endingRest.current = false;
  }, [rest, now, saveRest, startFocus, notify]);
  const startRest = () => {
    const selected = lastTask.current || (selectedTask ? { id: selectedTask, planId: null } : null);
    if (selected && !focus) beginRest(selected.id, selected.planId);
    else if (!focus)
      saveRest({
        id: newKey(),
        deadline: Date.now() + profile.rest_seconds * 1000,
        taskId: 0,
        planId: null,
        cycle: false,
      });
  };

  const [pendingAI, setPendingAI] = useState<PendingAI | null>(null),
    [aiError, setAIError] = useState('');
  const aiBusy = useRef(false),
    lastAI = useRef<PendingAI | null>(null),
    uncertainAI = useRef(false);
  const refreshRuns = useCallback(async () => {
    const result = await api.get<List<AgentRun>>('/ai/runs?limit=20');
    setRuns(result.items);
  }, []);
  const runAI = useCallback(
    async (job: PendingAI) => {
      if (aiBusy.current) throw new Error('已有内容正在生成，请稍候。');
      aiBusy.current = true;
      lastAI.current = job;
      setPendingAI(job);
      setAIError('');
      try {
        const path =
          job.kind === 'connection_test'
            ? '/ai/test'
            : job.kind === 'memory_context'
              ? '/ai/memory-context'
              : '/ai/learning-review';
        const result = await api.post<AgentRun>(path, job.body, job.key);
        uncertainAI.current = false;
        setRuns((items) => [result, ...items.filter((item) => item.id !== result.id)].slice(0, 20));
        notify(
          job.kind === 'connection_test' ? '模型连接成功。' : '内容已生成，并保存在智能记录中。',
        );
        return result;
      } catch (err) {
        uncertainAI.current = err instanceof ApiError && err.status === 0;
        setAIError(message(err));
        notify(message(err), true);
        throw err;
      } finally {
        aiBusy.current = false;
        setPendingAI(null);
        void refreshRuns().catch(() => {});
      }
    },
    [notify, refreshRuns],
  );
  const generate = (kind: AgentRun['kind'], body: unknown = {}) =>
    runAI({ kind, body, key: newKey() });
  const retryAI = () => {
    if (!lastAI.current) return Promise.reject(new Error('请先选择要生成的内容。'));
    return runAI({ ...lastAI.current, key: uncertainAI.current ? lastAI.current.key : newKey() });
  };
  const hasRunning = runs.some((run) => run.status === 'running');
  useEffect(() => {
    if (!pendingAI && !hasRunning) return;
    const timer = setInterval(() => {
      void refreshRuns().catch(() => {});
    }, 3000);
    return () => clearInterval(timer);
  }, [pendingAI, hasRunning, refreshRuns]);
  const remaining = rest
    ? Math.max(0, rest.deadline - now)
    : focus
      ? Math.max(0, focus.remaining_ms - (focus.status === 'running' ? now - receivedAt : 0))
      : 0;
  return (
    <Context.Provider
      value={{
        profile,
        tasks,
        plans,
        daily,
        weekly,
        wordCount,
        dueCount,
        mistakeCount,
        aiStatus,
        runs,
        loading,
        error,
        now,
        day,
        page,
        navigate,
        reload,
        notify,
        taskEditor,
        setTaskEditor,
        wordEditor,
        setWordEditor,
        focus,
        remaining,
        busyFocus,
        rest,
        selectedTask,
        selectTask,
        startFocus,
        focusAction,
        startRest,
        skipRest: () => saveRest(null),
        pendingAI,
        generate,
        aiError,
        retryAI,
        refreshRuns,
      }}
    >
      {children}
      <div className="toast-stack" aria-live="polite">
        {toasts.map((toast) => (
          <div
            key={toast.id}
            className={`toast ${toast.error ? 'toast-error' : ''}`}
            role={toast.error ? 'alert' : 'status'}
          >
            {toast.text}
            <button
              aria-label="关闭提示"
              onClick={() => setToasts((items) => items.filter((item) => item.id !== toast.id))}
            >
              ×
            </button>
          </div>
        ))}
      </div>
    </Context.Provider>
  );
}
export function useWorkspace() {
  const value = useContext(Context);
  if (!value) throw new Error('Workspace is missing');
  return value;
}
export function taskIsActive(task: Task, tasks: Task[]) {
  if (task.archived_at) return false;
  let parent = tasks.find((item) => item.id === task.parent_id);
  while (parent) {
    if (parent.archived_at) return false;
    parent = tasks.find((item) => item.id === parent!.parent_id);
  }
  return true;
}
