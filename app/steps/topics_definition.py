from typing import Set
from datetime import date

import ollama
from pydantic import TypeAdapter

from steps.user_interview import OUT_FILE_NAME as IN_FILE_NAME
from steps.utils.utils import (
    read_json,
    write_json,
    load_prompt,
    delete_file,
    is_resumable,
    send_message,
    print_markdown,
    format_answer_template,
    print_templated_markdown,
    ID_KEY,
    GOAL_KEY,
    ROOT_KEY,
    INFO_ANSWER_TEMPLATE,
    ERROR_ANSWER_TEMPLATE,
)

TOPICS_ANSWER_TEMPLATE = format_answer_template('Topics')

PROMPT_FILE_NAME = 'topics_definition.md'
OUT_FILE_NAME = 'topics_definition.json'

def format_user_message(goal: str):
    current_date = date.today().strftime('%B %d, %Y')
    return  (
        f'Goal: {goal}\n'
        f'Today\'s date: {current_date}'
    )

def _llm_define_topics(client: ollama.Client, chat_model_name: str, system_message: str, goal: str, think: bool) -> Set[str]:
    StringSet = TypeAdapter(Set[str])
    user_message = format_user_message(goal)
    assistant_message = send_message(client, chat_model_name, system_message, user_message, format=StringSet.json_schema(), think=think)
    return StringSet.validate_json(assistant_message)

def define_topics(id: str, client: ollama.Client, chat_model_name: str, think: bool, resume: bool):    
    data = read_json(id, IN_FILE_NAME)
    
    if is_resumable(data[ID_KEY], OUT_FILE_NAME, resume):
        output_message = (
            f'Skipping this step because `{OUT_FILE_NAME}` already exists.\n'
            '\nSet `resume=False` if you wish to forcibly repeat this step.'
        )
        print_templated_markdown(output_message, INFO_ANSWER_TEMPLATE)
        return

    delete_file(id, OUT_FILE_NAME)
    
    goal = data[GOAL_KEY]
    system_prompt = load_prompt(PROMPT_FILE_NAME)
    
    print_markdown(f'### [__Goal__] {goal}')

    try:
        topics = _llm_define_topics(client, chat_model_name, system_prompt, goal, think)
    except Exception as e:
        print_templated_markdown(e, ERROR_ANSWER_TEMPLATE)
        return

    data[ROOT_KEY] = {}

    s = ''
    for topic in topics:
        s += f'- {topic!r}\n'
        data[ROOT_KEY][topic] = {}

    print_templated_markdown(s, TOPICS_ANSWER_TEMPLATE)
    
    write_json(id, OUT_FILE_NAME, data)