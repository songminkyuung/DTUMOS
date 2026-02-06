"""
LLM Provider Abstraction Layer.

Provides a unified interface for LLM providers (Google Gemini, Anthropic, OpenAI).
Default: Google Gemini Flash via google-genai SDK.
"""

import os
from dataclasses import dataclass, field
from enum import Enum
from typing import AsyncIterator, Dict, List, Optional, Protocol, runtime_checkable


class LLMProvider(str, Enum):
    GOOGLE = "google"
    ANTHROPIC = "anthropic"
    OPENAI = "openai"


@dataclass
class LLMMessage:
    role: str  # "user" | "model" (Google) / "assistant" (others)
    content: str


@dataclass
class LLMResponse:
    content: str
    model: str
    usage: Dict[str, int] = field(default_factory=dict)
    function_call: Optional[Dict] = None  # {"name": str, "args": dict}


@runtime_checkable
class LLMClient(Protocol):
    async def generate(
        self,
        messages: List[LLMMessage],
        system_prompt: str = "",
        temperature: float = 0.3,
    ) -> LLMResponse: ...

    async def stream(
        self,
        messages: List[LLMMessage],
        system_prompt: str = "",
        temperature: float = 0.3,
    ) -> AsyncIterator[str]: ...

    async def generate_with_tools(
        self,
        messages: List[LLMMessage],
        tools: List[Dict],
        system_prompt: str = "",
        temperature: float = 0.3,
    ) -> LLMResponse: ...


class GoogleClient:
    """Google Gemini client via google-genai SDK."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: str = "gemini-2.0-flash",
    ):
        from google import genai

        resolved_key = api_key or os.environ.get("GOOGLE_API_KEY") or os.environ.get("GEMINI_API_KEY")
        if not resolved_key:
            raise ValueError(
                "Google API key required. Set GOOGLE_API_KEY or GEMINI_API_KEY environment variable."
            )
        self.client = genai.Client(api_key=resolved_key)
        self.model = model

    def _to_google_messages(self, messages: List[LLMMessage]) -> list:
        """Convert LLMMessage list to Google genai format."""
        result = []
        for msg in messages:
            role = "model" if msg.role in ("assistant", "model") else "user"
            result.append({"role": role, "parts": [{"text": msg.content}]})
        return result

    async def generate(
        self,
        messages: List[LLMMessage],
        system_prompt: str = "",
        temperature: float = 0.3,
    ) -> LLMResponse:
        from google.genai import types

        google_messages = self._to_google_messages(messages)
        config = types.GenerateContentConfig(
            system_instruction=system_prompt if system_prompt else None,
            temperature=temperature,
        )

        response = await self.client.aio.models.generate_content(
            model=self.model,
            contents=google_messages,
            config=config,
        )

        usage = {}
        if response.usage_metadata:
            usage = {
                "input_tokens": response.usage_metadata.prompt_token_count or 0,
                "output_tokens": response.usage_metadata.candidates_token_count or 0,
            }

        return LLMResponse(
            content=response.text or "",
            model=self.model,
            usage=usage,
        )

    async def generate_with_tools(
        self,
        messages: List[LLMMessage],
        tools: List[Dict],
        system_prompt: str = "",
        temperature: float = 0.3,
    ) -> LLMResponse:
        """Generate response with function calling support.

        Args:
            tools: List of function declarations, each with "name", "description",
                   and "parameters" (JSON Schema object).
        """
        from google.genai import types

        google_messages = self._to_google_messages(messages)

        # Build Google Tool from declarations
        func_declarations = []
        for tool_def in tools:
            func_declarations.append(
                types.FunctionDeclaration(
                    name=tool_def["name"],
                    description=tool_def.get("description", ""),
                    parameters=tool_def.get("parameters"),
                )
            )

        config = types.GenerateContentConfig(
            system_instruction=system_prompt if system_prompt else None,
            temperature=temperature,
            tools=[types.Tool(function_declarations=func_declarations)],
        )

        response = await self.client.aio.models.generate_content(
            model=self.model,
            contents=google_messages,
            config=config,
        )

        usage = {}
        if response.usage_metadata:
            usage = {
                "input_tokens": response.usage_metadata.prompt_token_count or 0,
                "output_tokens": response.usage_metadata.candidates_token_count or 0,
            }

        # Check for function call in response
        function_call = None
        content = ""

        if response.candidates and response.candidates[0].content.parts:
            for part in response.candidates[0].content.parts:
                if part.function_call:
                    fc = part.function_call
                    function_call = {
                        "name": fc.name,
                        "args": dict(fc.args) if fc.args else {},
                    }
                elif part.text:
                    content += part.text

        return LLMResponse(
            content=content,
            model=self.model,
            usage=usage,
            function_call=function_call,
        )

    async def stream(
        self,
        messages: List[LLMMessage],
        system_prompt: str = "",
        temperature: float = 0.3,
    ) -> AsyncIterator[str]:
        from google.genai import types

        google_messages = self._to_google_messages(messages)
        config = types.GenerateContentConfig(
            system_instruction=system_prompt if system_prompt else None,
            temperature=temperature,
        )

        response = await self.client.aio.models.generate_content_stream(
            model=self.model,
            contents=google_messages,
            config=config,
        )

        async for chunk in response:
            if chunk.text:
                yield chunk.text


def create_llm_client(
    provider: LLMProvider = LLMProvider.GOOGLE,
    **kwargs,
) -> LLMClient:
    """Factory function for creating LLM clients."""
    if provider == LLMProvider.GOOGLE:
        return GoogleClient(**kwargs)
    raise ValueError(f"Unsupported provider: {provider}. Currently only 'google' is implemented.")
