"""llm.py — LLM 插槽：stdlib OpenAI 兼容客户端（默认不启用）。

`chat` 走 urllib POST `{base_url}/v1/chat/completions`；api_key 只从
`api_key_env` 指定的环境变量读，**绝不落盘**；非 2xx/超时/异常 → None。
`auto_polish_slots` 从环境变量构出 `llm_polish` 实现；未配置/调用失败 → 恒等。
宿主显式注入或设 env 才生效（M1 `default_slots` 仍为恒等，保持默认不启用）。
"""

from __future__ import annotations

import json
import os
import urllib.request

_ENV_BASE_URL = "GREETINGS_LLM_BASE_URL"
_ENV_API_KEY = "GREETINGS_LLM_API_KEY_ENV"
_ENV_MODEL = "GREETINGS_LLM_MODEL"


def chat(messages, *, base_url, api_key_env, model, timeout=20):
    """POST 一次 chat completions；返回 content 文本，失败/非 200 → None。"""
    key = os.environ.get(api_key_env, "") if api_key_env else ""
    url = base_url.rstrip("/") + "/v1/chat/completions"
    body = json.dumps({"model": model, "messages": messages}, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=body, method="POST")
    req.add_header("Content-Type", "application/json")
    if key:
        req.add_header("Authorization", f"Bearer {key}")
    try:
        with urllib.request.urlopen(req, body, timeout=timeout) as resp:
            if getattr(resp, "status", 200) != 200:
                return None
            data = json.loads(resp.read().decode("utf-8", errors="replace"))
        return data["choices"][0]["message"]["content"]
    except Exception:
        return None


def auto_polish_slots(env=None):
    """从环境变量构出 `llm_polish(text) -> text`；未配置 → 恒等返回原文。"""
    env = env if env is not None else os.environ
    base_url = env.get(_ENV_BASE_URL)
    api_key_env = env.get(_ENV_API_KEY)
    model = env.get(_ENV_MODEL)
    if not (base_url and api_key_env and model):
        return lambda text: text

    def _polish(text):
        out = chat(
            [{"role": "user", "content": text}],
            base_url=base_url,
            api_key_env=api_key_env,
            model=model,
        )
        return out if out else text

    return _polish
