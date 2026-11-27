import os
import hashlib
from pathlib import Path
from typing import Annotated, List, Set

import ollama
from tqdm.auto import tqdm
from pydantic import TypeAdapter, NonNegativeInt, Field
from itertools import groupby

from steps import queries_formulation
from steps.user_interview import GOAL_KEY
from steps.topics_definition import ROOT_KEY
from steps.search_results_selection import OUT_FILE_NAME as IN_FILE_NAME
from steps.utils.web import web_fetch
from steps.utils.utils import (
    read_json,
    write_json,
    load_prompt,
    send_message,
    print_markdown,
    get_results_dir_path,
    format_answer_template,
    print_templated_markdown,
    ERROR_ANSWER_TEMPLATE,
)

PROMPT_FILE_NAME = 'criteria_extraction.md'
DOWNLOAD_FILE_NAME = 'downloaded_web_docs.json'
OUT_FILE_NAME = 'criteria_extraction.json'
DOCS_DIR_NAME = 'docs'

def get_results_docs_dir_path(id: str):
    return get_results_dir_path(id) / DOCS_DIR_NAME

def _file_path_from_url(id: str, url: str):
    digest = hashlib.sha256(url.encode("utf-8")).hexdigest()
    file_name = f'{digest}.md'
    return get_results_docs_dir_path(id) / file_name


def _indices_to_slices(indices: set[NonNegativeInt]) -> list[slice]:
    if not indices:
        return []

    sorted_indices = sorted(indices)
    slices: list[slice] = []

    for _, group in groupby(enumerate(sorted_indices), key=lambda pair: pair[1] - pair[0]):
        run = [val for _, val in group]
        slices.append(slice(run[0], run[-1] + 1))

    return slices

def _join_lines(lines: List[str], indices: set[NonNegativeInt]):
    result_slices = _indices_to_slices(indices)
    snippets = [' '.join(lines[s]) for s in result_slices]
    return snippets

CRITERIA_ANSWER_TEMPLATE = format_answer_template('Criteria')

def _format_text_lines(text_lines: List[str]) -> str:
    numbered_lines = [f'{i}. {line}' for i, line in enumerate(text_lines)]
    return '\n'.join(numbered_lines)

def format_user_message(goal: str, topic: str, query: str, page_lines: List[str]):
    page_content = _format_text_lines(page_lines)
    user_message = queries_formulation.format_user_message(goal, topic)
    user_message = '\n'.join([user_message, f'Search Query: {query}', f'Web Page Content:\n{page_content}'])
    return user_message

def _break_text_into_lines(text: str, max_width: int) -> list[str]:
    lines: list[str] = []
    pos = 0
    length = len(text)

    while pos < length:
        newline_idx = text.find("\n", pos)
        line_limit = newline_idx if newline_idx != -1 else length

        if line_limit - pos <= max_width:
            end = line_limit
        else:
            split_at = text.rfind(" ", pos + 1, pos + max_width + 1)
            end = split_at if split_at > pos else pos + max_width

        line = text[pos:end]
        if line.strip():
            lines.append(line)

        pos = end

        if pos < length and text[pos] in (" ", "\n"):
            pos += 1

    return lines

def _llm_extract_criteria(client: ollama.Client, chat_model_name: str, system_message: str, goal: str, topic: str, query: str, page_lines: List[str], think: bool) -> Set[NonNegativeInt]:
    page_lines_length = len(page_lines)
    
    if page_lines_length == 0:
        return set()

    max_index = page_lines_length - 1
    IndexSet = TypeAdapter(Set[Annotated[NonNegativeInt, Field(le=max_index)]])
    
    user_message = format_user_message(goal, topic, query, page_lines)
    assistant_message = send_message(client, chat_model_name, system_message, user_message, format=IndexSet.json_schema(), think=think)
    return IndexSet.validate_json(assistant_message, context={'lines': page_lines})

def download_web_docs(id: str):
    data = read_json(id, IN_FILE_NAME)
    topics = data[ROOT_KEY]

    docs_dir_path = get_results_docs_dir_path(id)
    os.makedirs(docs_dir_path, exist_ok=True)
    
    for topic, queries in tqdm(topics.items(), desc='Topics', leave=False):
        for query, urls in tqdm(queries.items(), desc='Queries', leave=False):
            for url in tqdm(list(urls), desc='Results', leave=False):
                page = web_fetch(url)

                status_code = page['status_code']
                content = page['content']

                if status_code != 200:
                    del data[ROOT_KEY][topic][query][url]
                    continue

                file_path = _file_path_from_url(id, url)
                Path(file_path).write_text(content, encoding='utf-8')

    write_json(id, DOWNLOAD_FILE_NAME, data)
    n = len(data.keys())
    tqdm.write(f'Downloaded {n} web pages.')

def extract_criteria(id: str, client: ollama.Client, chat_model_name: str, lines_per_chunk: int, chars_per_line: int, think: bool):
    system_prompt = load_prompt(PROMPT_FILE_NAME)
    
    data = read_json(id, DOWNLOAD_FILE_NAME)
    goal = data[GOAL_KEY]
    topics = data[ROOT_KEY]

    print_markdown(f'### [__Goal__] {goal}')
    
    for topic, queries in tqdm(topics.items(), desc='Topics', leave=True):    
        print_markdown(f'#### [__Topic__] {topic}')
    
        for query, urls in tqdm(queries.items(), desc='Queries', leave=False):
            print_markdown(f'##### [__Query__] {query}')
            
            for url in tqdm(list(urls), desc='Pages', leave=False):
                print_markdown(f'###### [__URL__] {url}')

                line_indices: Set[NonNegativeInt] = set()
                file_path = _file_path_from_url(id, url)
                content = Path(file_path).read_text(encoding='utf-8')
                page_lines = _break_text_into_lines(content, max_width=chars_per_line)
    
                for line_offset in tqdm(range(0, len(page_lines), lines_per_chunk), desc='Chunks', leave=False):
                    page_lines_chunk = page_lines[line_offset : line_offset + lines_per_chunk]

                    try:
                        line_indices_chunk = _llm_extract_criteria(client, chat_model_name, goal, system_prompt, topic, query, page_lines_chunk, think)
                        line_indices.update(i + line_offset for i in line_indices_chunk)
                    except Exception as e:
                        print_templated_markdown(e, ERROR_ANSWER_TEMPLATE)
                        continue

                criteria = _join_lines(page_lines, line_indices)
                data[ROOT_KEY][topic][query][url].extend(criteria)
    
                if len(data[ROOT_KEY][topic][query][url]) == 0:
                    del data[ROOT_KEY][topic][query][url]
                    os.remove(file_path)
                    print_templated_markdown('No criteria found.', CRITERIA_ANSWER_TEMPLATE)
                else:            
                    snippets = [f'- *{criterion!r}*' for criterion in data[ROOT_KEY][topic][query][url]]                
                    print_templated_markdown('\n'.join(snippets), CRITERIA_ANSWER_TEMPLATE)

    write_json(id, OUT_FILE_NAME, data)