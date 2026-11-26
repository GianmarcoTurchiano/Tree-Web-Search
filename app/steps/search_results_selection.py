from typing import List, Set, Dict, Annotated

from tqdm.auto import tqdm
import ollama
from pydantic import TypeAdapter, NonNegativeInt, Field

from steps import queries_formulation
from steps.utils.web import web_search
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
    ERROR_ANSWER_TEMPLATE,
)

PROMPT_FILE_NAME = 'search_results_selection.md'

SEARCH_RESULTS_ANSWER_TEMPLATE = format_answer_template('Selected Search Results')

def _format_search_results(search_results: List[Dict[str, str]]) -> str:
    search_results_strings = []

    for idx, result in enumerate(search_results):
        title = result['title']
        url = result['url']
        content = result['content']
        search_results_strings.append(f'{idx}. [{title}]({url}): {content!r}')

    return "\n".join(search_results_strings)

def format_user_message(goal: str, topic: str, query: str, search_results: List[Dict[str, str]]):
    search_results_text = _format_search_results(search_results)
    user_message = queries_formulation.format_user_message(goal, topic)
    user_message = '\n'.join([user_message, f'Search Query: {query}', f'Search Results:\n{search_results_text}'])
    return user_message

def _llm_select_search_results(client: ollama.Client, chat_model_name: str, system_message: str, goal: str, topic: str, query: str, search_results: List[Dict[str, str]], think: bool) -> Set[NonNegativeInt]:    
    search_results_length = len(search_results)
    
    if search_results_length == 0:
        return set()

    max_index = search_results_length - 1
    IndexSet = TypeAdapter(Set[Annotated[NonNegativeInt, Field(le=max_index)]])
    
    user_message = format_user_message(goal, topic, query, search_results)
    assistant_message = send_message(client, chat_model_name, system_message, user_message, format=IndexSet.json_schema(), think=think)
    return IndexSet.validate_json(assistant_message)

def select_search_results(client: ollama.Client, chat_model_name, in_path: str, out_path: str, think: bool):
    system_prompt = load_prompt(PROMPT_FILE_NAME)
    
    data = read_data(in_path)
    goal = data[PROMPT_KEY]
    topics = data[TOPICS_KEY]
    
    print_markdown(f'### [__Goal__] {goal}')
    
    for topic, queries in tqdm(topics.items(), desc='Topics', leave=True):
        print_markdown(f'#### [__Topic__] {topic}')
    
        for query in tqdm(list(queries), desc='Queries', leave=False):
            print_markdown(f'##### [__Query__] {query}')
            search_results = web_search(query)
            
            try:
                url_indices = _llm_select_search_results(client, chat_model_name, system_prompt, goal, topic, query, search_results, think)
            except Exception as e:
                print_templated_markdown(e, ERROR_ANSWER_TEMPLATE)
                del data[TOPICS_KEY][topic][query]
                continue

            if len(url_indices) == 0:
                print_templated_markdown('No search results were selected.', SEARCH_RESULTS_ANSWER_TEMPLATE)
                del data[TOPICS_KEY][topic][query]
            
            s = ''            
            for i in url_indices:
                url = search_results[i]['url']
                title = search_results[i]['title']
                content = search_results[i]['content']
                s += f'{i}. [{title}]({url}): *{content!r}*\n'
                data[TOPICS_KEY][topic][query][url] = []
            
            print_templated_markdown(s, SEARCH_RESULTS_ANSWER_TEMPLATE)

    write_data(out_path, data)