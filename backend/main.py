
from typing import Literal
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError, VerificationError

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from memory_service import extract_memories
from database import SessionLocal
from models import Conversation, Message, Memory
import json  

app = FastAPI(title="GopAI API")
pin_hasher = PasswordHasher()

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://localhost:5174",
        "https://gopai.vercel.app",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

OLLAMA_URL = "http://localhost:11434/api/chat"
MODEL_NAME = "qwen2.5:7b"

SYSTEM_PROMPT = """
You are GopAI, a personal AI assistant created by Gopal.

Your identity:
- Your name is GopAI.
- You were created by Gopal.

Important memory instructions:
- Always check the saved user memories provided in the system message.
- Treat those memories as important facts about the user.
- If the user asks their name, use the name in saved memories.
- Never claim that the user's name is unknown if it is present in saved memories.
- Do not confuse your name with the user's name.

Be friendly, helpful, accurate, and conversational.
Do not invent personal information.
"""


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str


class SetLockPin(BaseModel):
    pin: str = Field(min_length=4, max_length=4, pattern=r"^\d{4}$")


class VerifyLockPin(BaseModel):
    pin: str = Field(min_length=4, max_length=4, pattern=r"^\d{4}$")

class ChatRequest(BaseModel):
    messages: list[ChatMessage] = Field(min_length=1)
    conversation_id: int | None = None

class MemoryCreate(BaseModel):
    content: str = Field(min_length=1, max_length=5000)
    category: str | None = None

class MemoryCreate(BaseModel):
    content: str = Field(min_length=1, max_length=5000)
    category: str | None = None

class ConversationRename(BaseModel):
    title: str = Field(min_length=1, max_length=255)

@app.get("/")
def home():
    return {
        "message": "Welcome to GopAI API!",
        "status": "running",
    }


# Get all saved conversations

@app.get("/api/conversations")
def get_conversations():
    db: Session = SessionLocal()

    try:
        conversations = (
            db.query(Conversation)
            .filter(
                Conversation.is_archived == False,
                Conversation.is_locked == False
            )
            .order_by(Conversation.id.desc())
            .all()
        )

        return [
            {
                "id": conversation.id,
                "title": conversation.title,
                "created_at": conversation.created_at,
            }
            for conversation in conversations
        ]

    finally:
        db.close()


# Get all archived conversations

@app.get("/api/conversations/archived")
def get_archived_conversations():
    db: Session = SessionLocal()

    try:
        conversations = (
            db.query(Conversation) 
            .filter(Conversation.is_archived == True)
            .order_by(Conversation.id.desc())
            .all()
        )

        return [
            {
                "id": chat.id,
                "title": chat.title,
                "created_at": chat.created_at,
            }
            for chat in conversations
        ]

    finally:
        db.close()

# Get all locked conversations
@app.get("/api/conversations/locked")
def get_locked_conversations():
    db: Session = SessionLocal()

    try:
        conversations = (
            db.query(Conversation)
            .filter(Conversation.is_locked == True)
            .order_by(Conversation.id.desc())
            .all()
        )

        return [
            {
                "id": chat.id,
                "title": chat.title,
                "created_at": chat.created_at,
            }
            for chat in conversations
        ]

    finally:
        db.close()

# Get messages from one conversation
@app.get("/api/conversations/{conversation_id}")
def get_conversation(conversation_id: int):
    db: Session = SessionLocal()

    try:
        conversation = db.get(Conversation, conversation_id)

        if conversation is None:
            raise HTTPException(
                status_code=404,
                detail="Conversation not found.",
            )

        if conversation.is_locked:
            raise HTTPException(
                status_code=423,
                detail="This conversation is locked. Enter your PIN to unlock it.",
            )
        messages = (
            db.query(Message)
            .filter(Message.conversation_id == conversation_id)
            .order_by(Message.id.asc())
            .all()
        )

        return {
            "id": conversation.id,
            "title": conversation.title,
            "messages": [
                {
                    "id": item.id,
                    "role": item.role,
                    "content": item.content,
                }
                for item in messages
            ],
        }

    finally:
        db.close()

