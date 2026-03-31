"""
Document loader for the RAG application.

Loads documents from the knowledge-base.json file and returns them as
a list of dicts with id, title, content, and category fields.
"""

import json
import os
from pathlib import Path


def load_documents(path: str | None = None) -> list[dict]:
    """
    Load documents from the knowledge base JSON file.

    Args:
        path: Optional path to knowledge-base.json. Defaults to
              ../../data/knowledge-base.json relative to examples/python/.

    Returns:
        List of document dicts with keys: id, title, content, category.
    """
    if path is None:
        # Default path: repo_root/data/knowledge-base.json
        path = str(
            Path(__file__).resolve().parent.parent.parent.parent
            / "data"
            / "knowledge-base.json"
        )

    if not os.path.exists(path):
        raise FileNotFoundError(f"Knowledge base not found at: {path}")

    with open(path, "r", encoding="utf-8") as f:
        documents = json.load(f)

    print(f"  Loaded {len(documents)} documents from knowledge base")
    return documents
