"""The AI gateway: every model call in StoreScout goes through Gateway.complete.

One call does four things: look in the cache, call the provider (retrying on rate limits),
save the answer, and write a log row. Both providers speak the OpenAI format, so one
`openai` client with a different base_url covers both.
"""

import hashlib
import json
import os
import sqlite3
import time
from collections.abc import Callable, Iterator
from contextlib import closing, contextmanager
from pathlib import Path
from typing import Protocol

import openai
from dotenv import load_dotenv
from pydantic import BaseModel

Messages = list[dict[str, str]]

# Anchored to the project folder, so running from elsewhere never starts a fresh, empty cache.
DEFAULT_DB_PATH = Path(__file__).resolve().parent.parent / "data" / "storescout.db"
MAX_ATTEMPTS = 5
FIRST_WAIT_SECONDS = 2.0

# Which provider serves each model. See MODELS.md for why these two.
PROVIDERS = {
    "gemini": ("https://generativelanguage.googleapis.com/v1beta/openai/", "GEMINI_API_KEY"),
    "groq": ("https://api.groq.com/openai/v1", "GROQ_API_KEY"),
}
MODEL_PROVIDER = {
    "gemini-3.5-flash-lite": "gemini",
    "openai/gpt-oss-120b": "groq",
}
# US dollars per million (input, output) tokens. Both are free tiers today; if credits are
# ever bought, put the paid prices here and every log row's cost follows.
PRICES_USD_PER_MILLION = {
    "gemini-3.5-flash-lite": (0.0, 0.0),
    "openai/gpt-oss-120b": (0.0, 0.0),
}


class RateLimited(Exception):
    """A provider said "too many requests" (HTTP 429). Worth waiting and trying again."""


class EmptyReply(Exception):
    """The provider answered with no text, e.g. a reasoning model used all its tokens thinking.
    Never cached, or every re-run would silently reuse the empty answer."""


class ProviderReply(BaseModel):
    """What a provider sends back for one request."""

    text: str
    reasoning: str = ""  # The model's thinking, if the provider sends it (Groq does).
    input_tokens: int
    output_tokens: int


class Completion(BaseModel):
    """What the gateway gives back to the caller."""

    text: str
    model: str
    input_tokens: int
    output_tokens: int
    cached: bool
    from_reasoning: bool = False  # The answer was empty and taken from the end of the reasoning.


class CallLogRow(BaseModel):
    """One row of the call log: one call to Gateway.complete."""

    created_at: str
    model: str
    input_tokens: int
    output_tokens: int
    latency_ms: float
    cost_usd: float
    cached: bool
    attempts: int
    error: str | None
    from_reasoning: bool  # The answer was empty and taken from the end of the reasoning.


class Provider(Protocol):
    def __call__(
        self, model: str, messages: Messages, temperature: float, max_tokens: int | None
    ) -> ProviderReply: ...


