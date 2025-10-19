# videoslop-cli

CLI tools to generate AI slop videos using various models. Currently only supports OpenAI's Sora 2 models.

## Setup with [uv](https://github.com/astral-sh/uv)

```bash
uv venv
source .venv/bin/activate
uv sync
```

## Usage

### OpenAI Sora 2 CLI

Create a `.env` file with:

```
OPENAI_API_KEY=...
OPENAI_ORG_ID=...
OPENAI_PROJECT_ID=...
```

Run using `sora`:

```bash
# Show general help
sora -h
# Show help for a command
sora <cmd> -h

# Generate with prompt as argument
sora gen "The quick brown fox jumps over the lazy dog." -m sora-2 -d 12
# Generate with file prompt
sora gen -p <prompt-file> -m sora-2 -d 12

# List created videos
sora list 

# Download video content by ID
sora download <id> 

# Delete videos by ID
sora delete <id>

# Cancel in-progress generations
sora cancel --all
```
