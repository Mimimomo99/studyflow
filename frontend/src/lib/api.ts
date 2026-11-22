import type { List } from './types';

export class ApiError extends Error {
  code: string;
  status: number;
  runId?: number;
  constructor(message: string, code: string, status: number, runId?: number) {
    super(message);
    this.code = code;
    this.status = status;
    this.runId = runId;
  }
}
export function newKey() {
  return crypto.randomUUID();
}
async function request<T>(path: string, method = 'GET', body?: unknown, key?: string): Promise<T> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), path.startsWith('/ai/') ? 150000 : 20000);
  try {
    const response = await fetch(`/api/v1${path}`, {
      method,
      signal: controller.signal,
      headers: {
        ...(body !== undefined ? { 'Content-Type': 'application/json' } : {}),
        ...(key ? { 'Idempotency-Key': key } : {}),
      },
      ...(body !== undefined ? { body: JSON.stringify(body) } : {}),
    });
    const data = await response.json().catch(() => null);
    if (!response.ok)
      throw new ApiError(
        data?.error?.message || '操作未能完成，请稍后重试。',
        data?.error?.code || 'HTTP_ERROR',
        response.status,
        data?.error?.details?.run_id,
      );
    return data as T;
  } catch (error) {
    if (error instanceof ApiError) throw error;
    throw new ApiError(
      controller.signal.aborted
        ? '等待响应超时，请刷新后确认操作结果。'
        : '暂时连接不到本地服务，请确认启动脚本正在运行。',
      'NETWORK_ERROR',
      0,
    );
  } finally {
    clearTimeout(timer);
  }
}
export const api = {
  get: <T>(path: string) => request<T>(path),
  post: <T>(path: string, body: unknown = {}, key: string = newKey()) =>
    request<T>(path, 'POST', body, key),
  patch: <T>(path: string, body: unknown) => request<T>(path, 'PATCH', body),
};
export async function all<T>(path: string): Promise<T[]> {
  const items: T[] = [];
  for (let offset = 0; ; offset += 200) {
    const result = await api.get<List<T>>(
      `${path}${path.includes('?') ? '&' : '?'}limit=200&offset=${offset}`,
    );
    items.push(...result.items);
    if (items.length >= result.total || !result.items.length) return items;
  }
}
export function message(error: unknown) {
  return error instanceof Error ? error.message : '操作失败，请稍后再试。';
}
