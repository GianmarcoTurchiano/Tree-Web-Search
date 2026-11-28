import os
import shutil
from hashlib import sha256

from steps.utils.utils import (
    write_json,
    is_resumable,
    print_templated_markdown,
    get_results_json_dir_path,
    ID_KEY,
    INFO_ANSWER_TEMPLATE
)

PROMPT_KEY = 'prompt'
OUT_FILE_NAME = 'prompt_input.json'

def get_id(prompt: str):
    return sha256(prompt.encode('utf-8')).hexdigest()

def input_prompt(prompt: str, resume: bool):
    id = get_id(prompt)

    if is_resumable(id, OUT_FILE_NAME, resume):
        print_templated_markdown(f'Resuming: `{id}`', INFO_ANSWER_TEMPLATE)
    else:
        dir_path = get_results_json_dir_path(id)
        
        if dir_path.is_dir():
            shutil.rmtree(dir_path)

        os.makedirs(dir_path, exist_ok=False)

        data = {
            ID_KEY: id,
            PROMPT_KEY: prompt
        }

        print_templated_markdown(f'ID: `{id}`', INFO_ANSWER_TEMPLATE)
        write_json(id, OUT_FILE_NAME, data)

    return id