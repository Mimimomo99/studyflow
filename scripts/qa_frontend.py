"""Isolated browser QA server. Never reads the real API key or personal database.

Run from the project root:
  .venv/Scripts/python.exe scripts/qa_frontend.py
"""

import sys
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

import uvicorn  # noqa: E402
from app.core.config import LLMSettings, Settings  # noqa: E402
from app.integrations.llm import CompletionResult  # noqa: E402
from app.main import create_app  # noqa: E402


class PreviewModel:
    async def generate(self, system, snapshot, output_model):
        if "cards" in snapshot:
            cards = snapshot["cards"]
            content = {
                "title": "在学习日记里记住新词（联调示例）",
                "entries": [
                    {
                        "card_id": card["card_id"],
                        "word": card["word"],
                        "sentence": f"She wrote the word {card['word']} in her journal.",
                        "translation": "她把这个单词写在学习日记里。",
                        "memory_tip": "联系每天写日记的场景，回想单词的含义。",
                    }
                    for card in cards
                ],
                "story": {
                    "english": "She learned "
                    + ", ".join(card["word"] for card in cards)
                    + " while writing her journal. Every small step helped her grow.",
                    "chinese": "她在写日记时学习了这些单词，每一小步都帮助她成长。",
                },
            }
        elif "facts" in snapshot:
            facts = snapshot["facts"]
            content = {
                "summary": "你已经把计划、专注和词汇复习连接起来。继续从具体的小任务开始，逐步积累学习记录。（联调示例）",
                "observations": [
                    {
                        "metric": "planned_count",
                        "value": facts["planned_count"],
                        "explanation": f"本周期记录了 {facts['planned_count']} 项计划。",
                    }
                ],
                "hypotheses": ["较小的任务可能更容易开始，也更方便判断完成情况。"],
                "suggestions": [
                    {
                        "action": "下一轮为一项具体任务预留专注时间。",
                        "basis_metrics": ["planned_count"],
                        "expected_benefit": "让计划与实际投入更容易比较。",
                    }
                ],
            }
        else:
            content = {"message": "联调模型连接成功"}
        output_model.model_validate(content)
        return CompletionResult(content, {"total_tokens": 0}, "local-browser-qa", 1)


if __name__ == "__main__":
    database = ROOT / "data" / "qa" / (uuid4().hex + ".db")
    database.parent.mkdir(parents=True, exist_ok=True)
    app = create_app(
        Settings(database_url="sqlite:///" + database.as_posix(), _env_file=None),
        llm_settings=LLMSettings(api_key="local-qa-only", model="本地联调模型", _env_file=None),
        llm_factory=lambda config: PreviewModel(),
    )
    uvicorn.run(app, host="127.0.0.1", port=8011)
