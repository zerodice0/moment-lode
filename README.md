# MomentLode

MomentLode is a local-first tool for finding interesting moments buried in long
footage. The first target is a CLI pipeline that samples video frames, scores
candidate moments with local vision models, and writes reviewable JSON/HTML
reports with timestamps, evidence, tags, and suggested clips.

The intended MVP use cases are gameplay and scuba videos where small details can
be easy to miss: hidden enemies, UI clues, glitches, rare marine life, camouflaged
animals, unsafe dive situations, or subtle diver signals.

The planned direction is CLI first, then a local web UI once the backend pipeline
is stable.

## Requirements

- Python 3.9+
- `ffmpeg` and `ffprobe`
- Ollama running locally
- A vision-capable model pulled locally, for example:

```bash
ollama pull gemma4:e4b
```

If your Ollama install uses another Gemma tag, pass it with `--model`.

## Usage

```bash
python3 -m moment_lode /path/to/video.mp4 --domain game --model gemma4:e4b
```

Useful options:

```bash
python3 -m moment_lode /path/to/video.mp4 \
  --domain scuba \
  --every 6 \
  --max-frames 80 \
  --threshold 7 \
  --output reports/dive-review
```

Outputs:

- `report.json`: structured results
- `report.html`: quick visual review page
- `frames/`: sampled frames referenced by the report

For pipeline testing without a local model:

```bash
python3 -m moment_lode /path/to/video.mp4 --mock --output reports/mock
```

## Development

Run the unit tests:

```bash
python3 -m unittest discover -s tests
```

## Notes

This is not a safety-certified analysis tool. Treat scuba safety findings as
review hints, not authoritative judgments.

## Planning Docs

- [Feature design](docs/feature-design.md)
- [Implementation plan](docs/implementation-plan.md)
