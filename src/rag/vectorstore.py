"""Chroma vector store for retention playbooks."""
from __future__ import annotations

import os
from pathlib import Path
from typing import List

from langchain_community.document_loaders import DirectoryLoader, TextLoader
from langchain_community.vectorstores import Chroma
from langchain_community.embeddings import OllamaEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter

PLAYBOOK_DIR = Path(os.getenv("PLAYBOOK_DIR", "playbooks"))
CHROMA_DIR = Path(os.getenv("CHROMA_DIR", ".chroma"))
COLLECTION = "retention_playbooks"


def _embeddings():
    return OllamaEmbeddings(
        model=os.getenv("EMBEDDING_MODEL", "nomic-embed-text"),
        base_url=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434"),
    )


def build_vectorstore(force_rebuild: bool = False) -> Chroma:
    """Load playbooks into Chroma. Rebuilds if force_rebuild or empty."""
    if not PLAYBOOK_DIR.exists():
        raise FileNotFoundError(f"Playbook dir not found: {PLAYBOOK_DIR.resolve()}")

    embeddings = _embeddings()
    persist_dir = str(CHROMA_DIR)

    if not force_rebuild and CHROMA_DIR.exists() and any(CHROMA_DIR.iterdir()):
        return Chroma(
            collection_name=COLLECTION,
            embedding_function=embeddings,
            persist_directory=persist_dir,
        )

    loader = DirectoryLoader(
        str(PLAYBOOK_DIR),
        glob="**/*.md",
        loader_cls=TextLoader,
        loader_kwargs={"encoding": "utf-8"},
    )
    docs = loader.load()
    if not docs:
        raise ValueError(f"No playbooks found in {PLAYBOOK_DIR.resolve()}")

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=600,
        chunk_overlap=80,
        separators=["\n## ", "\n# ", "\n\n", "\n", " "],
    )
    chunks = splitter.split_documents(docs)
    for c in chunks:
        c.metadata.setdefault("source", "playbook")

    store = Chroma.from_documents(
        documents=chunks,
        embedding=embeddings,
        collection_name=COLLECTION,
        persist_directory=persist_dir,
    )
    store.persist()
    return store


def get_retriever(k: int = 3):
    store = build_vectorstore()
    return store.as_retriever(search_kwargs={"k": k})