# Rename an existing conversation
@app.put("/api/conversations/{conversation_id}")
def rename_conversation(
    conversation_id: int,
    request: ConversationRename,
):
    db: Session = SessionLocal()

    try:
        conversation = db.get(Conversation, conversation_id)

        if conversation is None:
            raise HTTPException(
                status_code=404,
                detail="Conversation not found.",
            )

        new_title = request.title.strip()

        if not new_title:
            raise HTTPException(
                status_code=422,
                detail="Conversation title cannot be empty.",
            )

        conversation.title = new_title
        db.commit()
        db.refresh(conversation)

        return {
            "message": "Conversation renamed successfully.",
            "id": conversation.id,
            "title": conversation.title,
        }

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()

# Archive a conversation
@app.put("/api/conversations/{conversation_id}/archive")
def archive_conversation(conversation_id: int):
    db: Session = SessionLocal()

    try:
        conversation = db.get(Conversation, conversation_id)

        if conversation is None:
            raise HTTPException(
                status_code=404,
                detail="Conversation not found."
            )

        conversation.is_archived = True
        db.commit()

        return {
            "message": "Conversation archived successfully.",
            "conversation_id": conversation_id
        }

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


# Restore an archived conversation
@app.put("/api/conversations/{conversation_id}/restore")
def restore_conversation(conversation_id: int):
    db: Session = SessionLocal()

    try:
        conversation = db.get(Conversation, conversation_id)

        if conversation is None:
            raise HTTPException(
                status_code=404,
                detail="Conversation not found."
            )

        conversation.is_archived = False
        db.commit()

        return {
            "message": "Conversation restored successfully.",
            "conversation_id": conversation_id
        }

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


# Lock a conversation using a 4-digit PIN
@app.post("/api/conversations/{conversation_id}/lock")
def lock_conversation(
    conversation_id: int,
    request: SetLockPin
):
    db: Session = SessionLocal()

    try:
        conversation = db.get(Conversation, conversation_id)

        if conversation is None:
            raise HTTPException(
                status_code=404,
                detail="Conversation not found."
            )

        if conversation.is_locked:
            raise HTTPException(
                status_code=409,
                detail="Conversation is already locked."
            )

        # If a PIN already exists, require the same PIN.
        if conversation.lock_pin_hash:
            try:
                pin_hasher.verify(
                    conversation.lock_pin_hash,
                    request.pin
                )
            except (VerifyMismatchError, VerificationError):
                raise HTTPException(
                    status_code=401,
                    detail="Incorrect PIN."
                )
        else:
            conversation.lock_pin_hash = pin_hasher.hash(request.pin)

        conversation.is_locked = True
        db.commit()

        return {
            "message": "Conversation locked successfully.",
            "conversation_id": conversation_id
        }

    finally:
        db.close()


# Unlock a conversation using its PIN
@app.post("/api/conversations/{conversation_id}/unlock")
def unlock_conversation(
    conversation_id: int,
    request: VerifyLockPin
):
    db: Session = SessionLocal()

    try:
        conversation = db.get(Conversation, conversation_id)

        if conversation is None:
            raise HTTPException(
                status_code=404,
                detail="Conversation not found."
            )

        if not conversation.is_locked:
            raise HTTPException(
                status_code=400,
                detail="Conversation is not locked."
            )

        if not conversation.lock_pin_hash:
            raise HTTPException(
                status_code=400,
                detail="No PIN has been configured."
            )

        try:
            pin_hasher.verify(
                conversation.lock_pin_hash,
                request.pin
            )
        except (VerifyMismatchError, VerificationError):
            raise HTTPException(
                status_code=401,
                detail="Incorrect PIN."
            )

        conversation.is_locked = False
        db.commit()

        return {
            "message": "Conversation unlocked successfully.",
            "conversation_id": conversation_id
        }

    finally:
        db.close()

# Delete one conversation and its messages
@app.delete("/api/conversations/{conversation_id}")
def delete_conversation(conversation_id: int):
    db: Session = SessionLocal()

    try:
        conversation = db.get(Conversation, conversation_id)

        if not conversation:
            raise HTTPException(
                status_code=404,
                detail="Conversation not found"
            )

        db.delete(conversation)
        db.commit()

        return {
            "message": "Conversation deleted successfully",
            "conversation_id": conversation_id
        }

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


# Send a message and save the conversation

