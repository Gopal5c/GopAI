
import json
import httpx

OLLAMA_URL = "http://localhost:11434/api/chat"
MODEL_NAME = "qwen2.5:7b"


async def extract_memories(message: str):

    prompt = """
You are the memory extraction engine for GopAI.

Your job is to identify useful, long-term facts explicitly
shared by the user.

Return ONLY valid JSON using this structure:

{
    "memories": [
        {
            "content": "The user is learning Django",
            "category": "Skills"
        }
    ]
}

Allowed categories:
Personal, Education, Career, Skills, Preferences, Projects, Goals.

IMPORTANT RULES:

1. Extract facts about the user even when they appear in a
   conversational sentence.
2. First-person statements such as "I have completed",
   "I prefer", "I am learning", and "I started" are valid
   personal information.
3. Extract multiple independent facts from one message.
4. If the user says they completed something they were
   previously learning, extract the completed status.
5. If the user says they started learning something new,
   extract that new learning activity.
6. Do not save questions, greetings, assistant responses,
   temporary requests, or general knowledge.
7. Never invent facts.
8. Do not treat quoted examples or hypothetical statements
   as facts about the user.
9. If no useful long-term information exists, return:
   {"memories": []}

EXAMPLES:

User message:
"I have completed learning FastAPI and have started learning Django."

Correct response:
{
    "memories": [
        {
            "content": "The user has completed learning FastAPI",
            "category": "Skills"
        },
        {
            "content": "The user has started learning Django",
            "category": "Skills"
        }
    ]
}

User message:
"I prefer Python for backend development."

Correct response:
{
    "memories": [
        {
            "content": "The user prefers Python for backend development",
            "category": "Preferences"
        }
    ]
}

User message:
"Hello, how are you?"

Correct response:
{
    "memories": []
}

Now extract memories from this user message:

""" + json.dumps(message, ensure_ascii=False)

    async with httpx.AsyncClient(timeout=120.0) as client:
        response = await client.post(
            OLLAMA_URL,
            json={
                "model": MODEL_NAME,
                "messages": [
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                "stream": False,
                "format": "json",
                "options": {
                    "temperature": 0
                }
            }
        )

        response.raise_for_status()

        result = response.json()

        content = result["message"]["content"]

        data = json.loads(content)

        if not isinstance(data, dict):
            raise ValueError("Invalid memory extraction response")

        memories = data.get("memories")

        if not isinstance(memories, list):
            raise ValueError("Memory response must contain a list")

        return {"memories": memories}
