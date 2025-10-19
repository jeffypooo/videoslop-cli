import os
import argparse
import time
import sys
from openai import OpenAI
from dotenv import load_dotenv
from rich.console import Console
from rich.panel import Panel
from rich.text import Text
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TimeElapsedColumn
from rich.columns import Columns
from rich.table import Table

def parse_args():
    parser = argparse.ArgumentParser(description="Generate and manage AI videos")

    subparsers = parser.add_subparsers(dest="command", required=True)

    # gen
    gen_p = subparsers.add_parser("gen", help="Generate a video from a prompt")
    gen_prompt_group = gen_p.add_mutually_exclusive_group(required=True)
    gen_prompt_group.add_argument(
        'prompt',
        nargs='?',
        help='The prompt text for video generation'
    )
    gen_prompt_group.add_argument(
        '-p', '--prompt-file',
        type=str,
        help='Path to a file containing the prompt text'
    )
    gen_p.add_argument(
        '-m', '--model',
        type=str,
        choices=['sora-2', 'sora-2-pro'],
        default='sora-2',
        help='The model to use for video generation'
    )
    gen_p.add_argument(
        '-d', '--duration',
        type=int,
        default=10,
        help='Duration of the generated video in seconds (default: 10)'
    )

    # list
    list_p = subparsers.add_parser("list", help="List recent videos")
    list_p.add_argument('--limit', type=int, default=20, help='Number of items to retrieve')
    list_p.add_argument('--order', type=str, choices=['asc', 'desc'], default='desc', help='Sort order by timestamp')

    # download
    dl_p = subparsers.add_parser("download", help="Download videos by ID")
    dl_p.add_argument('ids', nargs='+', help='One or more video IDs')
    dl_p.add_argument('--variant', choices=['video', 'thumbnail', 'spritesheet'], default='video', help='Which asset to download')
    dl_p.add_argument('--output-dir', type=str, default='.', help='Directory to save downloaded files')

    # delete
    rm_p = subparsers.add_parser("delete", help="Delete videos by ID")
    rm_p.add_argument('ids', nargs='+', help='One or more video IDs')

    # cancel
    cancel_p = subparsers.add_parser("cancel", help="Cancel videos that are in progress")
    cancel_p.add_argument('ids', nargs='*', help='Video IDs to cancel (if omitted, use --all)')
    cancel_p.add_argument('--all', action='store_true', help='Cancel all queued/in-progress videos (scans recent list)')
    cancel_p.add_argument('--limit', type=int, default=50, help='Max recent items to scan when using --all')

    return parser.parse_args()



def create_client() -> OpenAI:
    client = OpenAI(
        api_key=os.getenv("OPENAI_API_KEY"),
        organization=os.getenv("OPENAI_ORG_ID"),
        project=os.getenv("OPENAI_PROJECT_ID")
    )
    return client

def read_prompt_file(path: str) -> str | None:
    try:
        with open(path, 'r') as f:
            return f.read().strip()
    except FileNotFoundError:
        return None
    except Exception:
        return None


def handle_gen(args, client: OpenAI, console: Console) -> None:
    # Handle prompt reading
    if getattr(args, 'prompt_file', None):
        prompt = read_prompt_file(args.prompt_file)
        if prompt is None:
            console.print(f"[bold red]✗ Error:[/bold red] Could not read prompt file '{args.prompt_file}'")
            console.print("Make sure the file exists and is readable.")
            sys.exit(1)
    else:
        prompt = args.prompt

    # Create a nice info panel with configuration details
    table = Table(title="Video Generation Configuration", show_header=True, header_style="bold magenta")
    table.add_column("Setting", style="cyan", no_wrap=True)
    table.add_column("Value", style="green")

    table.add_row("OpenAI Organization", client.organization or "N/A")
    table.add_row("OpenAI Project", client.project or "N/A")
    table.add_row("Prompt Length", f"{len(prompt)} characters")
    table.add_row("Model", args.model)
    table.add_row("Seconds", str(args.duration))

    console.print(table)
    console.print()

    # Starting message with spinner
    try:
        with console.status("[bold green]Starting video generation...", spinner="dots"):
            response = client.videos.create(
                prompt=prompt,
                model=args.model,
                seconds=str(args.duration),
            )
    except Exception as e:
        console.print(f"[bold red]✗ Failed to start video generation:[/bold red] {e}")
        sys.exit(1)

    video_id = response.id
    console.print(f"[bold blue]✓ Video Submitted:[/bold blue] [green]{video_id}[/green]")
    console.print()

    # Progress bar for polling
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
        TimeElapsedColumn(),
        console=console,
    ) as progress:
        task = progress.add_task("Generating video...", total=100)

        # Poll task for status once per second until complete, 10m timeout
        timed_out = True
        for _ in range(10 * 60):
            resp = client.videos.retrieve(video_id)

            # Update progress bar
            progress.update(task, completed=resp.progress or 0,
                          description=f"Status: {resp.status}")

            if resp.status == 'completed':
                progress.update(task, completed=100, description="Video completed!")
                timed_out = False
                break
            elif resp.status == 'failed':
                progress.update(task, description=f"Failed: {resp.error}")
                console.print()
                console.print(f"[bold red]✗ Video generation failed:[/bold red] {resp.error}")
                sys.exit(1)
            time.sleep(1)

        if timed_out:
            progress.update(task, description="Timed out after 10 minutes")
            console.print()
            console.print("[bold red]✗ Video generation timed out after 10 minutes. Try checking the status manually with 'sora list'.[/bold red]")
            sys.exit(1)
        

    console.print()

    # Download video
    do_download(client, console, video_id, 'video', '.')

