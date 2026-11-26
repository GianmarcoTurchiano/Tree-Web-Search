from typing import Set

import ollama
from pydantic import TypeAdapter

from steps.utils.utils import (
    write_data,
    load_prompt,
    send_message,
    print_markdown,
    format_answer_template,
    print_templated_markdown,
    PROMPT_KEY,
    TOPICS_KEY,
    ERROR_ANSWER_TEMPLATE,
)

TOPICS_ANSWER_TEMPLATE = format_answer_template('Topics')

PROMPT_FILE_NAME = 'topics_definition.md'

def format_user_message(goal: str):
    return  f'Goal: {goal}'

def _llm_define_topics(client: ollama.Client, chat_model_name: str, system_message: str, goal: str, think: bool) -> Set[str]:
    StringSet = TypeAdapter(Set[str])
    user_message = format_user_message(goal)
    assistant_message = send_message(client, chat_model_name, system_message, user_message, format=StringSet.json_schema(), think=think)
    return StringSet.validate_json(assistant_message)

def define_topics(client: ollama.Client, chat_model_name: str, goal: str, out_path: str, think: bool):    
    system_prompt = load_prompt(PROMPT_FILE_NAME)
    
    print_markdown(f'### [__Goal__] {goal}')

    try:
        topics = _llm_define_topics(client, chat_model_name, system_prompt, goal, think)
    except Exception as e:
        print_templated_markdown(e, ERROR_ANSWER_TEMPLATE)
        return
    
    data = {
        PROMPT_KEY: goal,
        TOPICS_KEY: {}
    }
    
    s = ''
    for topic in topics:
        s += f'- {topic!r}\n'
        data[TOPICS_KEY][topic] = {}

    print_templated_markdown(s, TOPICS_ANSWER_TEMPLATE)
    
    write_data(out_path, data)