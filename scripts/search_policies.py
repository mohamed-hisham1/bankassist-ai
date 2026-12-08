import sys

from app.db.session import SessionLocal
from app.rag.embedder import GeminiEmbedder
from app.rag.retriever import PolicyRetriever


def main() -> None:
    if len(sys.argv) < 2:
        print('usage: python -m scripts.search_policies "your question here"')
        return

    query = " ".join(sys.argv[1:])
    with SessionLocal() as session:
        result = PolicyRetriever(session, GeminiEmbedder(), top_k=5).search(query)

    print(f"query:  {query}")
    print(f"status: {result.status.value}")
    for rank, chunk in enumerate(result.chunks, start=1):
        print(f"{rank}. distance={chunk.distance:.3f}  {chunk.chunk_id}  ({chunk.section_title})")


if __name__ == "__main__":
    main()