"""OpenAI-compatible Chat Completions adapter with one bounded retry policy."""

import asyncio
import json
from dataclasses import dataclass

from openai import APIConnectionError, APIStatusError, APITimeoutError, AsyncOpenAI
from pydantic import ValidationError

ERRORS = {
    "LLM_NOT_CONFIGURED": (503, "请先在本地 .env 填写 LLM_API_KEY。"),
    "LLM_CONFIG_INVALID": (503, "模型配置不正确，请检查本地 .env 中的地址、模型和参数。"),
    "LLM_AUTH_FAILED": (502, "API Key 无效或没有访问权限，请检查本地配置。"),
    "LLM_MODEL_UNAVAILABLE": (502, "当前账户无法使用该模型，请检查模型名称和访问权限。"),
    "LLM_QUOTA_EXCEEDED": (502, "API 额度或用量上限不足，请到服务商控制台检查。"),
    "LLM_RATE_LIMITED": (503, "模型请求过于频繁，请稍后再试。"),
    "LLM_TIMEOUT": (504, "模型响应超时，请稍后重试。"),
    "LLM_CONNECTION_FAILED": (502, "无法连接模型服务，请检查网络和 API 地址。"),
    "LLM_PROVIDER_ERROR": (502, "模型服务暂时出错，请稍后重试。"),
    "LLM_REQUEST_REJECTED": (502, "模型服务不支持当前参数，请检查模型或兼容格式配置。"),
    "LLM_REFUSED": (502, "模型未能生成这次学习内容，请调整输入后重试。"),
    "LLM_OUTPUT_TRUNCATED": (502, "模型输出未完整结束，请减少单词数量或提高输出长度配置。"),
    "LLM_INVALID_OUTPUT": (502, "模型返回内容未通过格式或数据校验，请重新生成。"),
    "AGENT_INTERRUPTED": (503, "上次生成被服务重启或中断，请使用新的请求编号重试。"),
    "AGENT_INTERNAL_ERROR": (500, "生成过程中出现内部错误，请稍后重试。"),
}


class LLMFailure(Exception):
    def __init__(self, code):
        self.code = code
        self.status, self.message = ERRORS[code]
        super().__init__(self.message)


@dataclass
class CompletionResult:
    content: dict
    usage: dict
    request_id: str | None
    attempts: int


def provider_failure(exc):
    if isinstance(exc, APITimeoutError):
        return LLMFailure("LLM_TIMEOUT"), True
    if isinstance(exc, APIConnectionError):
        return LLMFailure("LLM_CONNECTION_FAILED"), True
    status = exc.status_code
    body = exc.body if isinstance(exc.body, dict) else {}
    detail = body.get("error", body)
    codes = {detail.get("code"), detail.get("type")} if isinstance(detail, dict) else set()
    if codes.intersection(
        {
            "insufficient_quota",
            "billing_hard_limit_reached",
            "billing_not_active",
            "usage_limit_reached",
            "credits_exhausted",
            "spend_limit_exceeded",
        }
    ):
        return LLMFailure("LLM_QUOTA_EXCEEDED"), False
    if status in {401, 403}:
        return LLMFailure("LLM_AUTH_FAILED"), False
    if status == 404:
        return LLMFailure("LLM_MODEL_UNAVAILABLE"), False
    if status == 429:
        return LLMFailure("LLM_RATE_LIMITED"), True
    if status >= 500:
        return LLMFailure("LLM_PROVIDER_ERROR"), True
    return LLMFailure("LLM_REQUEST_REJECTED"), False


class LLMClient:
    def __init__(self, settings, http_client=None, sleep=asyncio.sleep):
        self.settings = settings
        self.http_client = http_client
        self.sleep = sleep

    async def generate(self, system, snapshot, output_model):
        settings = self.settings
        if not settings.configured:
            raise LLMFailure("LLM_NOT_CONFIGURED")
        schema = output_model.model_json_schema()
        response_format = (
            {
                "type": "json_schema",
                "json_schema": {"name": output_model.__name__, "strict": True, "schema": schema},
            }
            if settings.response_format == "json_schema"
            else {"type": "json_object"}
        )
        arguments = {
            "model": settings.model,
            "messages": [
                {
                    "role": "system",
                    "content": system
                    + "\n仅输出 JSON。结构："
                    + json.dumps(schema, ensure_ascii=False),
                },
                {"role": "user", "content": json.dumps(snapshot, ensure_ascii=False)},
            ],
            "response_format": response_format,
            settings.token_limit_field: settings.max_output_tokens,
        }
        if settings.reasoning_effort is not None:
            arguments["reasoning_effort"] = settings.reasoning_effort
        try:
            async with asyncio.timeout(settings.total_timeout_seconds):
                async with AsyncOpenAI(
                    api_key=settings.api_key.get_secret_value().strip(),
                    base_url=settings.base_url,
                    timeout=settings.request_timeout_seconds,
                    max_retries=0,
                    http_client=self.http_client,
                ) as client:
                    for attempt in range(settings.max_retries + 1):
                        try:
                            completion = await client.chat.completions.create(**arguments)
                            break
                        except (APIStatusError, APIConnectionError) as exc:
                            failure, retryable = provider_failure(exc)
                            if not retryable or attempt == settings.max_retries:
                                raise failure from None
                            await self.sleep(min(0.5 * 2**attempt, 2))
                    if not completion.choices:
                        raise LLMFailure("LLM_INVALID_OUTPUT")
                    choice = completion.choices[0]
                    if choice.message.refusal or choice.finish_reason == "content_filter":
                        raise LLMFailure("LLM_REFUSED")
                    if choice.finish_reason == "length":
                        raise LLMFailure("LLM_OUTPUT_TRUNCATED")
                    if choice.finish_reason != "stop" or not choice.message.content:
                        raise LLMFailure("LLM_INVALID_OUTPUT")
                    try:
                        content = output_model.model_validate_json(
                            choice.message.content
                        ).model_dump()
                    except (ValueError, ValidationError):
                        raise LLMFailure("LLM_INVALID_OUTPUT") from None
                    usage = completion.usage.model_dump() if completion.usage else {}
                    return CompletionResult(content, usage, completion._request_id, attempt + 1)
        except TimeoutError:
            raise LLMFailure("LLM_TIMEOUT") from None
