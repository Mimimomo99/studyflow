import { BookOpen, Check, LoaderCircle, Sparkles } from 'lucide-react';
import { useWorkspace } from '../app/Workspace';
import { Button, ErrorBox } from './ui';
import { timestamp } from '../lib/time';
import type { AgentRun, MemoryOutput, ReviewOutput } from '../lib/types';

export function GenerationState() {
  const { pendingAI, aiError, retryAI, runs } = useWorkspace();
  if (pendingAI || runs.some((run) => run.status === 'running'))
    return (
      <div className="generation-state" role="status">
        <LoaderCircle size={20} className="spin" />
        <div>
          <strong>正在整理学习内容</strong>
          <p>会根据你的真实记录生成，完成后自动保存在这里。</p>
        </div>
      </div>
    );
  if (aiError)
    return (
      <ErrorBox>
        <span>{aiError}</span>
        <Button variant="ghost" onClick={() => void retryAI().catch(() => {})}>
          重试生成
        </Button>
      </ErrorBox>
    );
  return null;
}
export function AIResult({ run }: { run: AgentRun }) {
  const { profile } = useWorkspace();
  if (run.status !== 'succeeded' || !run.output)
    return <ErrorBox>{run.error_message || '这次内容尚未生成完成。'}</ErrorBox>;
  if (run.kind === 'memory_context') {
    const output = run.output as MemoryOutput;
    return (
      <div className="ai-result">
        <div className="ai-result-title">
          <span className="ai-badge">
            <Sparkles size={14} />
            智能助记
          </span>
          <small>{timestamp(run.started_at, profile.timezone)}</small>
        </div>
        <h3>{output.title}</h3>
        <div className="example-grid">
          {output.entries.map((entry) => (
            <article className="word-example" key={entry.card_id}>
              <strong>{entry.word}</strong>
              <p className="english">{entry.sentence}</p>
              <p>{entry.translation}</p>
              <div className="memory-tip">
                <BookOpen size={15} />
                {entry.memory_tip}
              </div>
            </article>
          ))}
        </div>
        <div className="micro-story">
          <span className="eyebrow">把单词放进一个故事</span>
          <p className="english">{output.story.english}</p>
          <p>{output.story.chinese}</p>
        </div>
      </div>
    );
  }
  if (run.kind === 'learning_review') {
    const output = run.output as ReviewOutput;
    return (
      <div className="ai-result">
        <div className="ai-result-title">
          <span className="ai-badge">
            <Sparkles size={14} />
            {run.input_snapshot.period === 'weekly' ? '每周复盘' : '每日复盘'}
          </span>
          <small>{timestamp(run.started_at, profile.timezone)}</small>
        </div>
        <p className="review-summary">{output.summary}</p>
        <div className="review-observations">
          {output.observations.map((item, index) => (
            <p key={index}>
              <Check size={16} />
              {item.explanation}
            </p>
          ))}
        </div>
        {output.hypotheses.length > 0 && (
          <div className="hypotheses">
            <h4>可以留意的原因</h4>
            {output.hypotheses.map((text, index) => (
              <p key={index}>{text}</p>
            ))}
          </div>
        )}
        <h4>下一步可以这样做</h4>
        <div className="suggestions">
          {output.suggestions.map((suggestion, index) => (
            <article key={index}>
              <Check size={17} />
              <div>
                <strong>{suggestion.action}</strong>
                <p>{suggestion.expected_benefit}</p>
              </div>
            </article>
          ))}
        </div>
      </div>
    );
  }
  return <p>模型连接成功，可以开始使用智能记忆与复盘。</p>;
}
