"""Small extractive RAG. Each row is one answer with its own source ID."""
import json
import re

from .store import DATA

ROWS = [row for name in ("faq.json", "prices.json")
        for row in json.loads((DATA / name).read_text(encoding="utf-8"))]


def retrieve(question):
    # Phrase matching is inspectable for four records and needs no embedding API.
    # Keep Hindi combining marks intact. A generic word like "cost" is not a hit.
    query = " ".join(question.lower().split())
    hits = [row for row in ROWS if any(re.search(r"(?<!\w)" + re.escape(term) + r"(?!\w)", query)
                                      for term in row["phrases"])]
    hindi = bool(re.search("[\u0900-\u097f]", query))
    # A known inspection fee must never become a quote for an unknown repair.
    if len(hits) != 1 or re.search(r"repair|parts|मरम्मत|पुर्ज", query):
        answer = ("मुझे इसका जवाब नहीं पता। मैं इसे टीम को भेज रहा हूँ।" if hindi else
                  "I don't know that from our FAQ or prices. I'll pass it to a person.")
        return {"source": None, "answer": answer}
    row = hits[0]
    return {"source": row["source"], "answer": row["hi" if hindi else "en"]}
