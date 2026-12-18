# Week 3: call Groq (or Gemini) with the retrieved context

import logging

from groq import Groq
from app.config import get_required_setting
from app.logs.request_log import write_log

def ask_groq(system_prompt: str, user_prompt: str):
    try:
        groq_client = Groq(api_key=get_required_setting("GROQ_API_KEY"))
        response = groq_client.chat.completions.create(
            model=get_required_setting("GROQ_ANSWER_MODEL"),
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0,
            max_completion_tokens=800,
            timeout=30,
        )
        return response.choices[0].message.content
    except Exception as e:
        write_log("GroqError.log","Groq Error", e, log_level= logging.ERROR)
        raise ValueError()
