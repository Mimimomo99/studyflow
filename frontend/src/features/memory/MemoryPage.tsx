import { useCallback, useEffect, useRef, useState } from 'react';
import {
  BookOpen,
  Check,
  CheckCheck,
  CircleHelp,
  Eye,
  Pencil,
  Plus,
  RotateCcw,
  Search,
  Sparkles,
} from 'lucide-react';
import { useWorkspace } from '../../app/Workspace';
import { Button, Empty, ErrorBox, SectionTitle } from '../../components/ui';
import { AIResult, GenerationState } from '../../components/AIResult';
import { api, ApiError, message, newKey } from '../../lib/api';
import { timestamp } from '../../lib/time';
import type { Card, List, Mistake } from '../../lib/types';

export function MemoryPage() {
  const workspace = useWorkspace();
  const [tab, setTab] = useState<'review' | 'library' | 'mistakes' | 'aids'>('review');
  const [queue, setQueue] = useState<Card[]>([]),
    [library, setLibrary] = useState<Card[]>([]),
    [mistakes, setMistakes] = useState<Mistake[]>([]);
  const [total, setTotal] = useState(0),
    [offset, setOffset] = useState(0),
    [query, setQuery] = useState('');
  const [selected, setSelected] = useState<number[]>([]),
    [revealed, setRevealed] = useState(false),
    [answer, setAnswer] = useState('');
  const [loading, setLoading] = useState(true),
    [busy, setBusy] = useState(false),
    [error, setError] = useState('');
  const [reviewed, setReviewed] = useState(0),
    [historyId, setHistoryId] = useState<number | null>(null);
  const sequence = useRef(0),
    shownAt = useRef(Date.now());
  const load = useCallback(async () => {
    const current = ++sequence.current;
    setLoading(true);
    try {
      if (tab === 'review') {
        const result = await api.get<List<Card>>('/reviews/due?limit=20');
        if (current !== sequence.current) return;
        setQueue(result.items);
        setRevealed(false);
        setAnswer('');
        shownAt.current = Date.now();
      }
      if (tab === 'library') {
        const result = await api.get<List<Card>>(
          `/vocabulary?q=${encodeURIComponent(query)}&limit=20&offset=${offset}`,
        );
        if (current !== sequence.current) return;
        setLibrary(result.items);
        setTotal(result.total);
      }
      if (tab === 'mistakes') {
        const result = await api.get<List<Mistake>>(`/reviews/mistakes?limit=20&offset=${offset}`);
        if (current !== sequence.current) return;
        setMistakes(result.items);
        setTotal(result.total);
        setSelected((ids) => ids.filter((id) => result.items.some((item) => item.card.id === id)));
      }
      if (current === sequence.current) setError('');
    } catch (err) {
      if (current === sequence.current) setError(message(err));
    } finally {
      if (current === sequence.current) setLoading(false);
    }
  }, [tab, query, offset]);
  useEffect(() => {
    const timer = setTimeout(() => void load(), query ? 250 : 0);
    return () => {
      clearTimeout(timer);
      ++sequence.current;
    };
  }, [load, workspace.wordCount, workspace.wordEditor]);
  const card = queue[0];
  async function grade(value: number) {
    if (!card || busy) return;
    setBusy(true);
    setError('');
    const key = newKey();
    const body: {
      card_id: number;
      version: number;
      grade: number;
      answer_text: string | null;
      elapsed_ms: number;
      focus_session_id?: number;
    } = {
      card_id: card.id,
      version: card.version,
      grade: value,
      answer_text: answer || null,
      elapsed_ms: Math.min(86400000, Math.max(0, Date.now() - shownAt.current)),
      ...(workspace.focus?.status === 'running' ? { focus_session_id: workspace.focus.id } : {}),
    };
    try {
      try {
        await api.post('/reviews', body, key);
      } catch (err) {
        if (err instanceof ApiError && err.code === 'FOCUS_NOT_RUNNING' && body.focus_session_id) {
          delete body.focus_session_id;
          await api.post('/reviews', body, key);
        } else throw err;
      }
      setQueue((items) => items.slice(1));
      setRevealed(false);
      setAnswer('');
      setReviewed((count) => count + 1);
      shownAt.current = Date.now();
      void workspace.reload().catch(() => {});
      if (queue.length === 1) void load();
    } catch (err) {
      setError(message(err));
      void load();
    } finally {
      setBusy(false);
    }
  }
  useEffect(() => {
    const keydown = (event: KeyboardEvent) => {
      if (
        tab !== 'review' ||
        !card ||
        busy ||
        workspace.wordEditor ||
        workspace.taskEditor ||
        (event.target instanceof HTMLElement &&
          event.target.closest('input,textarea,button,select,[contenteditable]'))
      )
        return;
      if (event.code === 'Space') {
        event.preventDefault();
        setRevealed(true);
      }
      if (revealed && ['1', '2', '3', '4'].includes(event.key)) {
        event.preventDefault();
        void grade({ '1': 1, '2': 3, '3': 4, '4': 5 }[event.key as '1' | '2' | '3' | '4']);
      }
    };
    window.addEventListener('keydown', keydown);
    return () => window.removeEventListener('keydown', keydown);
  }, [
    tab,
    card,
    revealed,
    busy,
    answer,
    workspace.wordEditor,
    workspace.taskEditor,
    workspace.focus,
  ]);
  const aids = workspace.runs.filter(
    (run) => run.kind === 'memory_context' && run.status === 'succeeded',
  );
  const currentAid = aids.find((run) => run.id === historyId) || aids[0];
  async function generate() {
    try {
      const result = await workspace.generate('memory_context', { card_ids: selected });
      setHistoryId(result.id);
      setTab('aids');
    } catch {
      /* Shared generation feedback. */
    }
  }
  function chooseTab(value: typeof tab) {
    setTab(value);
    setOffset(0);
    setQuery('');
  }
  return (
    <div className="page-stack">
      <div className="page-toolbar">
        <div className="segmented memory-tabs" aria-label="词汇模块">
          <button
            className={tab === 'review' ? 'selected' : ''}
            onClick={() => chooseTab('review')}
          >
            到期复习 <span>{workspace.dueCount}</span>
          </button>
          <button
            className={tab === 'library' ? 'selected' : ''}
            onClick={() => chooseTab('library')}
          >
            我的词库
          </button>
          <button
            className={tab === 'mistakes' ? 'selected' : ''}
            onClick={() => chooseTab('mistakes')}
          >
            错题本 <span>{workspace.mistakeCount}</span>
          </button>
          <button className={tab === 'aids' ? 'selected' : ''} onClick={() => chooseTab('aids')}>
            智能助记
          </button>
        </div>
        <Button onClick={() => workspace.setWordEditor('new')}>
          <Plus size={17} />
          添加单词
        </Button>
      </div>
      {error && <ErrorBox>{error}</ErrorBox>}
      {tab === 'review' ? (
        <div className="review-layout">
          <section className="panel review-card">
            <div className="review-card-top">
              <span className="tag tag-green">
                <BookOpen size={14} />
                间隔重复复习
              </span>
              <span className="subtle">本次已复习 {reviewed} 个</span>
            </div>
            {loading && !card ? (
              <div className="loading-block">正在整理复习队列…</div>
            ) : card ? (
              <>
                <div className="word-prompt">
                  <span className="eyebrow">回忆一下，这个单词是什么意思？</span>
                  <h2>{card.word}</h2>
                  <input
                    aria-label="回忆或拼写"
                    value={answer}
                    onChange={(event) => setAnswer(event.target.value)}
                    placeholder="写下你的回忆或拼写（可选）"
                    disabled={busy}
                    autoComplete="off"
                    spellCheck={false}
                  />
                  {!revealed ? (
                    <Button variant="secondary" onClick={() => setRevealed(true)}>
                      <Eye size={17} />
                      显示释义
                    </Button>
                  ) : (
                    <div className="word-answer">
                      <h3>{card.meaning}</h3>
                      {card.example && <p className="english">{card.example}</p>}
                      <p className="field-note">根据真实回忆情况评分，系统会安排下次复习。</p>
                    </div>
                  )}
                </div>
                {revealed && (
                  <div className="grade-buttons">
                    <button className="grade-forgot" disabled={busy} onClick={() => void grade(1)}>
                      <RotateCcw size={18} />
                      <strong>忘记了</strong>
                      <small>重新巩固 · 1</small>
                    </button>
                    <button disabled={busy} onClick={() => void grade(3)}>
                      <CircleHelp size={18} />
                      <strong>费力想起</strong>
                      <small>再练一练 · 2</small>
                    </button>
                    <button disabled={busy} onClick={() => void grade(4)}>
                      <Check size={18} />
                      <strong>基本记住</strong>
                      <small>保持节奏 · 3</small>
                    </button>
                    <button className="grade-easy" disabled={busy} onClick={() => void grade(5)}>
                      <CheckCheck size={18} />
                      <strong>非常熟悉</strong>
                      <small>拉长间隔 · 4</small>
                    </button>
                  </div>
                )}
                <p className="review-shortcuts">
                  空格查看释义，数字 1–4 评分。作答内容用于记录，由你确认回忆情况。
                </p>
              </>
            ) : (
              <Empty
                title={workspace.wordCount ? '当前到期单词都复习完了' : '建立你的第一张单词卡片'}
                description={
                  workspace.wordCount
                    ? '记忆也需要间隔。可以看看错题，用语境再巩固一下。'
                    : '添加单词和释义，让系统开始安排适合你的复习节奏。'
                }
                action={
                  <Button
                    onClick={() =>
                      workspace.wordCount ? chooseTab('mistakes') : workspace.setWordEditor('new')
                    }
                  >
                    {workspace.wordCount ? '去错题本巩固' : '添加第一个单词'}
                  </Button>
                }
              />
            )}
          </section>
          <aside className="page-stack">
            <section className="panel memory-explainer">
              <span className="callout-icon">
                <BookOpen size={22} />
              </span>
              <h2>让复习，发生在合适的时候</h2>
              <p>
                每一次评分都会影响下一次相遇的时间。容易忘记的词会更早回来，熟悉的词会逐步拉开间隔。
              </p>
              <div className="memory-counts">
                <div>
                  <strong>{workspace.wordCount}</strong>
                  <span>词库单词</span>
                </div>
                <div>
                  <strong>{workspace.dueCount}</strong>
                  <span>当前到期</span>
                </div>
                <div>
                  <strong>{workspace.mistakeCount}</strong>
                  <span>待巩固</span>
                </div>
              </div>
            </section>
            <div className="gentle-note">
              <Sparkles size={20} />
              <p>把答错的词放进例句和故事里，建立更具体的记忆联结。</p>
              <button className="text-button" onClick={() => chooseTab('mistakes')}>
                查看错题
              </button>
            </div>
            {workspace.focus && (
              <div className="linked-focus">
                <span className="state-dot" />
                <p>
                  本轮复习已连接到当前专注。
                  <button className="text-button" onClick={() => workspace.navigate('focus')}>
                    查看计时
                  </button>
                </p>
              </div>
            )}
          </aside>
        </div>
      ) : tab === 'library' ? (
        <section className="panel">
          <div className="panel-toolbar">
            <SectionTitle
              title="我的词库"
              note={`共 ${workspace.wordCount} 个单词，持续积累就会看到变化。`}
            />
            <label className="search-field">
              <Search size={17} />
              <input
                aria-label="搜索单词"
                value={query}
                onChange={(event) => {
                  setQuery(event.target.value);
                  setOffset(0);
                }}
                placeholder="搜索单词"
              />
            </label>
          </div>
          {library.length ? (
            <div className="word-library">
              {library.map((item) => (
                <article key={item.id}>
                  <div>
                    <strong className="english">{item.word}</strong>
                    <p>{item.meaning}</p>
                    {item.example && <small className="english">{item.example}</small>}
                  </div>
                  <span className="subtle">
                    {item.due_at <= workspace.now
                      ? '待复习'
                      : `下次 ${timestamp(item.due_at, workspace.profile.timezone)}`}
                  </span>
                  <button
                    className="icon-button"
                    aria-label={`编辑单词：${item.word}`}
                    title="编辑单词"
                    onClick={() => workspace.setWordEditor(item)}
                  >
                    <Pencil size={17} />
                  </button>
                </article>
              ))}
            </div>
          ) : (
            <Empty
              title={query ? '没有找到这个单词' : '词库还是空的'}
              description={
                query ? '换一个拼写或部分单词试试。' : '今天记住的一个词，会成为明天表达的一部分。'
              }
            />
          )}
          <Pagination total={total} offset={offset} onChange={setOffset} />
        </section>
      ) : tab === 'mistakes' ? (
        <>
          <div className="ai-callout">
            <div>
              <Sparkles size={22} />
              <h2>把易错的词，串成一个故事</h2>
              <p>选择最多 8 个单词，生成双语例句、记忆提示和微故事。</p>
            </div>
            <Button
              onClick={() => void generate()}
              busy={workspace.pendingAI?.kind === 'memory_context'}
              disabled={
                !selected.length ||
                !workspace.aiStatus?.configured ||
                !!workspace.pendingAI ||
                workspace.runs.some((run) => run.status === 'running')
              }
            >
              <Sparkles size={17} />
              生成双语助记{selected.length ? `（${selected.length} 个词）` : ''}
            </Button>
          </div>
          {!workspace.aiStatus?.configured && (
            <div className="info-banner">
              智能助手还没有配置。
              <button className="text-button" onClick={() => workspace.navigate('settings')}>
                去设置中查看
              </button>
            </div>
          )}
          <GenerationState />
          <section className="panel">
            <SectionTitle
              title="最近仍需巩固的单词"
              note="答错后会重新安排复习，也可以用语境加强记忆。"
            />
            {mistakes.length ? (
              <div className="mistake-grid">
                {mistakes.map((item) => (
                  <label
                    className={`mistake-card ${selected.includes(item.card.id) ? 'is-selected' : ''}`}
                    key={item.card.id}
                  >
                    <input
                      type="checkbox"
                      aria-label={`选择错题：${item.card.word}`}
                      checked={selected.includes(item.card.id)}
                      onChange={(event) => {
                        if (event.target.checked && selected.length >= 8)
                          return workspace.notify('一次最多选择 8 个单词。', true);
                        setSelected((ids) =>
                          event.target.checked
                            ? [...ids, item.card.id]
                            : ids.filter((id) => id !== item.card.id),
                        );
                      }}
                    />
                    <div>
                      <strong className="english">{item.card.word}</strong>
                      <p>{item.card.meaning}</p>
                      <small>
                        最近复习 {timestamp(item.review.reviewed_at, workspace.profile.timezone)}
                      </small>
                    </div>
                  </label>
                ))}
              </div>
            ) : (
              <Empty
                title="暂时没有需要巩固的错题"
                description="复习时如实评分，容易忘记的单词会自动整理到这里。"
              />
            )}
            <Pagination total={total} offset={offset} onChange={setOffset} />
          </section>
        </>
      ) : (
        <>
          <GenerationState />
          {currentAid ? (
            <section className="panel">
              <AIResult run={currentAid} />
            </section>
          ) : (
            <section className="panel">
              <Empty
                title="给单词一个更生动的语境"
                description="从错题本选择几个单词，就能生成属于你的双语记忆故事。"
                action={
                  <Button variant="secondary" onClick={() => chooseTab('mistakes')}>
                    <Sparkles size={17} />
                    选择错题单词
                  </Button>
                }
              />
            </section>
          )}
          {aids.length > 1 && (
            <section className="panel">
              <SectionTitle title="之前的助记内容" />
              <div className="ai-history-list">
                {aids.map((run) => (
                  <button
                    className={currentAid?.id === run.id ? 'selected' : ''}
                    onClick={() => setHistoryId(run.id)}
                    key={run.id}
                  >
                    <Sparkles size={16} />
                    <span>{(run.output as { title?: string })?.title || '双语记忆内容'}</span>
                    <small>{timestamp(run.started_at, workspace.profile.timezone)}</small>
                  </button>
                ))}
              </div>
            </section>
          )}
        </>
      )}
    </div>
  );
}
function Pagination({
  total,
  offset,
  onChange,
}: {
  total: number;
  offset: number;
  onChange: (value: number) => void;
}) {
  return total > 20 ? (
    <div className="pagination">
      <span>
        第 {offset + 1}–{Math.min(total, offset + 20)} 条，共 {total} 条
      </span>
      <Button variant="ghost" disabled={!offset} onClick={() => onChange(Math.max(0, offset - 20))}>
        上一页
      </Button>
      <Button variant="ghost" disabled={offset + 20 >= total} onClick={() => onChange(offset + 20)}>
        下一页
      </Button>
    </div>
  ) : null;
}