class Gateway:
    def __init__(
        self,
        db_path: Path,
        provider: Provider,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.db_path = db_path
        self.provider = provider
        self.sleep = sleep
        with self._db() as db:
            db.execute(
                """CREATE TABLE IF NOT EXISTS llm_cache (
                    key TEXT PRIMARY KEY,
                    model TEXT NOT NULL,
                    text TEXT NOT NULL,
                    input_tokens INTEGER NOT NULL,
                    output_tokens INTEGER NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    from_reasoning INTEGER NOT NULL DEFAULT 0
                )"""
            )
            db.execute(
                """CREATE TABLE IF NOT EXISTS llm_calls (
                    id INTEGER PRIMARY KEY,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    model TEXT NOT NULL,
                    input_tokens INTEGER NOT NULL,
                    output_tokens INTEGER NOT NULL,
                    latency_ms REAL NOT NULL,
                    cost_usd REAL NOT NULL,
                    cached INTEGER NOT NULL,
                    attempts INTEGER NOT NULL,
                    error TEXT,
                    from_reasoning INTEGER NOT NULL DEFAULT 0
                )"""
            )
            # from_reasoning was added in slice 7 (30 Nov); databases made before it lack the column.
            for table in ("llm_cache", "llm_calls"):
                columns = [row[1] for row in db.execute(f"PRAGMA table_info({table})")]
                if "from_reasoning" not in columns:
                    db.execute(f"ALTER TABLE {table} ADD COLUMN from_reasoning INTEGER NOT NULL DEFAULT 0")

    @contextmanager
    def _db(self) -> Iterator[sqlite3.Connection]:
        """Open, commit and always close, so Windows never finds the file still locked."""
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.db_path)) as db:
            with db:
                yield db

    def complete(
        self,
        model: str,
        messages: Messages,
        temperature: float = 0.0,
        max_tokens: int | None = None,
    ) -> Completion:
        start = time.perf_counter()
        key = cache_key(model, messages, temperature, max_tokens)

        with self._db() as db:
            row = db.execute(
                "SELECT text, input_tokens, output_tokens, from_reasoning FROM llm_cache WHERE key = ?",
                (key,),
            ).fetchone()
        if row is not None:
            self._log(model, row[1], row[2], start, cost=0.0, cached=True, attempts=0,
                      from_reasoning=bool(row[3]))
            return Completion(text=row[0], model=model, input_tokens=row[1], output_tokens=row[2],
                              cached=True, from_reasoning=bool(row[3]))

        attempts = 0
        try:
            while True:
                attempts += 1
                try:
                    reply = self.provider(model, messages, temperature, max_tokens)
                    break
                except RateLimited:
                    if attempts == MAX_ATTEMPTS:
                        raise
                    self.sleep(FIRST_WAIT_SECONDS * 2 ** (attempts - 1))  # 2s, 4s, 8s, 16s
            from_reasoning = False
            if not reply.text.strip():
                rescued = trailing_json(reply.reasoning)
                if rescued is None:
                    raise EmptyReply(f"{model} returned no text")
                reply = reply.model_copy(update={"text": rescued})
                from_reasoning = True
            cost = cost_usd(model, reply.input_tokens, reply.output_tokens)
        except Exception as error:
            # Any failure (rate limit after the last try, auth, timeout, empty reply) still gets a row.
            self._log(model, 0, 0, start, cost=0.0, cached=False, attempts=attempts, error=repr(error))
            raise

        with self._db() as db:
            db.execute(
                "INSERT OR REPLACE INTO llm_cache (key, model, text, input_tokens, output_tokens,"
                " from_reasoning) VALUES (?, ?, ?, ?, ?, ?)",
                (key, model, reply.text, reply.input_tokens, reply.output_tokens, from_reasoning),
            )
        self._log(model, reply.input_tokens, reply.output_tokens, start, cost, cached=False,
                  attempts=attempts, from_reasoning=from_reasoning)
        return Completion(
            text=reply.text,
            model=model,
            input_tokens=reply.input_tokens,
            output_tokens=reply.output_tokens,
            cached=False,
            from_reasoning=from_reasoning,
        )

    def _log(
        self,
        model: str,
        input_tokens: int,
        output_tokens: int,
        start: float,
        cost: float,
        cached: bool,
        attempts: int,
        error: str | None = None,
        from_reasoning: bool = False,
    ) -> None:
        # Latency is what the caller waited, so it includes any backoff sleeps.
        latency_ms = (time.perf_counter() - start) * 1000
        with self._db() as db:
            db.execute(
                "INSERT INTO llm_calls (model, input_tokens, output_tokens, latency_ms, cost_usd,"
                " cached, attempts, error, from_reasoning) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (model, input_tokens, output_tokens, latency_ms, cost, cached, attempts, error,
                 from_reasoning),
            )

    def call_log(self) -> list[CallLogRow]:
        """Every logged call, oldest first."""
        with self._db() as db:
            rows = db.execute(
                "SELECT created_at, model, input_tokens, output_tokens, latency_ms, cost_usd,"
                " cached, attempts, error, from_reasoning FROM llm_calls ORDER BY id"
            ).fetchall()
        return [
            CallLogRow(
                created_at=r[0],
                model=r[1],
                input_tokens=r[2],
                output_tokens=r[3],
                latency_ms=r[4],
                cost_usd=r[5],
                cached=bool(r[6]),
                attempts=r[7],
                error=r[8],
                from_reasoning=bool(r[9]),
            )
            for r in rows
        ]


