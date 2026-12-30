"""基于当前错题上下文的答疑。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from .. import auth, chat_store, llm, prompts, security
from ..models import AskRequest
from ..store import knowledge as knowledge_store

router = APIRouter(prefix="/api/mistakes/{mistake_id}", tags=["chat"])


@router.post("/ask")
def ask(
    req: AskRequest,
    mistake: dict = Depends(auth.get_owned_mistake),
    user: dict = Depends(auth.get_current_user),
):
    security.hit(f"ask:{user['id']}", 10, 60, "提问过于频繁，请稍后再问")
    question = req.question.strip()
    if not question:
        raise HTTPException(400, "问题不能为空")
    kp = knowledge_store.get_knowledge_point(int(mistake["knowledge_point_id"]))
    messages = [{"role": "system", "content": prompts.CHAT_SYSTEM}]
    messages.append({
        "role": "system",
        "content": prompts.chat_mistake_context(mistake, kp),
    })
    with chat_store.chat_lock(int(mistake["id"])):
        messages.extend(chat_store.recent_chat(int(mistake["id"])))
        messages.append({"role": "user", "content": question})
        answer = llm.deepseek_chat(messages)
        chat_store.add_chat_exchange(int(mistake["id"]), question, answer)
    return {"answer": answer}


@router.get("/chat")
def get_chat(
    limit: int = 100, before_id: int | None = None,
    mistake: dict = Depends(auth.get_owned_mistake),
):
    limit = max(1, min(limit, 200))
    messages, has_more = chat_store.get_chat_page(int(mistake["id"]), limit, before_id)
    return {"messages": messages, "has_more": has_more}
