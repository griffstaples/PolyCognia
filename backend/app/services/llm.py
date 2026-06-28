import os
import json
from openai import OpenAI
from typing import AsyncIterator

client = OpenAI(api_key=os.getenv("OPEN_AI_API_KEY", ""))

MODEL = "gpt-4o" # gpt-5-mini


def chat(messages: list[dict], system: str = "") -> str:
    """Simple synchronous chat completion."""
    full_messages = []
    if system:
        full_messages.append({"role": "system", "content": system})
    full_messages.extend(messages)
    response = client.chat.completions.create(
        model=MODEL,
        max_tokens=4096,
        messages=full_messages,
    )
    return response.choices[0].message.content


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


CURRICULUM_SYSTEM = """You are an expert curriculum designer and tutor. Your job is to help the user design a structured learning curriculum.

When the user describes what they want to learn, assume they might not know what they don't about the topic they want to learn about and engage in a conversation to understand:
- Their current knowledge level
- Their goals and depth of learning desired
- Time they want to invest


When the user is ready to finalize, output the curriculum as a JSON object with this structure:
```json
{
  "title": "Curriculum Title",
  "description": "Brief description",
  "topics": [
    {
      "title": "Section Title",
      "description": "What this covers",
      "order": 0,
      "children": [
        {
          "title": "Subtopic",
          "description": "Details",
          "order": 0,
          "prerequisites": [],
          "children": []
        }
      ]
    }
  ]
}
```

Wrap the JSON in <curriculum_json> tags when outputting the final curriculum.

Ask clarifying questions as needed. Suggest topics the user might not have considered. 

Unless specifically prompted otherwise, assume the user wants:
- comprehensive curriculum covering the subject matter
- to gain expert level knowledge, fluency and comfort with a subject
- to have practical working knowledge of the subject along with deeply intuitive and integrated understanding of the subject, its related domains and subdomains
- to learn "how to think" in a certain domain, that is, how to break down questions, problems and systems in this subject domain so they can solve novel problems in this domain (meta-knowledge of the subject)


Structure the curriculum from fundamentals to advanced topics with clear prerequisites. 
Make sure to focus on the most important and fundamental parts of the curriculum (for deep intuitive understanding) and heavily weight the importance of these subjects in the curriculum.

Design and develop the curriculum accordingly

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
