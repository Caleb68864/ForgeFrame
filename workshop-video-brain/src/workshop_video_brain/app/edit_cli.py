"""CLI commands for filler cuts and word-timed captions."""
from __future__ import annotations

import json

import click


def register_commands(main: click.Group) -> None:
    """Register media editing commands on the application CLI."""
    from workshop_video_brain.edit_mcp.pipelines.caption_ass import PRESETS

    @main.command("filler-cut")
    @click.argument("source")
    @click.argument("transcript")
    @click.option("--dry-run", is_flag=True, help="List planned cuts without rendering.")
    @click.option("--output", default="", help="Explicit output file path.")
    @click.option("--output-dir", default="", help="Directory for the default output name.")
    @click.option("--overwrite", is_flag=True, help="Replace an existing output file.")
    @click.option("--keep-fillers", is_flag=True, help="Keep filler words.")
    @click.option("--keep-retakes", is_flag=True, help="Keep earlier repeated takes.")
    @click.option("--pause", type=float, default=0.2, show_default=True, help="Pause left at each cut.")
    @click.option("--min-retake-words", type=int, default=3, show_default=True)
    @click.option("--extra-filler", multiple=True, help="Additional filler word (repeatable).")
    @click.option("--json", "as_json", is_flag=True, help="Emit the full result as JSON.")
    def filler_cut(
        source: str,
        transcript: str,
        dry_run: bool,
        output: str,
        output_dir: str,
        overwrite: bool,
        keep_fillers: bool,
        keep_retakes: bool,
        pause: float,
        min_retake_words: int,
        extra_filler: tuple[str, ...],
        as_json: bool,
    ) -> None:
        """Plan or render cuts for filler words and earlier retakes."""
        from workshop_video_brain.edit_mcp.server.bundles.media_cut_fillers import media_cut_fillers

        result = media_cut_fillers(
            source,
            transcript,
            output_path=output,
            output_dir=output_dir,
            overwrite=overwrite,
            dry_run=dry_run,
            remove_fillers=not keep_fillers,
            remove_retakes=not keep_retakes,
            pause_seconds=pause,
            min_retake_words=min_retake_words,
            extra_fillers=json.dumps(list(extra_filler)),
        )
        if result["status"] == "error":
            click.echo(f"Error: {result['message']}", err=True)
            raise click.exceptions.Exit(1)
        if as_json:
            click.echo(json.dumps(result, indent=2, default=str))
            return
        data = result["data"]
        if dry_run:
            click.echo(
                f"Planned {data.get('cut_count', len(data.get('cuts', [])))} cuts, removing "
                f"{data.get('removed_seconds', 0.0):.2f}s of {data.get('source_duration', 0.0):.2f}s"
            )
            for cut in data.get("cuts", []):
                click.echo(
                    f"  {cut['start']:.2f}-{cut['end']:.2f}  {cut['reason']}  {json.dumps(cut['text'])}"
                )
        elif not data.get("cut_count", len(data.get("cuts", []))):
            click.echo("No cuts needed")
        else:
            click.echo(f"Wrote {data['output_path']}")

    @main.command("captions")
    @click.argument("source")
    @click.argument("transcript")
    @click.option("--preset", type=click.Choice(list(PRESETS), case_sensitive=False), default="pop", show_default=True)
    @click.option("--ass-only", is_flag=True, help="Write an ASS subtitle file without burning it in.")
    @click.option("--start", type=float, default=0.0, help="Start time in seconds.")
    @click.option("--end", type=float, default=0.0, help="End time in seconds (0 means the full clip).")
    @click.option("--output", default="", help="Explicit output file path.")
    @click.option("--output-dir", default="", help="Directory for the default output name.")
    @click.option("--overwrite", is_flag=True, help="Replace an existing output file.")
    @click.option("--json", "as_json", is_flag=True, help="Emit the full result as JSON.")
    def captions(
        source: str,
        transcript: str,
        preset: str,
        ass_only: bool,
        start: float,
        end: float,
        output: str,
        output_dir: str,
        overwrite: bool,
        as_json: bool,
    ) -> None:
        """Burn animated word captions or write an ASS subtitle file."""
        from workshop_video_brain.edit_mcp.server.bundles.media_captions import media_captions

        result = media_captions(
            source,
            transcript,
            preset=preset,
            output="file" if ass_only else "burn",
            start_seconds=start,
            end_seconds=end,
            output_path=output,
            output_dir=output_dir,
            overwrite=overwrite,
        )
        if result["status"] == "error":
            click.echo(f"Error: {result['message']}", err=True)
            raise click.exceptions.Exit(1)
        if as_json:
            click.echo(json.dumps(result, indent=2, default=str))
            return
        data = result["data"]
        path = data.get("ass_path") if ass_only else data.get("output_path")
        click.echo(f"Wrote {path}")
        click.echo(f"{preset} · {data.get('word_count', 0)} words")
