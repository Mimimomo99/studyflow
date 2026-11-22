export function today(timezone = 'Asia/Shanghai') {
  const parts = new Intl.DateTimeFormat('en-CA', {
    timeZone: timezone,
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  }).formatToParts(new Date());
  const get = (type: string) => parts.find((part) => part.type === type)?.value;
  return `${get('year')}-${get('month')}-${get('day')}`;
}
export function shiftDay(day: string, count: number) {
  const date = new Date(`${day}T12:00:00Z`);
  date.setUTCDate(date.getUTCDate() + count);
  return date.toISOString().slice(0, 10);
}
export function weekStart(day: string) {
  const weekday = new Date(`${day}T12:00:00Z`).getUTCDay();
  return shiftDay(day, -(weekday === 0 ? 6 : weekday - 1));
}
export function dateLabel(day: string, timezone = 'Asia/Shanghai') {
  if (day === today(timezone)) return '今天';
  const [, month, date] = day.split('-');
  return `${Number(month)}月${Number(date)}日`;
}
export function minutes(ms: number) {
  return Math.round(ms / 6000) / 10;
}
export function duration(ms: number) {
  if (ms > 0 && ms < 60000) return `${Math.floor(ms / 1000)}秒`;
  const value = Math.floor(ms / 60000);
  return value >= 60
    ? `${Math.floor(value / 60)}小时${value % 60 ? `${value % 60}分` : ''}`
    : `${value}分钟`;
}
export function clockText(ms: number) {
  const seconds = Math.max(0, Math.ceil(ms / 1000));
  return `${String(Math.floor(seconds / 60)).padStart(2, '0')}:${String(seconds % 60).padStart(2, '0')}`;
}
export function percent(value: number | null | undefined) {
  return value == null ? '暂无数据' : `${Math.round(value * 100)}%`;
}
export function timestamp(value: number, timezone = 'Asia/Shanghai') {
  return new Intl.DateTimeFormat('zh-CN', {
    timeZone: timezone,
    month: 'numeric',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  }).format(new Date(value));
}
