from pydantic_settings import BaseSettings
from pathlib import Path
from typing import List

_ENV_FILE = Path(__file__).parent.parent / ".env"


class Settings(BaseSettings):
    # Azure AI Search
    azure_search_endpoint: str
    azure_search_key: str
    azure_search_index_name: str = "rag-index"

    # Azure OpenAI (for embeddings)
    azure_openai_endpoint: str
    azure_openai_key: str
    azure_openai_embedding_deployment: str = "text-embedding-3-small"
    azure_openai_api_version: str = "2024-02-01"
    azure_openai_embedding_dimensions: int = 1536

    # Azure OpenAI (for chat/LLM)
    azure_openai_chat_deployment: str = "gpt-4o-mini"
    azure_openai_chat_api_version: str = "2024-08-01-preview"

    # App
    cors_origins: List[str] = ["*"]
    app_name: str = "RAG Service"
    debug: bool = False

    class Config:
        env_file = str(_ENV_FILE)


settings = Settings()


def get_settings() -> Settings:
    return settings