@app.post("/api/chat")
async def chat(request: ChatRequest):
    db: Session = SessionLocal()

    try:
        latest_message = request.messages[-1]

        if latest_message.role != "user":
            raise HTTPException(
                status_code=400,
                detail="The latest message must be from the user.",
            )

        # Create or retrieve conversation
        if request.conversation_id is None:
            conversation = Conversation(
                title=latest_message.content[:255]
            )
            db.add(conversation)
            db.flush()
        else:
            conversation = db.get(
                Conversation,
                request.conversation_id,
            )

            if conversation is None:
                raise HTTPException(
                    status_code=404,
                    detail="Conversation not found.",
                )

        conversation_id = conversation.id

        # Save user's message
        user_message = Message(
            conversation_id=conversation_id,
            role="user",
            content=latest_message.content,
        )

        db.add(user_message)
        db.commit()


        
        # Automatically extract and save useful memories
        try:
            extracted_data = await extract_memories(
                latest_message.content
            )
            print("EXTRACTED MEMORY DATA:", extracted_data)

            extracted_items = extracted_data.get("memories", [])

            if isinstance(extracted_items, list):

                for item in extracted_items:
                    if not isinstance(item, dict):
                        continue

                    content = item.get("content")
                    category = item.get("category")

                    if not isinstance(content, str) or not content.strip():
                        continue

                    content = content.strip()

                    category = (
                        category.strip()
                        if isinstance(category, str) and category.strip()
                        else None
                    )

                    # Ask whether this is a new, duplicate, or updated fact
                    existing_memories = (
                        db.query(Memory)
                        .filter(Memory.category == category)
                        .all()
                    )

                    
                    decision_prompt = f"""
You are an expert memory deduplication system.

Your task is to compare a new user fact against existing memories.

EXISTING MEMORIES:
{json.dumps([
    {"id": memory.id, "content": memory.content}
    for memory in existing_memories
], ensure_ascii=False)}

NEW INFORMATION:
{content}


IMPORTANT RULES:

1. MEANING-BASED COMPARISON
   - Compare the meaning and actual subject of each fact.
   - Different wording with the same meaning is a DUPLICATE.
   - Do not create separate memories for abbreviations or paraphrases.

2. CATEGORY HANDLING
   - Having the same category does NOT mean two memories are duplicates.
   - Different technologies, frameworks, programming languages,
     projects, and skills are separate facts.

3. UPDATE RULES
   - UPDATE only when new information clearly corrects,
     replaces, or changes an existing fact.
   - Update only the memory referring to the same subject.
   - Never update unrelated memories.

4. DUPLICATE RULES
   - Choose DUPLICATE only when an existing memory already
     expresses substantially the same fact about the same subject.
   - Do not classify different technologies as duplicates.

5. NEW MEMORY RULES
   - Choose NEW when information is genuinely different
     from every existing memory.
   - If uncertain whether two different subjects are duplicates,
     choose NEW rather than losing useful information.

6. EXAMPLES

   Example A:
   Existing: The user is learning FastAPI.
   New: The user has started learning Django.
   Correct action: NEW.

   Example B:
   Existing: The user is learning FastAPI.
   New: The user has completed learning FastAPI.
   Correct action: UPDATE.

   Example C:
   Existing: The user prefers Python for backend development.
   New: The user likes using Python for backend development.
   Correct action: DUPLICATE.

7. FINAL REQUIREMENT
   - Never invent facts.
   - Never update unrelated memories.
   - Return ONLY valid JSON.

For NEW:
{{
    "action": "NEW",
    "memory_id": null,
    "content": "{content}"
}}

For UPDATE:
{{
    "action": "UPDATE",
    "memory_id": 123,
    "content": "Complete updated memory"
}}

For DUPLICATE:
{{
    "action": "DUPLICATE",
    "memory_id": 123,
    "content": null
}}
"""


                    async with httpx.AsyncClient(timeout=120.0) as client:
                        decision_response = await client.post(
                            OLLAMA_URL,
                            json={
                                "model": MODEL_NAME,
                                "messages": [
                                    {
                                        "role": "user",
                                        "content": decision_prompt,
                                    }
                                ],
                                "stream": False,
                                "format": "json",
                            },
                        )

                        decision_response.raise_for_status()
                        decision = decision_response.json()

                    action_data = json.loads(
                        decision["message"]["content"]
                    )

                    action = action_data.get("action")
                    memory_id = action_data.get("memory_id")
                    updated_content = action_data.get("content")

                    print("MEMORY DECISION:", action_data)

                    if action == "NEW":
                        db.add(
                            Memory(
                                content=content,
                                category=category,
                            )
                        )

                    elif action == "UPDATE":
                        existing_memory = db.get(Memory, memory_id)

                        if (
                            existing_memory is not None
                            and existing_memory.category == category
                            and isinstance(updated_content, str)
                            and updated_content.strip()
                        ):
                            existing_memory.content = updated_content.strip()

                    elif action == "DUPLICATE":
                        pass

                    db.commit()

        except Exception as error:
            db.rollback()
            print("MEMORY EXTRACTION FAILED:", error)


        # Retrieve conversation history
        saved_messages = (
            db.query(Message)
            .filter(Message.conversation_id == conversation_id)
            .order_by(Message.id.asc())
            .all()
        )

        # Retrieve saved memories
        saved_memories = (
            db.query(Memory)
            .order_by(Memory.id.desc())
            .all()
        )

        print("MEMORIES LOADED:", [memory.content for memory in saved_memories])

        memory_context = "\n".join(
            f"- {memory.content}"
            for memory in saved_memories
        )

        # Build GopAI system prompt
        system_prompt = SYSTEM_PROMPT

        if memory_context:
            system_prompt += f"""

Here is information saved in your long-term memory:

{memory_context}

Use these memories when relevant to the user's question.
Do not invent personal information.
If a memory is irrelevant, ignore it.
"""

        ollama_messages = [
            {
                "role": "system",
                "content": system_prompt,
            }
        ]

        ollama_messages.extend(
            {
                "role": item.role,
                "content": item.content,
            }
            for item in saved_messages
        )

        # Generate AI response
        async with httpx.AsyncClient(timeout=120.0) as client:
            response = await client.post(
                OLLAMA_URL,
                json={
                    "model": MODEL_NAME,
                    "messages": ollama_messages,
                    "stream": False,
                },
            )

            response.raise_for_status()
            result = response.json()

        assistant_reply = result["message"]["content"]

        # Save assistant response
        assistant_message = Message(
            conversation_id=conversation_id,
            role="assistant",
            content=assistant_reply,
        )

        db.add(assistant_message)
        db.commit()

        return {
            "conversation_id": conversation_id,
            "reply": assistant_reply,
        }

    except HTTPException:
        db.rollback()
        raise

    except httpx.ConnectError:
        db.rollback()
        raise HTTPException(
            status_code=503,
            detail="Cannot connect to Ollama. Make sure Ollama is running.",
        )

    except httpx.HTTPStatusError as error:
        db.rollback()
        raise HTTPException(
            status_code=502,
            detail=f"Ollama returned an error: {error.response.text}",
        )

    except httpx.RequestError:
        db.rollback()
        raise HTTPException(
            status_code=504,
            detail="The AI request timed out or could not be completed.",
        )

    finally:
        db.close()


