"""Separate MLX process so the CPU-only app works without any generative dependencies."""

import json
import os
import sys

os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TOKENIZERS_PARALLELISM"] = "false"


def run():
    from mlx_lm import load, stream_generate

    model, tokenizer = load(sys.argv[1])
    messages = json.load(sys.stdin)
    prompt = tokenizer.apply_chat_template(
        messages, tokenize=True, add_generation_prompt=True, enable_thinking=False
    )
    for piece in stream_generate(model, tokenizer, prompt=prompt, max_tokens=600):
        if piece.text:
            print(json.dumps(piece.text), flush=True)


if __name__ == "__main__":
    run()
