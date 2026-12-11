"""Stage pinned baseline inference files without downloading alternate weight formats."""

import argparse
from pathlib import Path

from relevance.benchmark import Config


def main():
    from huggingface_hub import snapshot_download

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config", type=Path)
    args = parser.parse_args()
    config = Config.model_validate_json(args.config.read_text())
    for spec in (config.embedding, config.cross_encoder):
        if spec is not None:
            model, revision = spec
            snapshot_download(
                model,
                revision=revision,
                allow_patterns=[
                    "model.safetensors",
                    "*.json",
                    "*.txt",
                    "*.model",
                    "*.jinja",
                ],
            )


if __name__ == "__main__":
    main()
