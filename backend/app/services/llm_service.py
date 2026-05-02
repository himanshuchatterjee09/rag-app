from openai import AzureOpenAI
from app.config import settings
from app.models import Source
from typing import Iterator
import logging

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are a helpful assistant that answers questions based only on the provided context documents.

Guidelines:
- Answer the user's question using ONLY information from the provided context.
- Always cite the relevant source numbers [1], [2], etc. inline in your answer.
- If the context does not contain enough information to fully answer the question, clearly state what is missing.
- Be concise and factual. Avoid speculation beyond what the documents support.
- If multiple sources support a point, cite all of them.
- Format your answer in clear, readable prose."""


class LLMService:
    def __init__(self):
        self.client = AzureOpenAI(
            azure_endpoint=settings.azure_openai_endpoint,
            api_key=settings.azure_openai_key,
            api_version=settings.azure_openai_chat_api_version,
        )

    def _build_context(self, sources: list[Source]) -> str:
        return "\n\n".join([
            f"[{i + 1}] {('**' + source.title + '**\n') if source.title else ''}{source.content}"
            for i, source in enumerate(sources)
        ])

    def generate_answer(self, question: str, sources: list[Source]) -> str:
        context = self._build_context(sources)

        response = self.client.chat.completions.create(
            model=settings.azure_openai_chat_deployment,
            max_tokens=2048,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": f"Context documents:\n\n{context}\n\n---\n\nQuestion: {question}"},
            ],
        )

        logger.debug("Token usage — input: %d, output: %d",
                     response.usage.prompt_tokens, response.usage.completion_tokens)
        return response.choices[0].message.content

    def stream_answer(self, question: str, sources: list[Source]) -> Iterator[str]:
        context = self._build_context(sources)

        stream = self.client.chat.completions.create(
            model=settings.azure_openai_chat_deployment,
            max_tokens=2048,
            stream=True,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": f"Context documents:\n\n{context}\n\n---\n\nQuestion: {question}"},
            ],
        )

        for chunk in stream:
            if chunk.choices and chunk.choices[0].delta.content:
                yield chunk.choices[0].delta.content
