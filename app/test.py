from pathlib import Path
from steps.prompt_input import input_prompt

task_id = input_prompt('Quanto mi potrebbe plausibilmente costare studiare a Bari per laurearmi?')
print(task_id)