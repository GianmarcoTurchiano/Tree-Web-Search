from typing import Set

import ollama
from tqdm.auto import tqdm
from pydantic import TypeAdapter

from steps import topics_definition
from steps.utils.utils import (
    read_data,
    write_data,
    load_prompt,
    send_message,
    print_markdown,
    format_answer_template,
    print_templated_markdown,
    PROMPT_KEY,
    TOPICS_KEY,
    ERROR_ANSWER_TEMPLATE
)

PROMPT_FILE_NAME = 'queries_formulation.md'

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

def formulate_queries(client: ollama.Client, chat_model_name: str, in_path: str, out_path: str, think: bool):
    system_prompt = load_prompt(PROMPT_FILE_NAME)
    
    data = read_data(in_path)
    goal = data[PROMPT_KEY]
    topics = data[TOPICS_KEY]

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
            data[TOPICS_KEY][topic][query] = {}
        
        print_templated_markdown(s, QUERIES_ANSWER_TEMPLATE)
        
    write_data(out_path, data)