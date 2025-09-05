# engines.py
import os
import requests
from openai import OpenAI

class BaseEngine:
    def generate(self, prompt: str, temperature: float = 0.7, max_tokens: int = 256) -> str:
        raise NotImplementedError

class ChatGPTEngine(BaseEngine):
    def __init__(self, model: str = "gpt-3.5-turbo"):
        self.client = OpenAI()  # reads OPENAI_API_KEY from env/.env via openai SDK
        self.model = model

    def generate(self, prompt: str, temperature: float = 0.7, max_tokens: int = 256) -> str:
        # Use Chat Completions API with a single prompt turn
        resp = self.client.chat.completions.create(
            model=self.model,
            temperature=temperature,
            max_tokens=max_tokens,
            messages=[
                {"role": "system", "content": "You are a careful reasoning assistant."},
                {"role": "user", "content": prompt},
            ],
        )
        return resp.choices[0].message.content

class OllamaEngine(BaseEngine):
    def __init__(self, model: str = "llama3.2", base_url: str = "http://localhost:11434"):
        self.model = model
        self.base_url = base_url.rstrip("/")

    def generate(self, prompt: str, temperature: float = 0.7, max_tokens: int = 256) -> str:
        url = f"{self.base_url}/api/generate"
        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "options": {
                "temperature": temperature,
                "num_predict": max_tokens
            }
        }
        r = requests.post(url, json=payload, timeout=120)
        r.raise_for_status()
        data = r.json()
        return data.get("response", "")
