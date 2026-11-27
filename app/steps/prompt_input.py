import os
from uuid import uuid4

from steps.utils.utils import get_results_json_dir_path, write_json

ID_KEY = 'id'
PROMPT_KEY = 'prompt'
OUT_FILE_NAME = 'prompt_input.json'

def input_prompt(prompt: str):
    id = str(uuid4())
    file_dir_path = get_results_json_dir_path(id)
    os.makedirs(file_dir_path, exist_ok=True)

    data = {
        ID_KEY: id,
        PROMPT_KEY: prompt
    }

    write_json(id, OUT_FILE_NAME, data)

    return id