"""The policy assistant as a LangGraph agent.

    route ─┬─ greeting / domain_general ─► converse ─────────────────────────────┐
           ├─ off_topic ─────────────────► refuse ───────────────────────────────┤
           └─ policy ─► retrieve ─► answer ─► (verified citation?) ─yes──────────┼─► finalize
                           ▲                          │ no, searched once only   │
                           └──────── rewrite ◄────────┘                          │

- route: an LLM call classifies the message, so only policy questions touch the company graph. Greetings and
  general questions are answered without retrieval, and off-topic requests get a fixed refusal that no model
  output can override.
- retrieve / answer: the grounded answer, with every citation checked against the retrieved nodes.
- rewrite: when no citation could be verified, the agent words the search differently and tries once more,
  unless the second search finds the same passages.
"""

import logging
from dataclasses import dataclass
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from prompts.assistant import (
    CONVERSATION_INSTRUCTION,
    OFF_TOPIC_REPLY,
    REWRITE_INSTRUCTION,
    ROUTER_INSTRUCTION,
    build_conversation_prompt,
    build_rewrite_prompt,
    build_router_prompt,
)
from schemas.assistant import AssistantRoute, ConversationReply, QueryRewrite
from services.assistant.answerer import PolicyAnswerer, VerifiedAnswer
from services.assistant.policy_search import PolicyContext, PolicySearch
from services.gap_analysis.context import render_evidence
from utils.embedding_model import EmbeddingModel
from utils.llm import GeminiLLM, LLMError

logger = logging.getLogger(__name__)

MAX_SEARCHES = 2
CONVERSATIONAL = {"greeting", "domain_general"}


class AssistantState(TypedDict, total=False):
    question: str
    intent: str
    search_query: str
    tried_queries: list[str]
    searches: int
    context: PolicyContext
    rendered: str
    verified: VerifiedAnswer
    unchanged: bool
    stop: bool
    notes: list[str]
    steps: list[str]


@dataclass
class AgentResult:
    answer: VerifiedAnswer
    context: PolicyContext | None
    rendered: str
    intent: str
    steps: list[str]


class AssistantAgent:
    def __init__(self, llm: GeminiLLM, embedder: EmbeddingModel):
        self.llm = llm
        self.search = PolicySearch(embedder)
        self.answerer = PolicyAnswerer(llm)
        self.graph = self._build()

    def _build(self):
        graph = StateGraph(AssistantState)
        graph.add_node("route", self._route)
        graph.add_node("converse", self._converse)
        graph.add_node("refuse", self._refuse)
        graph.add_node("retrieve", self._retrieve)
        graph.add_node("answer", self._answer)
        graph.add_node("rewrite", self._rewrite)
        graph.add_node("finalize", self._finalize)

        graph.add_edge(START, "route")
        graph.add_conditional_edges("route", self._after_route, ["converse", "refuse", "retrieve"])
        graph.add_edge("converse", "finalize")
        graph.add_edge("refuse", "finalize")
        graph.add_conditional_edges("retrieve", self._after_retrieve, ["answer", "finalize"])
        graph.add_conditional_edges("answer", self._after_answer, ["rewrite", "finalize"])
        graph.add_conditional_edges("rewrite", self._after_rewrite, ["retrieve", "finalize"])
        graph.add_edge("finalize", END)
        return graph.compile()

    def mermaid(self) -> str:
        return self.graph.get_graph().draw_mermaid()

    async def run(self, question: str) -> AgentResult:
        state = await self.graph.ainvoke({"question": question, "searches": 0, "tried_queries": [], "notes": [], "steps": []})
        logger.info("Assistant path: %s", " > ".join(state["steps"]))
        return AgentResult(
            answer=state["verified"],
            context=state.get("context"),
            rendered=state.get("rendered", ""),
            intent=state["intent"],
            steps=state["steps"],
        )

    @staticmethod
    def _visit(state: AssistantState, step: str) -> list[str]:
        return [*state["steps"], step]

    # --- nodes ---

    async def _route(self, state: AssistantState) -> dict:
        try:
            route = await self.llm.generate_json(build_router_prompt(state["question"]), AssistantRoute, ROUTER_INSTRUCTION)
            intent = route.intent
        except LLMError as error:
            logger.warning("Routing failed, treating the message as a policy question: %s", error)
            intent = "policy"
        return {"intent": intent, "steps": self._visit(state, f"route:{intent}")}

    async def _converse(self, state: AssistantState) -> dict:
        reply = await self.llm.generate_json(
            build_conversation_prompt(state["question"]), ConversationReply, CONVERSATION_INSTRUCTION
        )
        return {
            "verified": VerifiedAnswer(reply.answer, "general", False, [], None),
            "steps": self._visit(state, "converse"),
        }

    async def _refuse(self, state: AssistantState) -> dict:
        return {
            "verified": VerifiedAnswer(OFF_TOPIC_REPLY, "general", False, [], None),
            "steps": self._visit(state, "refuse"),
        }

    async def _retrieve(self, state: AssistantState) -> dict:
        query = state.get("search_query") or state["question"]
        context = await self.search.search(query)
        previous = state.get("context")
        unchanged = previous is not None and {n.id for n in previous.nodes} == {n.id for n in context.nodes}
        return {
            "context": context,
            "rendered": render_evidence(context.nodes),
            "searches": state["searches"] + 1,
            "tried_queries": [*state["tried_queries"], query],
            "unchanged": unchanged,
            "steps": self._visit(state, "retrieve"),
        }

    async def _answer(self, state: AssistantState) -> dict:
        verified = await self.answerer.answer(state["question"], state["context"], state["rendered"])
        return {"verified": verified, "steps": self._visit(state, "answer")}

    async def _rewrite(self, state: AssistantState) -> dict:
        try:
            rewrite = await self.llm.generate_json(
                build_rewrite_prompt(state["question"], state["tried_queries"]), QueryRewrite, REWRITE_INSTRUCTION
            )
        except LLMError as error:
            logger.warning("Could not rewrite the search, keeping the first answer: %s", error)
            return {"stop": True, "steps": self._visit(state, "rewrite:failed")}
        query = rewrite.search_query.strip()
        if not query or query.lower() in {tried.lower() for tried in state["tried_queries"]}:
            return {"stop": True, "steps": self._visit(state, "rewrite:same")}
        return {"search_query": query, "steps": self._visit(state, "rewrite")}

    async def _finalize(self, state: AssistantState) -> dict:
        verified = state["verified"]
        notes = [*verified.validation_notes, *state["notes"]]
        if state["searches"] > 1:
            notes.append("Searched again with: " + state["tried_queries"][-1])
        notes.append("Agent path: " + " > ".join([*state["steps"], "finalize"]))
        verified.validation_notes = notes
        return {"verified": verified, "steps": self._visit(state, "finalize")}

    # --- edges ---

    @staticmethod
    def _after_route(state: AssistantState) -> str:
        if state["intent"] in CONVERSATIONAL:
            return "converse"
        return "refuse" if state["intent"] == "off_topic" else "retrieve"

    @staticmethod
    def _after_retrieve(state: AssistantState) -> str:
        return "finalize" if state["unchanged"] else "answer"

    @staticmethod
    def _after_answer(state: AssistantState) -> str:
        if not state["verified"].grounded and state["searches"] < MAX_SEARCHES:
            return "rewrite"
        return "finalize"

    @staticmethod
    def _after_rewrite(state: AssistantState) -> str:
        return "finalize" if state.get("stop") else "retrieve"
