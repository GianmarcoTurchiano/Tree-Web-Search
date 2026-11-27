from typing import Set

import ollama
from tqdm.auto import tqdm
from pydantic import TypeAdapter

from steps import topics_definition
from steps.user_interview import GOAL_KEY
from steps.topics_definition import ROOT_KEY, OUT_FILE_NAME as IN_FILE_NAME
from steps.utils.utils import (
    read_json,
    write_json,
    load_prompt,
    send_message,
    print_markdown,
    format_answer_template,
    print_templated_markdown,
    ERROR_ANSWER_TEMPLATE
)

PROMPT_FILE_NAME = 'queries_formulation.md'
OUT_FILE_NAME = 'queries_formulation.json'

QUERIES_ANSWER_TEMPLATE = format_answer_template('Queries')

def format_user_message(goal: str, topic: str):
    user_message = topics_definition.format_user_message(goal)
    user_message = '\n'.join([user_message, f'Current Topic: {topic}'])
    return user_message

def _llm_formulate_queries(client: ollama.Client, chat_model_name: str, system_message: str, goal: str, topic: str, think: bool) -> Set[str]:
    StringSet = TypeAdapter(Set[str])
    user_message = format_user_message(goal, topic)
    assistant_message = send_message(client, chat_model_name, system_message, user_message, format=StringSet.json_schema(), think=think)
    return StringSet.validate_json(assistant_message)

def formulate_queries(id: str, client: ollama.Client, chat_model_name: str, think: bool):
    system_prompt = load_prompt(PROMPT_FILE_NAME)
    
    data = read_json(id, IN_FILE_NAME)
    goal = data[GOAL_KEY]
    topics = data[ROOT_KEY]

    print_markdown(f'### [__Goal__] {goal}')
    
    for topic in tqdm(topics.keys(), desc='Topics', leave=True):
        print_markdown(f'#### [__Topic__] {topic}')
    
        try:
            queries = _llm_formulate_queries(client, chat_model_name, system_prompt, goal, topic, think)
        except Exception as e:
            print_markdown(e, text_template=ERROR_ANSWER_TEMPLATE)
            continue

        s = ''
        for query in queries:
            s += f'- {query!r}\n'
            data[ROOT_KEY][topic][query] = {}
        
        print_templated_markdown(s, QUERIES_ANSWER_TEMPLATE)
        
    write_json(id, OUT_FILE_NAME, data)