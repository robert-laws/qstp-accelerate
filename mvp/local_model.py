"""Optional offline MLX worker. One model load per review, no persistent chat."""
import json
import sys
from pathlib import Path


def main():
    from mlx_lm import generate, load

    model, tokenizer = load(str(Path(__file__).with_name(".qwen")))
    for messages in json.load(sys.stdin):
        prompt = tokenizer.apply_chat_template(
            messages, tokenize=False, add_generation_prompt=True
        )
        answer = generate(model, tokenizer, prompt=prompt, max_tokens=500, verbose=False)
        print(json.dumps(answer), flush=True)


if __name__ == "__main__":
    main()
