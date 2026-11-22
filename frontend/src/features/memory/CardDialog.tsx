import { useRef, useState } from 'react';
import type { FormEvent } from 'react';
import { useWorkspace } from '../../app/Workspace';
import { Button, Dialog, ErrorBox } from '../../components/ui';
import { api, message, newKey } from '../../lib/api';

export function CardDialog() {
  const workspace = useWorkspace(),
    card = workspace.wordEditor === 'new' ? null : workspace.wordEditor;
  const [word, setWord] = useState(card?.word || ''),
    [meaning, setMeaning] = useState(card?.meaning || ''),
    [example, setExample] = useState(card?.example || '');
  const [busy, setBusy] = useState(false),
    [error, setError] = useState('');
  const key = useRef(newKey());
  async function submit(event: FormEvent) {
    event.preventDefault();
    setError('');
    if (!word.trim() || !meaning.trim()) return setError('请填写单词和中文释义。');
    setBusy(true);
    try {
      if (card) await api.patch(`/vocabulary/${card.id}`, { meaning, example });
      else await api.post('/vocabulary', { word, meaning, example }, key.current);
      await workspace.reload();
      workspace.notify(card ? '单词卡片已更新。' : '单词已加入词库，可以开始复习。');
      workspace.setWordEditor(null);
    } catch (err) {
      setError(message(err));
    } finally {
      setBusy(false);
    }
  }
  return (
    <Dialog
      title={card ? '编辑单词卡片' : '添加一个新单词'}
      description="把释义和语境放在一起，让回忆有迹可循。"
      busy={busy}
      onClose={() => workspace.setWordEditor(null)}
    >
      <form onSubmit={submit} noValidate>
        <label className="field">
          单词
          <input
            aria-label="单词"
            autoFocus={!card}
            value={word}
            onChange={(event) => setWord(event.target.value)}
            placeholder="例如：resilient"
            maxLength={200}
            disabled={busy || !!card}
          />
        </label>
        <label className="field">
          中文释义
          <textarea
            aria-label="中文释义"
            autoFocus={!!card}
            rows={3}
            value={meaning}
            onChange={(event) => setMeaning(event.target.value)}
            placeholder="例如：有韧性的；能够迅速恢复的"
            maxLength={4000}
            disabled={busy}
          />
        </label>
        <label className="field">
          例句（可选）
          <textarea
            aria-label="例句"
            rows={3}
            value={example}
            onChange={(event) => setExample(event.target.value)}
            placeholder="写下一句帮助理解语境的例句"
            maxLength={8000}
            disabled={busy}
          />
        </label>
        {error && <ErrorBox>{error}</ErrorBox>}
        <div className="dialog-actions">
          <Button
            type="button"
            variant="secondary"
            onClick={() => workspace.setWordEditor(null)}
            disabled={busy}
          >
            取消
          </Button>
          <Button type="submit" busy={busy}>
            {card ? '保存卡片' : '加入词库'}
          </Button>
        </div>
      </form>
    </Dialog>
  );
}
