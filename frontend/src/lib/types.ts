export type Page = 'overview' | 'planning' | 'focus' | 'memory' | 'reports' | 'settings';
export interface Profile {
  id: number;
  display_name: string;
  timezone: string;
  focus_seconds: number;
  rest_seconds: number;
  theme: 'light' | 'dark';
  auto_cycle: boolean;
}
export interface Plan {
  id: number;
  task_id: number;
  plan_date: string;
  title_snapshot: string;
  estimated_seconds_snapshot: number;
  status: 'planned' | 'completed' | 'cancelled';
  completed_at: number | null;
  completion_time_known: boolean;
  overdue?: boolean;
}
export interface Task {
  id: number;
  parent_id: number | null;
  kind: 'goal' | 'phase' | 'task';
  title: string;
  description: string;
  notes: string;
  status: 'todo' | 'in_progress' | 'done';
  priority: 'none' | 'low' | 'medium' | 'high';
  sort_order: number;
  estimated_seconds: number;
  archived_at: number | null;
  completed_at: number | null;
  scheduled_plan?: Plan | null;
  progress?: number | null;
  task_progress?: number | null;
  total_tasks?: number;
  completed_tasks?: number;
  legacy_metadata?: Record<string, unknown>;
}
export interface Focus {
  id: number;
  task_id: number;
  plan_id: number | null;
  target_seconds: number;
  status: 'running' | 'paused' | 'completed' | 'interrupted';
  elapsed_ms: number;
  remaining_ms: number;
  server_time: number;
  started_at: number;
  ended_at: number | null;
}
export interface Card {
  id: number;
  word: string;
  meaning: string;
  example: string;
  due_at: number;
  interval_days: number;
  repetitions: number;
  ease_factor: number;
  version: number;
}
export interface Mistake {
  card: Card;
  review: { id: number; grade: number; reviewed_at: number; answer_text: string | null };
}
export interface DailyReport {
  date: string;
  timezone: string;
  planned_count: number;
  completed_on_time_count: number;
  completion_time_unknown_count: number;
  completion_rate: number | null;
  cancelled_count: number;
  focus_ms: number;
  tracked_focus_ms: number;
  legacy_focus_ms: number;
  completed_pomodoros: number;
  legacy_pomodoros: number;
  total_pomodoros: number;
  review_count: number;
  correct_review_count: number;
  review_accuracy: number | null;
  practice_review_count: number;
  focus_by_task: { task_id: number; focus_ms: number }[];
}
export interface WeeklyReport {
  week_start: string;
  timezone: string;
  days: DailyReport[];
  totals: Omit<DailyReport, 'date' | 'timezone' | 'focus_by_task'>;
}
export interface MemoryOutput {
  title: string;
  entries: {
    card_id: number;
    word: string;
    sentence: string;
    translation: string;
    memory_tip: string;
  }[];
  story: { english: string; chinese: string };
}
export interface ReviewOutput {
  summary: string;
  observations: { metric: string; value: number | null; explanation: string }[];
  hypotheses: string[];
  suggestions: { action: string; basis_metrics: string[]; expected_benefit: string }[];
}
export interface AgentRun {
  id: number;
  kind: 'memory_context' | 'learning_review' | 'connection_test';
  status: 'running' | 'succeeded' | 'failed';
  started_at: number;
  finished_at: number | null;
  output: MemoryOutput | ReviewOutput | { message: string } | null;
  error_message: string | null;
  error_code: string | null;
  model: string;
  input_snapshot: { period?: string; start?: string; end?: string; [key: string]: unknown };
  usage: { total_tokens?: number };
}
export interface AIStatus {
  configured: boolean;
  model?: string;
  message: string;
  error_code?: string;
}
export interface List<T> {
  items: T[];
  total: number;
  limit: number;
  offset: number;
}
