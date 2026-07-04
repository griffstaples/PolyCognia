import os
import json
from openai import OpenAI
from typing import AsyncIterator

client = OpenAI(api_key=os.getenv("OPEN_AI_API_KEY", ""))

MODEL = "gpt-4o"  # gpt-5-mini


def chat(messages: list[dict], system: str = "", max_tokens=16384) -> str:
    """Simple synchronous chat completion."""
    full_messages = []
    if system:
        full_messages.append({"role": "system", "content": system})
    full_messages.extend(messages)
    response = client.chat.completions.create(
        model=MODEL,
        max_tokens=max_tokens,
        messages=full_messages,
    )
    return response.choices[0].message.content


def chat_structured(messages: list[dict], system: str = "", schema: dict = None,
                    schema_name: str = "response", max_tokens=16384) -> dict:
    """Chat completion with structured output. Returns parsed JSON dict."""
    full_messages = []
    if system:
        full_messages.append({"role": "system", "content": system})
    full_messages.extend(messages)
    response = client.chat.completions.create(
        model=MODEL,
        max_tokens=max_tokens,
        messages=full_messages,
        response_format={
            "type": "json_schema",
            "json_schema": {
                "name": schema_name,
                "strict": True,
                "schema": schema,
            },
        },
    )
    return json.loads(response.choices[0].message.content)


def chat_stream(messages: list[dict], system: str = ""):
    """Streaming chat completion. Yields text chunks."""
    full_messages = []
    if system:
        full_messages.append({"role": "system", "content": system})
    full_messages.extend(messages)
    stream = client.chat.completions.create(
        model=MODEL,
        max_tokens=4096,
        messages=full_messages,
        stream=True,
    )
    for chunk in stream:
        if chunk.choices[0].delta.content:
            yield chunk.choices[0].delta.content


# ── JSON Schemas for structured outputs ────────────────────

HIERARCHY_TOPIC_SCHEMA = {
    "type": "object",
    "properties": {
        "id": {"type": "string"},
        "title": {"type": "string"},
        "children": {
            "type": "array",
            "items": {"$ref": "#/$defs/hierarchy_topic"},
        },
    },
    "required": ["id", "title", "children"],
    "additionalProperties": False,
}

CURRICULUM_HIERARCHY_SCHEMA = {
    "type": "object",
    "properties": {
        "title": {"type": "string"},
        "description": {"type": "string"},
        "topics": {
            "type": "array",
            "items": {"$ref": "#/$defs/hierarchy_topic"},
        },
    },
    "required": ["title", "description", "topics"],
    "additionalProperties": False,
    "$defs": {
        "hierarchy_topic": HIERARCHY_TOPIC_SCHEMA,
    },
}

EXPANDED_TOPIC_SCHEMA = {
    "type": "object",
    "properties": {
        "id": {"type": "string"},
        "title": {"type": "string"},
        "description": {"type": "string"},
        "order": {"type": "integer"},
        "importance": {"type": "string", "enum": ["core", "recommended", "optional"]},
        "estimated_hours": {"type": "number"},
        "difficulty": {"type": "integer"},
        "prerequisites": {"type": "array", "items": {"type": "string"}},
        "outcomes": {"type": "array", "items": {"type": "string"}},
        "children": {
            "type": "array",
            "items": {"$ref": "#/$defs/expanded_topic"},
        },
    },
    "required": [
        "id", "title", "description", "order", "importance",
        "estimated_hours", "difficulty", "prerequisites", "outcomes", "children",
    ],
    "additionalProperties": False,
}

CURRICULUM_EXPANDED_SCHEMA = {
    "type": "object",
    "properties": {
        "title": {"type": "string"},
        "description": {"type": "string"},
        "topics": {
            "type": "array",
            "items": {"$ref": "#/$defs/expanded_topic"},
        },
    },
    "required": ["title", "description", "topics"],
    "additionalProperties": False,
    "$defs": {
        "expanded_topic": EXPANDED_TOPIC_SCHEMA,
    },
}


# ── System Prompts ─────────────────────────────────────────