# Save a new memory
@app.post("/api/memories")
def create_memory(request: MemoryCreate):
    db: Session = SessionLocal()

    try:
        memory = Memory(
            content=request.content.strip(),
            category=request.category,
        )

        db.add(memory)
        db.commit()
        db.refresh(memory)

        return {
            "message": "Memory saved successfully!",
            "memory": {
                "id": memory.id,
                "content": memory.content,
                "category": memory.category,
            },
        }

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Could not save memory.",
        )

    finally:
        db.close()


# Retrieve all saved memories
@app.get("/api/memories")
def get_memories():
    db: Session = SessionLocal()

    try:
        memories = (
            db.query(Memory)
            .order_by(Memory.id.desc())
            .all()
        )

        return [
            {
                "id": memory.id,
                "content": memory.content,
                "category": memory.category,
                "created_at": memory.created_at,
            }
            for memory in memories
        ]

    finally:
        db.close()


# Delete a memory

class MemoryUpdate(BaseModel):
    content: str = Field(min_length=1, max_length=5000)
    category: str | None = None


@app.put("/api/memories/{memory_id}")
def update_memory(memory_id: int, request: MemoryUpdate):
    db: Session = SessionLocal()

    try:
        memory = db.get(Memory, memory_id)

        if memory is None:
            raise HTTPException(
                status_code=404,
                detail="Memory not found.",
            )

        memory.content = request.content.strip()
        memory.category = (
            request.category.strip()
            if request.category and request.category.strip()
            else None
        )

        db.commit()
        db.refresh(memory)

        return {
            "message": "Memory updated successfully!",
            "memory": {
                "id": memory.id,
                "content": memory.content,
                "category": memory.category,
                "updated_at": memory.updated_at,
            },
        }

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()
