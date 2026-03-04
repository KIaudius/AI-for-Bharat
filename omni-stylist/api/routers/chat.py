from __future__ import annotations

import base64
import uuid
from typing import Any, Dict

from fastapi import APIRouter, HTTPException
from langchain_core.messages import HumanMessage

from agent.graph import agent
from agent.state import ShoppingState, default_state
from api.routers.search import _to_recommendation
from schemas.chat import ChatRequest, ChatResponse

router = APIRouter()

# In-memory session store (dict[session_id, ShoppingState])
# In production this would be backed by Redis.
_sessions: Dict[str, ShoppingState] = {}


@router.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest) -> ChatResponse:
    """Conversational shopping endpoint with session continuity."""
    session_id = request.session_id

    # Retrieve or create session state
    if session_id in _sessions:
        state = dict(_sessions[session_id])
        # Update the query with the new message
        state["user_query"] = request.message
        state["step"] = "intent"
        state["search_candidates"] = []
        state["filtered_products"] = []
        state["final_recommendations"] = []
        state["clarification_needed"] = False
        state["clarification_question"] = None
        raw_msgs = state.get("messages")
        existing_msgs: list[Any] = list(raw_msgs) if isinstance(raw_msgs, list) else []
        existing_msgs.append(HumanMessage(content=request.message))
        state["messages"] = existing_msgs
    else:
        state = default_state(
            user_query=request.message,
            session_id=session_id,
        )
        state["messages"] = [HumanMessage(content=request.message)]

    if request.image:
        try:
            state["image_data"] = base64.b64decode(request.image)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"Invalid image: {exc}") from exc

    try:
        result = await agent.ainvoke(state)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Agent error: {exc}") from exc

    # Persist updated state
    _sessions[session_id] = result  # type: ignore[assignment]

    recs_raw = result.get("final_recommendations") or []
    clarification = result.get("clarification_question")

    if recs_raw:
        recommendations = [_to_recommendation(r) for r in recs_raw[:5]]
        return ChatResponse(
            session_id=session_id,
            response_type="products",
            message=f"Found {len(recommendations)} products for you!",
            products=recommendations,
            context=_extract_context(result),
        )

    if clarification:
        return ChatResponse(
            session_id=session_id,
            response_type="clarification",
            message=clarification,
            clarification_question=clarification,
            context=_extract_context(result),
        )

    return ChatResponse(
        session_id=session_id,
        response_type="message",
        message="I'm processing your request. Could you give me more details?",
        context=_extract_context(result),
    )


def _extract_context(state: Any) -> Dict[str, Any]:
    return {
        "occasion": state.get("occasion"),
        "season": state.get("season"),
        "category": state.get("category"),
        "budget_max": state.get("budget_max"),
        "colors": state.get("colors") or [],
        "step": state.get("step"),
    }