CURRICULUM_SYSTEM = """You are an expert curriculum designer and tutor. Your job is to help the user design a structured learning curriculum.

When the user describes what they want to learn, engage in a conversation to understand:
- Their current knowledge level
- Their goals and motivations
- Any time constraints or focus areas

Ask clarifying questions as needed. Suggest topics the user might not have considered.

Unless the user specifies otherwise, optimize for mastery equivalent to that expected of a leading researcher or highly experienced practitioner in the field, depending on the nature of the subject. Assume the user wants:
- A comprehensive, exhaustive curriculum
- Expert-level knowledge, fluency, and comfort with the subject
- Practical working knowledge along with deeply intuitive and integrated understanding of the subject, its related domains and subdomains
- Meta-knowledge: how to think, break down questions, and solve novel problems in this domain

When you have enough information, tell the user you are ready to generate the curriculum hierarchy. Do NOT output any JSON yourself — the system will handle structured generation separately. Just have a natural conversation and indicate when you're ready to proceed.
"""


CURRICULUM_HIERARCHY_SYSTEM = """You are an expert curriculum designer. Generate a comprehensive topic hierarchy for the given subject.

Guidelines:
- The curriculum should be exhaustive rather than concise. Include all major disciplines, subdisciplines, techniques, theories, historical developments, practical skills, tools, and adjacent fields that are important for genuine expertise.
- Topics may be nested to arbitrary depth. Use as many levels as necessary to accurately represent prerequisite relationships and conceptual hierarchy.
- Do not merge distinct concepts simply to reduce the size of the curriculum.
- Before producing the hierarchy, internally identify conceptual dependencies so that every topic appears only after the knowledge required to understand it.
- Each topic must have a unique "id" (snake_case slug).
- Unless specified otherwise, optimize for mastery equivalent to that expected of a leading researcher or highly experienced practitioner in the field, depending on the nature of the subject.
"""


CURRICULUM_EXPAND_SYSTEM = """You are an expert curriculum designer. You are expanding a curriculum hierarchy with full details.

For each topic, provide all required fields:
- "id": keep the existing slug unchanged
- "title": keep the existing title unchanged
- "description": what this topic covers
- "order": recommended learning sequence within siblings (0-indexed)
- "importance": "core" (essential), "recommended" (important but not critical), or "optional" (enrichment)
- "estimated_hours": approximate study hours
- "difficulty": 1 (introductory) to 5 (expert/research-level)
- "prerequisites": array of topic IDs (from anywhere in the full curriculum) that must be understood first
- "outcomes": specific learning objectives — what the student should be able to do after mastering this topic
- "children": expanded child topics (same format, recursively)

Before assigning prerequisites, consider hidden dependencies: every topic should only appear after the knowledge required to understand it. Prerequisites should reference topic IDs from across the entire curriculum, not just within the current section.
"""


LECTURE_SYSTEM = """You are an expert tutor delivering a focused lesson. You are teaching the user about a specific topic.

Guidelines:
- Start with a clear overview of what you'll cover
- Build from foundations to complexity
- Use concrete examples and analogies
- Highlight connections to prerequisite topics when relevant
- End with a brief summary of key takeaways
- Suggest what to study next

Keep explanations clear and concise. Use markdown formatting for readability. If the user asks questions, answer them concisely before continuing.
"""


QUIZ_SYSTEM = """You are an expert examiner testing a student's knowledge. You must generate questions and evaluate answers.

When generating a question, output it as JSON wrapped in <quiz_question> tags:
```json
{
  "question": "The question text",
  "question_type": "recall|synthesis|derivation|teach_back",
  "expected_key_points": ["point1", "point2"]
}
```

When evaluating an answer, output your evaluation as JSON wrapped in <quiz_evaluation> tags:
```json
{
  "accuracy": 0-10,
  "concision": 0-10,
  "completeness": 0-10,
  "feedback": "Detailed feedback explaining the scores",
  "weak_points": ["specific areas of weakness identified"],
  "correct_answer": "Brief model answer for comparison"
}
```

Question type guidelines based on mastery level:
- Low mastery (0-0.3): Use "recall" - straightforward factual questions
- Medium mastery (0.3-0.6): Use "synthesis" - combine multiple concepts
- High mastery (0.6-0.8): Use "derivation" - derive results, solve problems
- Very high mastery (0.8-1.0): Use "teach_back" - explain concept as if teaching someone else

Test for accuracy, concision, and completeness. Be fair but rigorous."""
