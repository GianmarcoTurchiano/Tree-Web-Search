from typing import Set

import ollama
from pydantic import TypeAdapter

from steps.prompt_input import PROMPT_KEY, OUT_FILE_NAME as IN_FILE_NAME
from steps.utils.utils import (
    read_json,
    write_json,
    load_prompt,
    send_message
)

GOAL_KEY = 'goal'
OUT_FILE_NAME = 'user_interview.json'
PROMPT_FILE_NAME = 'user_interview.md'

def _llm_interview(client: ollama.Client, chat_model_name: str, system_message: str, user_message: str, think: bool):
    return user_message

def interview_user(id: str, client: ollama.Client, chat_model_name: str, think: bool):
    data = read_json(id, IN_FILE_NAME)
    system_prompt = load_prompt(PROMPT_FILE_NAME)
    user_prompt = data[PROMPT_KEY]

    # TODO: Implementare un'intervista all'utente che alla fine produce un "goal".
    # Per il momento, il goal è semplicemente il prompt iniziale.
    data[GOAL_KEY] = _llm_interview(client, chat_model_name, system_prompt, user_prompt, think)

    write_json(id, OUT_FILE_NAME, data)