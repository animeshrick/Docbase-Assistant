# Week 3: call Groq (or Gemini) with the retrieved context

import logging
import time

from groq import Groq, RateLimitError, APITimeoutError, APIConnectionError
from app.config import get_required_setting
from app.logs.request_log import write_log

def ask_groq(system_prompt: str, user_prompt: str):
    try:
        groq_client = Groq(api_key=get_required_setting("GROQ_API_KEY"))
        model_name = get_required_setting("GROQ_ANSWER_MODEL")
        start_time = time.monotonic()
        response = groq_client.chat.completions.create(
            model=model_name,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0,
            max_completion_tokens=800,
            timeout=30,
        )
        seconds = time.monotonic() - start_time

        choice = response.choices[0]
        usage = response.usage          # can be None
        token_text = "tokens unknown"
        if usage is not None:
            token_text = (f"prompt_tokens={usage.prompt_tokens}, "
                          f"completion_tokens={usage.completion_tokens}, "
                          f"total_tokens={usage.total_tokens}")
        # tokens are logged because the free plan has a daily token limit
        write_log("groq.log", "Groq call finished",
                  f"model={model_name}, finish_reason={choice.finish_reason}, {token_text}, seconds={seconds:.1f}")
        # if choice.finish_reason == "length":
        #     write_log("groq.log", "Answer was cut off by max_completion_tokens", model_name, logging.WARNING)
        # if not choice.message.content:
        #     write_log("groq.log", "Groq returned an empty answer",
        #               f"finish_reason={choice.finish_reason}", logging.WARNING)
        return choice.message.content
    except RateLimitError as error:
        write_log("GroqError.log", "Groq rate limit", error, log_level=logging.ERROR)
        raise ValueError("Groq rate limit reached, try again in a minute") from error
    except (APITimeoutError, APIConnectionError) as error:
        write_log("GroqError.log", "Groq did not respond", error, log_level=logging.ERROR)
        raise ValueError("Groq did not respond, try again") from error
    except Exception as error:
        write_log("GroqError.log", "Groq Error", error, log_level=logging.ERROR)
        raise ValueError("Groq request failed") from error
