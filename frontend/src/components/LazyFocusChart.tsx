import { lazy, Suspense } from 'react';
import type { DailyReport } from '../lib/types';

const Chart = lazy(() => import('./FocusChart').then((module) => ({ default: module.FocusChart })));
export function FocusChart({ days }: { days: DailyReport[] }) {
  return (
    <Suspense
      fallback={
        <div className="chart-container loading-block" role="status">
          正在整理专注趋势…
        </div>
      }
    >
      <Chart days={days} />
    </Suspense>
  );
}
