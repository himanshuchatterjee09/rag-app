from azure.search.documents import SearchClient
from azure.search.documents.indexes import SearchIndexClient
from azure.search.documents.indexes.models import (
    SearchIndex,
    SearchField,
    SearchFieldDataType,
    SimpleField,
    SearchableField,
    VectorSearch,
    HnswAlgorithmConfiguration,
    VectorSearchProfile,
    SemanticConfiguration,
    SemanticSearch,
    SemanticPrioritizedFields,
    SemanticField,
)
from azure.search.documents.models import VectorizedQuery
from azure.core.credentials import AzureKeyCredential
from app.config import settings
from app.models import Document, Source
from app.services.embedding_service import EmbeddingService
import logging

logger = logging.getLogger(__name__)


class SearchService:
    def __init__(self):
        credential = AzureKeyCredential(settings.azure_search_key)
        self.search_client = SearchClient(
            endpoint=settings.azure_search_endpoint,
            index_name=settings.azure_search_index_name,
            credential=credential,
        )
        self.index_client = SearchIndexClient(
            endpoint=settings.azure_search_endpoint,
            credential=credential,
        )
        self.embedding_service = EmbeddingService()

    def ensure_index_exists(self):
        try:
            self.index_client.get_index(settings.azure_search_index_name)
            logger.info(f"Index '{settings.azure_search_index_name}' already exists")
        except Exception:
            logger.info(f"Creating index '{settings.azure_search_index_name}'")
            self._create_index()

    def _create_index(self):
        fields = [
            SimpleField(name="id", type=SearchFieldDataType.String, key=True, filterable=True),
            SearchableField(name="content", type=SearchFieldDataType.String, analyzer_name="en.microsoft"),
            SearchableField(name="title", type=SearchFieldDataType.String, analyzer_name="en.microsoft"),
            SimpleField(name="url", type=SearchFieldDataType.String, filterable=True),
            SimpleField(name="metadata", type=SearchFieldDataType.String),
            SearchField(
                name="content_vector",
                type=SearchFieldDataType.Collection(SearchFieldDataType.Single),
                searchable=True,
                vector_search_dimensions=settings.azure_openai_embedding_dimensions,
                vector_search_profile_name="hnsw-profile",
            ),
        ]

        vector_search = VectorSearch(
            algorithms=[HnswAlgorithmConfiguration(name="hnsw-algo")],
            profiles=[VectorSearchProfile(name="hnsw-profile", algorithm_configuration_name="hnsw-algo")],
        )

        semantic_config = SemanticConfiguration(
            name="semantic-config",
            prioritized_fields=SemanticPrioritizedFields(
                content_fields=[SemanticField(field_name="content")],
                title_field=SemanticField(field_name="title"),
            ),
        )

        index = SearchIndex(
            name=settings.azure_search_index_name,
            fields=fields,
            vector_search=vector_search,
            semantic_search=SemanticSearch(configurations=[semantic_config]),
        )
        self.index_client.create_index(index)
        logger.info(f"Index '{settings.azure_search_index_name}' created")

    def index_documents(self, documents: list[Document]):
        contents = [doc.content for doc in documents]
        embeddings = self.embedding_service.get_embeddings_batch(contents)

        docs_to_upload = []
        for doc, embedding in zip(documents, embeddings):
            docs_to_upload.append({
                "id": doc.id,
                "content": doc.content,
                "title": doc.title or "",
                "url": doc.url or "",
                "metadata": str(doc.metadata or {}),
                "content_vector": embedding,
            })

        result = self.search_client.upload_documents(documents=docs_to_upload)
        logger.info(f"Indexed {len(docs_to_upload)} documents")
        return result

    def search(self, query: str, top_k: int = 5) -> list[Source]:
        query_embedding = self.embedding_service.get_embedding(query)

        vector_query = VectorizedQuery(
            vector=query_embedding,
            k_nearest_neighbors=top_k,
            fields="content_vector",
        )

        # Hybrid search: keyword + vector
        results = self.search_client.search(
            search_text=query,
            vector_queries=[vector_query],
            select=["id", "content", "title", "url"],
            top=top_k,
        )

        sources = []
        for result in results:
            sources.append(Source(
                id=result["id"],
                content=result["content"],
                score=result.get("@search.score", 0.0),
                title=result.get("title") or None,
                url=result.get("url") or None,
            ))
        return sources
