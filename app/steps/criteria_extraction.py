import os
import shutil
import hashlib
from pathlib import Path
from typing import Annotated, List, Set

import ollama
from tqdm.auto import tqdm
from pydantic import TypeAdapter, NonNegativeInt, Field
from itertools import groupby

from steps import queries_formulation
from steps.search_results_selection import OUT_FILE_NAME as IN_FILE_NAME
from steps.utils.web import web_fetch
from steps.utils.utils import (
    read_json,
    write_json,
    delete_file,
    load_prompt,
    is_resumable,
    send_message,
    print_markdown,
    get_results_dir_path,
    format_answer_template,
    print_templated_markdown,
    ID_KEY,
    GOAL_KEY,
    ROOT_KEY,
    INFO_ANSWER_TEMPLATE,
    ERROR_ANSWER_TEMPLATE,
)

PROMPT_FILE_NAME = 'criteria_extraction.md'
OUT_FILE_NAME = 'criteria_extraction.json'
DOCS_DIR_NAME = 'docs'

CRITERIA_ANSWER_TEMPLATE = format_answer_template('Criteria')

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

def download_web_docs(id: str, resume: bool):
    data = read_json(id, IN_FILE_NAME)

    if is_resumable(data[ID_KEY], OUT_FILE_NAME, resume):
        output_message = (
            f'Skipping this step because `{OUT_FILE_NAME}` already exists.\n'
            '\nSet `resume=False` if you wish to forcibly repeat this step.'
        )
        print_templated_markdown(output_message, INFO_ANSWER_TEMPLATE)
        return

    docs_dir_path = get_results_docs_dir_path(id)
    
    if docs_dir_path.is_dir():
        shutil.rmtree(docs_dir_path)

    os.makedirs(docs_dir_path, exist_ok=False)

    topics = data[ROOT_KEY]

    n = 0
    
    for queries in tqdm(topics.values(), desc='Topics', leave=False):
        for urls in tqdm(queries.values(), desc='Queries', leave=False):
            for url in tqdm(urls, desc='Results', leave=False):
                try:
                    file_path = _file_path_from_url(id, url)
                    if file_path.exists():
                        continue

                    content = web_fetch(url)
                    Path(file_path).write_text(content, encoding='utf-8')
                    n += 1
                except:
                    continue

    tqdm.write(f'Downloaded {n} web pages.')

def extract_criteria(id: str, client: ollama.Client, chat_model_name: str, lines_per_chunk: int, chars_per_line: int, think: bool, resume: bool):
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
    topics = data[ROOT_KEY]
    system_prompt = load_prompt(PROMPT_FILE_NAME)

    print_markdown(f'### [__Goal__] {goal}')
    
    for topic, queries in tqdm(topics.items(), desc='Topics', leave=True):    
        print_markdown(f'#### [__Topic__] {topic}')
    
        for query, urls in tqdm(queries.items(), desc='Queries', leave=False):
            print_markdown(f'##### [__Query__] {query}')
            
            for url in tqdm(urls, desc='Pages', leave=False):
                print_markdown(f'###### [__URL__] {url}')

                file_path = _file_path_from_url(id, url)
                if not file_path.exists():
                    continue

                line_indices: Set[NonNegativeInt] = set()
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
                    os.remove(file_path)
                    print_templated_markdown('No criteria found.', CRITERIA_ANSWER_TEMPLATE)
                else:            
                    snippets = [f'- *{criterion!r}*' for criterion in data[ROOT_KEY][topic][query][url]]                
                    print_templated_markdown('\n'.join(snippets), CRITERIA_ANSWER_TEMPLATE)

    write_json(id, OUT_FILE_NAME, data)