def handle_list(args, client: OpenAI, console: Console) -> None:
    try:
        page = client.videos.list(limit=args.limit, order=args.order)
    except Exception as e:
        console.print(f"[bold red]✗ Failed to list videos:[/bold red] {e}")
        sys.exit(1)

    table = Table(title="Videos", show_header=True, header_style="bold magenta")
    table.add_column("ID", style="cyan", no_wrap=True)
    table.add_column("Status", style="yellow")
    table.add_column("Model", style="green")
    table.add_column("Progress", style="blue")
    table.add_column("Seconds", style="magenta")
    table.add_column("Size", style="white")
    table.add_column("Created", style="white")

    for v in page:
        created = time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(v.created_at))
        table.add_row(
            v.id,
            v.status,
            str(v.model),
            f"{v.progress}%",
            str(v.seconds),
            str(v.size),
            created,
        )

    console.print(table)


def handle_download(args, client: OpenAI, console: Console) -> None:
    # Ensure output directory exists
    try:
        if args.output_dir and args.output_dir != '.':
            os.makedirs(args.output_dir, exist_ok=True)
    except Exception as e:
        console.print(f"[bold red]✗ Failed to create output directory:[/bold red] {e}")
        sys.exit(1)

    errors = 0
    for vid in args.ids:
        try:
            do_download(client, console, vid, args.variant, args.output_dir)
        except Exception as e:
            errors += 1
            console.print(f"[bold red]✗ Failed to download {vid}:[/bold red] {e}")

    if errors:
        sys.exit(1)


def handle_delete(args, client: OpenAI, console: Console) -> None:
    errors = 0
    for vid in args.ids:
        try:
            client.videos.delete(vid)
            console.print(f"[bold green]✓ Deleted:[/bold green] [blue]{vid}[/blue]")
        except Exception as e:
            errors += 1
            console.print(f"[bold red]✗ Failed to delete {vid}:[/bold red] {e}")

    if errors:
        sys.exit(1)


def handle_cancel(args, client: OpenAI, console: Console) -> None:
    # Determine target video IDs
    target_ids: list[str] = []
    if getattr(args, 'all', False):
        try:
            page = client.videos.list(limit=args.limit, order='desc')
        except Exception as e:
            console.print(f"[bold red]✗ Failed to list videos:[/bold red] {e}")
            sys.exit(1)

        for v in page:
            if v.status in ('queued', 'in_progress'):
                target_ids.append(v.id)
    else:
        target_ids = list(getattr(args, 'ids', []) or [])

    if not target_ids:
        console.print("[bold yellow]No matching in-progress or queued videos to cancel.[/bold yellow]")
        return

    errors = 0
    cancelled = 0
    for vid in target_ids:
        try:
            # Retrieve to ensure it is cancellable
            v = client.videos.retrieve(vid)
            if v.status not in ('queued', 'in_progress'):
                console.print(f"[yellow]- Skipping {vid}:[/yellow] status is '{v.status}'")
                continue

            client.videos.delete(vid)
            cancelled += 1
            console.print(f"[bold green]✓ Cancelled:[/bold green] [blue]{vid}[/blue]")
        except Exception as e:
            errors += 1
            console.print(f"[bold red]✗ Failed to cancel {vid}:[/bold red] {e}")

    if cancelled and not errors:
        return
    if errors:
        sys.exit(1)

def do_download(client: OpenAI, console: Console, vid: str, variant: str, output_dir: str) -> None:
    if variant == 'video':
        filename = f"{vid}.mp4"
    elif variant == 'thumbnail':
        filename = f"thumbnail_{vid}.jpg"
    else:
        filename = f"spritesheet_{vid}.png"

    base_dir = output_dir or '.'
    filepath = os.path.join(base_dir, filename)

    with console.status(f"[bold green]Downloading {vid} -> {filepath}...", spinner="dots"):
        resp = client.videos.download_content(vid, variant=variant)
        resp.write_to_file(filepath)
    console.print(f"[bold green]✓ Downloaded:[/bold green] [blue]{filepath}[/blue]")

def cli() -> None:
    load_dotenv()
    client = create_client()
    args = parse_args()
    console = Console()

    if args.command == 'gen':
        handle_gen(args, client, console)
    elif args.command == 'list':
        handle_list(args, client, console)
    elif args.command == 'download':
        handle_download(args, client, console)
    elif args.command == 'delete':
        handle_delete(args, client, console)
    elif args.command == 'cancel':
        handle_cancel(args, client, console)


if __name__ == "__main__":
    cli()

