import json
from html import escape
from pathlib import Path
from typing import Any, Dict, List


def format_time(seconds: float) -> str:
    seconds = max(0.0, seconds)
    minutes, sec = divmod(int(seconds), 60)
    hours, minutes = divmod(minutes, 60)
    if hours:
        return f"{hours:d}:{minutes:02d}:{sec:02d}"
    return f"{minutes:d}:{sec:02d}"


def write_json_report(path: Path, payload: Dict[str, Any]) -> None:
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


def write_html_report(path: Path, payload: Dict[str, Any]) -> None:
    analyses: List[Dict[str, Any]] = payload["analyses"]
    clips: List[Dict[str, Any]] = payload["clips"]
    base = path.parent

    clip_rows = []
    for clip in clips:
        tags = ", ".join(escape(tag) for tag in clip.get("tags", []))
        clip_rows.append(
            "<tr>"
            f"<td>{escape(format_time(clip['start']))} - {escape(format_time(clip['end']))}</td>"
            f"<td>{clip['top_score']:.1f}</td>"
            f"<td>{escape(clip['summary'])}</td>"
            f"<td>{tags}</td>"
            "</tr>"
        )

    cards = []
    for item in sorted(analyses, key=lambda row: row["interest"], reverse=True):
        frame_rel = Path(item["frame_path"])
        try:
            frame_rel = frame_rel.relative_to(base)
        except ValueError:
            pass
        evidence = "".join(f"<li>{escape(text)}</li>" for text in item.get("evidence", []))
        tags = " ".join(f"<span>{escape(tag)}</span>" for tag in item.get("tags", []))
        cards.append(
            '<article class="card">'
            f'<img src="{escape(str(frame_rel))}" alt="Frame at {item["timestamp"]:.2f}s">'
            '<div class="body">'
            f'<div class="meta">{escape(format_time(item["timestamp"]))} · score {item["interest"]:.1f} · rarity {item["rarity"]:.1f}</div>'
            f'<h2>{escape(item["missed_detail"])}</h2>'
            f'<p>{escape(item["description"])}</p>'
            f"<ul>{evidence}</ul>"
            f'<div class="tags">{tags}</div>'
            "</div>"
            "</article>"
        )

    html = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>MomentLode Report</title>
  <style>
    :root {{
      color-scheme: light;
      --bg: #f7f7f4;
      --ink: #181b1f;
      --muted: #606872;
      --line: #d9d9d2;
      --accent: #0f766e;
      --paper: #ffffff;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      background: var(--bg);
      color: var(--ink);
      font-family: ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      line-height: 1.45;
    }}
    header, main {{
      width: min(1120px, calc(100% - 32px));
      margin: 0 auto;
    }}
    header {{
      padding: 32px 0 20px;
      border-bottom: 1px solid var(--line);
    }}
    h1 {{
      margin: 0 0 8px;
      font-size: clamp(28px, 4vw, 48px);
      letter-spacing: 0;
    }}
    .summary {{
      color: var(--muted);
      font-size: 15px;
    }}
    section {{
      padding: 24px 0;
      border-bottom: 1px solid var(--line);
    }}
    h2 {{
      margin: 0 0 8px;
      font-size: 18px;
      letter-spacing: 0;
    }}
    table {{
      width: 100%;
      border-collapse: collapse;
      background: var(--paper);
      border: 1px solid var(--line);
    }}
    th, td {{
      padding: 10px 12px;
      text-align: left;
      border-bottom: 1px solid var(--line);
      vertical-align: top;
      font-size: 14px;
    }}
    th {{ color: var(--muted); font-weight: 650; }}
    .grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
      gap: 16px;
    }}
    .card {{
      background: var(--paper);
      border: 1px solid var(--line);
      border-radius: 8px;
      overflow: hidden;
    }}
    .card img {{
      display: block;
      width: 100%;
      aspect-ratio: 16 / 9;
      object-fit: cover;
      background: #e5e5df;
    }}
    .body {{ padding: 14px; }}
    .meta {{
      margin-bottom: 8px;
      color: var(--accent);
      font-size: 13px;
      font-weight: 700;
    }}
    p {{ margin: 8px 0; color: var(--muted); }}
    ul {{ margin: 8px 0 12px; padding-left: 18px; }}
    .tags {{
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
    }}
    .tags span {{
      border: 1px solid var(--line);
      border-radius: 999px;
      padding: 3px 8px;
      color: var(--muted);
      font-size: 12px;
    }}
  </style>
</head>
<body>
  <header>
    <h1>MomentLode Report</h1>
    <div class="summary">
      {escape(payload["video"])} · model {escape(payload["model"])} · domain {escape(payload["domain"])} · {len(analyses)} frames analyzed
    </div>
  </header>
  <main>
    <section>
      <h2>Suggested Clips</h2>
      <table>
        <thead><tr><th>Time</th><th>Score</th><th>Why</th><th>Tags</th></tr></thead>
        <tbody>{''.join(clip_rows) if clip_rows else '<tr><td colspan="4">No clips crossed the threshold.</td></tr>'}</tbody>
      </table>
    </section>
    <section>
      <h2>Frame Findings</h2>
      <div class="grid">{''.join(cards)}</div>
    </section>
  </main>
</body>
</html>
"""
    path.write_text(html, encoding="utf-8")
