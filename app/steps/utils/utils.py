import json
from pathlib import Path

import ollama
from IPython.display import display, Markdown

DOTENV_FILE_NAME = '.env'

PROMPTS_DIR_NAME = 'prompts'
RESULTS_DIR_NAME = 'results'
JSON_DIR_NAME = 'json'

ANSWER_TEMPLATE = """<summary>
<u>{title}</u>
</summary>

<blockquote>

{text}

</blockquote>"""

CLOSED_ANSWER_TEMPLATE = f"""<details>
{ANSWER_TEMPLATE}
</details>
"""

OPEN_ANSWER_TEMPLATE = f"""<details open>
{ANSWER_TEMPLATE}
</details>
"""

def format_answer_template(title: str):
    return CLOSED_ANSWER_TEMPLATE.format(title=title, text='{0}')

ERROR_ANSWER_TEMPLATE = format_answer_template('ERROR')

def load_prompt(prompt_file_name: str) -> str:
    base_dir = Path(__file__).resolve().parents[1]
    prompt_file_path = base_dir / PROMPTS_DIR_NAME / prompt_file_name
    return prompt_file_path.read_text(encoding="utf-8")

def print_markdown(text: str):    
    return display(Markdown(text), display_id=False)

def print_templated_markdown(text: str, template: str):
    templated_text = template.format(text)
    return display(Markdown(templated_text), display_id=False)

def get_results_dir_path(id: str):
    return Path(__file__).resolve().parents[3] / RESULTS_DIR_NAME / id

def get_results_json_dir_path(id: str):
    return get_results_dir_path(id) / JSON_DIR_NAME

def read_json(id: str, file_name: str) -> dict:
    file_path = get_results_json_dir_path(id) / file_name

    with open(file_path, 'r', encoding='utf-8') as file:
        return json.load(file)

def write_json(id: str, file_name: str, data: dict):
    file_path = get_results_json_dir_path(id) / file_name

    with open(file_path, 'w', encoding='utf-8') as file:
        json.dump(data, file, indent=4, ensure_ascii=False)

def send_message(client: ollama.Client, chat_model_name: str, system_message: str, user_message: str, think: bool, format: dict):
    messages = [
        {
            'role': 'system',
            'content': system_message
        },
        {
            'role': 'user',
            'content': user_message
        }
    ]

    stream = client.chat(chat_model_name, messages, stream=True, think=think, format=format, options={
        'temperature': 0.0,
        'seed': 42,
    })

    thinking_text = ''
    content_text = ''

    thinking_handle = None
    
    for chunk in stream:
        message = chunk['message']
        
        if 'thinking' in message:
            if not thinking_handle:
                thinking_handle = display(Markdown(thinking_text), display_id=True)
            
            thinking_text += message['thinking']
            thinking_output = OPEN_ANSWER_TEMPLATE.format(title='Thinking...', text=thinking_text)
            thinking_handle.update(Markdown(thinking_output))
        elif 'content' in message:
            content_text += message['content']

    if thinking_handle:
        thinking_output = CLOSED_ANSWER_TEMPLATE.format(title='Thoughts', text=thinking_text)
        thinking_handle.update(Markdown(thinking_output))

    return content_text