def trailing_json(reasoning: str) -> str | None:
    """The JSON object the reasoning ends with, or None.

    Groq's gpt-oss-120b sometimes writes its reply at the very end of its reasoning and sends an
    empty answer (seen on the reader prompt, 30 Nov). The object must run to the end of the text,
    so a JSON-like phrase in the middle of its thinking is never taken as the answer."""
    decoder = json.JSONDecoder()
    end = len(reasoning.rstrip())
    for start, char in enumerate(reasoning):
        if char != "{":
            continue
        try:
            value, stop = decoder.raw_decode(reasoning, start)  # stop: where the object ends.
        except json.JSONDecodeError:
            continue
        if isinstance(value, dict) and stop == end:
            return reasoning[start:end]  # Left to right, so the outermost object wins.
    return None


def cache_key(model: str, messages: Messages, temperature: float, max_tokens: int | None) -> str:
    """Same request in, same key out. sort_keys makes the JSON text stable."""
    request = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    return hashlib.sha256(json.dumps(request, sort_keys=True).encode("utf-8")).hexdigest()


def cost_usd(model: str, input_tokens: int, output_tokens: int) -> float:
    input_price, output_price = PRICES_USD_PER_MILLION[model]
    return (input_tokens * input_price + output_tokens * output_price) / 1_000_000


class OpenAICompatibleProvider:
    """The real provider: picks Gemini or Groq by model name and calls it."""

    def __init__(self) -> None:
        load_dotenv()
        self.clients: dict[str, openai.OpenAI] = {}

    def _client(self, provider: str) -> openai.OpenAI:
        if provider not in self.clients:
            base_url, key_name = PROVIDERS[provider]
            # max_retries=0: the gateway does the retrying, so every wait is ours and logged.
            self.clients[provider] = openai.OpenAI(
                api_key=os.environ[key_name], base_url=base_url, max_retries=0
            )
        return self.clients[provider]

    def __call__(
        self, model: str, messages: Messages, temperature: float, max_tokens: int | None
    ) -> ProviderReply:
        client = self._client(MODEL_PROVIDER[model])
        try:
            response = client.chat.completions.create(
                model=model,
                messages=messages,  # type: ignore[arg-type]
                temperature=temperature,
                max_tokens=max_tokens,
            )
        except openai.RateLimitError as error:
            raise RateLimited(str(error)) from error
        usage = response.usage
        message = response.choices[0].message
        return ProviderReply(
            text=message.content or "",
            reasoning=getattr(message, "reasoning", None) or "",  # Groq's extra field.
            input_tokens=usage.prompt_tokens if usage else 0,
            output_tokens=usage.completion_tokens if usage else 0,
        )


_default_gateway: Gateway | None = None


def complete(
    model: str, messages: Messages, temperature: float = 0.0, max_tokens: int | None = None
) -> Completion:
    """The one function the rest of StoreScout calls."""
    global _default_gateway
    if _default_gateway is None:
        _default_gateway = Gateway(DEFAULT_DB_PATH, OpenAICompatibleProvider())
    return _default_gateway.complete(model, messages, temperature, max_tokens)


if __name__ == "__main__":
    # Smoke check: one real call per provider. Run it twice and the second run is all cache hits.
    for name in MODEL_PROVIDER:
        answer = complete(name, [{"role": "user", "content": "Reply with the single word: ready"}])
        print(f"{name}: {answer.text.strip()!r} (cached={answer.cached})")
