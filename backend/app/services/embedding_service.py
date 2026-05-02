from openai import AzureOpenAI
from app.config import settings
import logging

logger = logging.getLogger(__name__)


class EmbeddingService:
    def __init__(self):
        self.client = AzureOpenAI(
            azure_endpoint=settings.azure_openai_endpoint,
            api_key=settings.azure_openai_key,
            api_version=settings.azure_openai_api_version,
        )

    def get_embedding(self, text: str) -> list[float]:
        text = text.replace("\n", " ").strip()
        response = self.client.embeddings.create(
            input=text,
            model=settings.azure_openai_embedding_deployment,
        )
        return response.data[0].embedding

    def get_embeddings_batch(self, texts: list[str]) -> list[list[float]]:
        cleaned = [t.replace("\n", " ").strip() for t in texts]
        response = self.client.embeddings.create(
            input=cleaned,
            model=settings.azure_openai_embedding_deployment,
        )
        return [item.embedding for item in response.data]
