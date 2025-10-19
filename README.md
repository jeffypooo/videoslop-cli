# video-gen

CLI to generate, list, download, delete, and cancel AI videos via OpenAI.

## Setup with uv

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
