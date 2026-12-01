"""Document tools over a supplied synthetic corpus."""

import json
from functools import cached_property

from agent_runtime_lab.pipelines.docs import build_doc_index, read_doc, revision_notes, search_docs


class DocumentTools:
    def __init__(self, documents: list[dict], *, revisions: bool = True) -> None:
        self.documents = documents
        self.revisions = revisions

    @cached_property
    def index(self):
        return build_doc_index(self.documents)

    def search(self, query: str, k: int = 5) -> str:
        return json.dumps(search_docs(self.index, query, k))

    def read(self, doc_id: str, start_line: int = 1) -> str:
        window = read_doc(self.index, doc_id, start_line)
        notes = revision_notes(self.index, window) if self.revisions else []
        prefix = "Check these linked revisions:\n" + "\n".join(notes) + "\n\n" if notes else ""
        return f"{doc_id}, lines {start_line}-{window['end_line']}\n{prefix}{window['text']}"
