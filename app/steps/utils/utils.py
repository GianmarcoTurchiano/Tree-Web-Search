
import json
import hashlib
from pathlib import Path

import ollama
from IPython.display import display, Markdown

PROMPTS_DIR_NAME = 'prompts'

PROMPT_KEY = 'prompt'
TOPICS_KEY = 'topics'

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
from pathlib import Path

def load_prompt(prompt_file_name: str) -> str:
    base_dir = Path(__file__).resolve().parent.parent
    prompt_file_path = base_dir / PROMPTS_DIR_NAME / prompt_file_name
    return prompt_file_path.read_text(encoding="utf-8")

def print_markdown(text: str):    
    return display(Markdown(text), display_id=False)

def print_templated_markdown(text: str, template: str):
    templated_text = template.format(text)
    return display(Markdown(templated_text), display_id=False)

def read_data(path: str) -> dict:
    with open(path, 'r', encoding='utf-8') as file:
        return json.load(file)

def write_data(path: str, data: dict):
    with open(path, 'w', encoding='utf-8') as file:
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

    thinking_handle = display(Markdown(thinking_text), display_id=True)
    
    for chunk in stream:
        message = chunk['message']
        
        if 'thinking' in message:
            thinking_text += message['thinking']
            thinking_output = OPEN_ANSWER_TEMPLATE.format(title='Think', text=thinking_text)
            thinking_handle.update(Markdown(thinking_output))
        elif 'content' in message:
            content_text += message['content']

    thinking_handle.update(Markdown(''))

    return content_text

def file_path_from_url(url: str, dir_path: str):
    digest = hashlib.sha256(url.encode("utf-8")).hexdigest()
    file_name = f'{digest}.md'
    return f'{dir_path}/{file_name}'
