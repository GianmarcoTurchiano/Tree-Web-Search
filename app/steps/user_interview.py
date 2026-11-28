import ollama

from steps.prompt_input import PROMPT_KEY, OUT_FILE_NAME as IN_FILE_NAME
from steps.utils.utils import (
    read_json,
    write_json,
    delete_file,
    load_prompt,
    is_resumable,
    print_templated_markdown,
    ID_KEY,
    GOAL_KEY,
    INFO_ANSWER_TEMPLATE,
)

OUT_FILE_NAME = 'user_interview.json'
PROMPT_FILE_NAME = 'user_interview.md'

def _llm_interview(client: ollama.Client, chat_model_name: str, system_message: str, user_message: str, think: bool):
    return user_message

def interview_user(id: str, client: ollama.Client, chat_model_name: str, think: bool, resume: bool):
    data = read_json(id, IN_FILE_NAME)

    if is_resumable(data[ID_KEY], OUT_FILE_NAME, resume):
        output_message = (
            f'Skipping this step because `{OUT_FILE_NAME}` already exists.\n'
            '\nSet `resume=False` if you wish to forcibly repeat this step.'
        )
        print_templated_markdown(output_message, INFO_ANSWER_TEMPLATE)
        return

    delete_file(id, OUT_FILE_NAME)

    user_prompt = data[PROMPT_KEY]
    system_prompt = load_prompt(PROMPT_FILE_NAME)

    # TODO: Implementare un'intervista all'utente che alla fine produce un "goal".
    # Per il momento, il goal è semplicemente il prompt iniziale.
    data[GOAL_KEY] = _llm_interview(client, chat_model_name, system_prompt, user_prompt, think)

    write_json(id, OUT_FILE_NAME, data)