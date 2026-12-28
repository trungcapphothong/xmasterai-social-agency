"""Pluggable Hybrid Local-Cloud LLM Client (Gemini / Ollama / OpenAI / Offline KB).

Follows XMasterAI TMĐ's Hybrid Local-Cloud philosophy:
- Lightweight/offline tasks run at 0 API cost using structured Knowledge Base templates or local Ollama.
- Heavy creative generation can optionally route to Gemini API or OpenAI-compatible endpoints.
"""

from __future__ import annotations

import json
import os
import urllib.request
import urllib.error
from typing import Optional


class HybridLLMClient:
    """Routes text generation between Gemini, Ollama (local), OpenAI, or Offline KB fallback."""

    def __init__(self, provider: Optional[str] = None) -> None:
        self.provider = (provider or os.getenv("LLM_PROVIDER", "offline_kb")).lower().strip()
        self.gemini_api_key = os.getenv("GEMINI_API_KEY", "").strip()
        self.gemini_model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip()
        self.ollama_base_url = os.getenv("OLLAMA_BASE_URL", "http://192.168.1.168:11434").rstrip("/")
        self.ollama_model = os.getenv("OLLAMA_MODEL", "gemma3:12b").strip()
        self.openai_api_key = os.getenv("OPENAI_API_KEY", "").strip()
        self.openai_model = os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip()

    def build_rcdso_prompt(
        self,
        role: str,
        context: str,
        data: str,
        standard: str,
        output_spec: str,
    ) -> str:
        """Build a standardized XMasterAI TMĐ R-C-D-S-O prompt."""
        return (
            f"[R - ROLE]\n{role}\n\n"
            f"[C - CONTEXT]\n{context}\n\n"
            f"[D - DATA]\n{data}\n\n"
            f"[S - STANDARD]\n{standard}\n\n"
            f"[O - OUTPUT]\n{output_spec}\n"
        )

    def generate(self, prompt: str, system_instruction: str = "") -> Optional[str]:
        """Generate text from configured LLM provider, or return None to trigger offline KB engine."""
        if self.provider == "offline_kb":
            return None
        if self.provider == "gemini" and self.gemini_api_key:
            return self._call_gemini(prompt, system_instruction)
        if self.provider == "ollama":
            return self._call_ollama(prompt, system_instruction)
        if self.provider == "openai" and self.openai_api_key:
            return self._call_openai(prompt, system_instruction)
        return None

    def _call_gemini(self, prompt: str, system_instruction: str) -> Optional[str]:
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.gemini_model}:generateContent?key={self.gemini_api_key}"
        )
        payload = {
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        }
        if system_instruction:
            payload["systemInstruction"] = {"parts": [{"text": system_instruction}]}
        try:
            req = urllib.request.Request(
                url,
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=45) as resp:
                body = json.loads(resp.read().decode("utf-8"))
                return body["candidates"][0]["content"]["parts"][0]["text"]
        except (urllib.error.URLError, KeyError, IndexError, TimeoutError):
            return None

    def _call_ollama(self, prompt: str, system_instruction: str) -> Optional[str]:
        url = f"{self.ollama_base_url}/api/generate"
        payload = {
            "model": self.ollama_model,
            "prompt": prompt,
            "system": system_instruction,
            "stream": False,
        }
        try:
            req = urllib.request.Request(
                url,
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=60) as resp:
                body = json.loads(resp.read().decode("utf-8"))
                return body.get("response")
        except (urllib.error.URLError, KeyError, TimeoutError):
            return None

    def _call_openai(self, prompt: str, system_instruction: str) -> Optional[str]:
        url = "https://api.openai.com/v1/chat/completions"
        messages = []
        if system_instruction:
            messages.append({"role": "system", "content": system_instruction})
        messages.append({"role": "user", "content": prompt})
        payload = {"model": self.openai_model, "messages": messages, "temperature": 0.7}
        try:
            req = urllib.request.Request(
                url,
                data=json.dumps(payload).encode("utf-8"),
                headers={
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {self.openai_api_key}",
                },
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=45) as resp:
                body = json.loads(resp.read().decode("utf-8"))
                return body["choices"][0]["message"]["content"]
        except (urllib.error.URLError, KeyError, IndexError, TimeoutError):
            return None
