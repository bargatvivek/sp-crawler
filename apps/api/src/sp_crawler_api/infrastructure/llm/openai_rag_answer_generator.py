from openai import AsyncOpenAI

from sp_crawler_api.application.dtos.rag_dto import RagChunkDto
from sp_crawler_api.application.ports.rag_answer_generator import RagAnswerGenerator


class OpenAiRagAnswerGenerator(RagAnswerGenerator):
    def __init__(self, api_key: str, model: str = "gpt-4o-mini") -> None:
        self._client = AsyncOpenAI(api_key=api_key) if api_key else None
        self._model = model

    async def generate_answer(self, query: str, citations: list[RagChunkDto]) -> str:
        if not citations:
            return "No matching content was found for the query."
        if not self._client:
            return self._fallback_answer(query, citations)

        context = self._build_context(citations)
        prompt = (
            "Answer the user question using only the provided citations. "
            "When making a claim, cite references using [C1], [C2], etc.\n\n"
            f"Question:\n{query}\n\n"
            f"Citations:\n{context}"
        )
        response = await self._client.chat.completions.create(
            model=self._model,
            messages=[
                {"role": "system", "content": "You are a precise retrieval QA assistant."},
                {"role": "user", "content": prompt},
            ],
            temperature=0.1,
        )
        content = response.choices[0].message.content if response.choices else ""
        return (content or "").strip() or self._fallback_answer(query, citations)

    def _build_context(self, citations: list[RagChunkDto]) -> str:
        rows: list[str] = []
        for index, citation in enumerate(citations, start=1):
            rows.append(
                f"[C{index}] doc={citation.doc_name} page={citation.page_number} "
                f"url={citation.web_url}\n{citation.text}\n"
            )
        return "\n".join(rows)

    def _fallback_answer(self, query: str, citations: list[RagChunkDto]) -> str:
        top = citations[:3]
        lines = [f"Query: {query}", "Relevant excerpts:"]
        for index, citation in enumerate(top, start=1):
            snippet = citation.text.strip().replace("\n", " ")
            if len(snippet) > 240:
                snippet = f"{snippet[:237]}..."
            lines.append(
                f"[C{index}] {citation.doc_name} (page {citation.page_number}) - {snippet}"
            )
        return "\n".join(lines)
