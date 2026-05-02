from __future__ import annotations

import json
import re
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path


ROOT = Path(__file__).resolve().parent

BIB_PATH = ROOT / "publications.bib"
DATA_OUT = ROOT / "data" / "publication_metrics.yml"
QMD_OUT = ROOT / "content" / "publication_metrics.qmd"

# Optional: after you get a free OpenAlex API key, paste it here or set env var manually later.
OPENALEX_API_KEY = ""


def clean_doi(value: str) -> str:
    value = value.strip()
    value = re.sub(r"^https?://(dx\.)?doi\.org/", "", value, flags=re.I)
    value = re.sub(r"^doi:", "", value, flags=re.I)
    return value.strip()


def parse_bib_entries(text: str) -> list[dict[str, str]]:
    entries = []

    entry_pattern = re.compile(
        r"@\w+\s*\{\s*([^,]+)\s*,(.*?)\n\}",
        flags=re.DOTALL | re.IGNORECASE,
    )

    field_pattern = re.compile(
        r"(\w+)\s*=\s*[\{\"](.+?)[\}\"]\s*,?",
        flags=re.DOTALL,
    )

    for entry_match in entry_pattern.finditer(text):
        key = entry_match.group(1).strip()
        body = entry_match.group(2)

        fields = {"key": key}

        for field_match in field_pattern.finditer(body):
            name = field_match.group(1).lower().strip()
            value = field_match.group(2).replace("\n", " ").strip()
            value = re.sub(r"\s+", " ", value)
            fields[name] = value

        entries.append(fields)

    return entries


def parse_existing_metrics(path: Path) -> dict[str, dict[str, str]]:
    if not path.exists():
        return {}

    metrics: dict[str, dict[str, str]] = {}
    current_key = ""

    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        key_match = re.match(r"^\s{2}([^:\s]+):\s*$", line)
        if key_match:
            current_key = key_match.group(1)
            metrics[current_key] = {}
            continue

        field_match = re.match(r"^\s{4}([\w_]+):\s*(.*)\s*$", line)
        if current_key and field_match:
            name = field_match.group(1)
            value = field_match.group(2).strip()
            if len(value) >= 2 and value[0] == value[-1] == '"':
                value = value[1:-1].replace('\\"', '"')
            metrics[current_key][name] = value

    return metrics


def fetch_openalex_by_doi(doi: str) -> dict | None:
    doi = clean_doi(doi)

    # OpenAlex accepts external IDs like doi:10.xxxx/yyyy.
    external_id = urllib.parse.quote(f"doi:{doi}", safe=":")
    url = f"https://api.openalex.org/works/{external_id}"

    params = {}
    if OPENALEX_API_KEY:
        params["api_key"] = OPENALEX_API_KEY

    if params:
        url += "?" + urllib.parse.urlencode(params)

    try:
        with urllib.request.urlopen(url, timeout=30) as response:
            return json.loads(response.read().decode("utf-8"))
    except Exception as exc:
        print(f"[WARN] OpenAlex lookup failed for DOI {doi}: {exc}")
        return None


def yaml_quote(value: str) -> str:
    return '"' + value.replace('"', '\\"') + '"'


def bib_escape(value: str) -> str:
    return value.replace("{", "\\{").replace("}", "\\}")


def format_metric_note(cited_by_count: int | None, journal_quartile: str, today: str) -> str:
    parts = []

    if cited_by_count is not None:
        parts.append(f"Citations: {cited_by_count}")

    if journal_quartile:
        parts.append(f"{journal_quartile}")

    if parts:
        parts.append(f"Updated {today}")

    return ". ".join(parts)


def replace_or_add_note(body: str, note: str) -> str:
    note_line = f"  note = {{{bib_escape(note)}}}"
    lines = body.rstrip().splitlines()

    for index, line in enumerate(lines):
        if re.match(r"^\s*note\s*=", line, flags=re.IGNORECASE):
            lines[index] = note_line
            return "\n".join(lines) + "\n"

    while lines and not lines[-1].strip():
        lines.pop()

    if lines and lines[-1].strip() and not lines[-1].rstrip().endswith(","):
        lines[-1] = lines[-1].rstrip() + ","

    lines.append(note_line)
    return "\n".join(lines) + "\n"


def update_bib_notes(text: str, notes: dict[str, str]) -> str:
    entry_pattern = re.compile(
        r"(@\w+\s*\{\s*([^,]+)\s*,)(.*?)(\n\})",
        flags=re.DOTALL | re.IGNORECASE,
    )

    def replace_entry(match: re.Match[str]) -> str:
        header = match.group(1)
        key = match.group(2).strip()
        body = match.group(3)
        closing = match.group(4)
        note = notes.get(key)

        if not note:
            return match.group(0)

        return header + replace_or_add_note(body, note) + closing

    return entry_pattern.sub(replace_entry, text)


def main() -> None:
    if not BIB_PATH.exists():
        raise FileNotFoundError(f"Missing {BIB_PATH}")

    bib_text = BIB_PATH.read_text(encoding="utf-8", errors="replace")
    entries = parse_bib_entries(bib_text)
    existing_metrics = parse_existing_metrics(DATA_OUT)

    DATA_OUT.parent.mkdir(parents=True, exist_ok=True)
    QMD_OUT.parent.mkdir(parents=True, exist_ok=True)

    today = date.today().isoformat()

    yaml_lines = [
        "# Auto-generated by update_pub_metrics.py.",
        "# You may manually edit only journal_quartile values; they are preserved on rerun.",
        f'updated: "{today}"',
        "publications:",
    ]

    qmd_lines = [
        "## Publication metrics",
        "",
        f'<span class="meta">Citation counts from OpenAlex. Updated: {today}.</span>',
        "",
    ]

    found_any = False
    notes: dict[str, str] = {}

    for entry in entries:
        key = entry.get("key", "")
        title = entry.get("title", "")
        journal = entry.get("journal") or entry.get("journaltitle") or ""
        year = entry.get("year", "")
        doi = entry.get("doi", "")
        journal_quartile = (
            existing_metrics.get(key, {}).get("journal_quartile")
            or existing_metrics.get(key, {}).get("quartile")
            or ""
        )

        yaml_lines.append(f"  {key}:")
        yaml_lines.append(f"    title: {yaml_quote(title)}")
        yaml_lines.append(f"    journal: {yaml_quote(journal)}")
        yaml_lines.append(f"    year: {yaml_quote(year)}")
        yaml_lines.append(f"    journal_quartile: {yaml_quote(journal_quartile)}")

        if not doi:
            yaml_lines.append("    found: false")
            yaml_lines.append('    reason: "missing DOI"')
            note = format_metric_note(None, journal_quartile, today)
            if note:
                notes[key] = note
            continue

        work = fetch_openalex_by_doi(doi)

        if not work:
            yaml_lines.append("    found: false")
            yaml_lines.append(f"    doi: {yaml_quote(clean_doi(doi))}")
            yaml_lines.append('    reason: "not found in OpenAlex"')
            note = format_metric_note(None, journal_quartile, today)
            if note:
                notes[key] = note
            continue

        found_any = True

        cited_by_count = work.get("cited_by_count", 0)
        openalex_id = work.get("id", "")
        openalex_url = openalex_id.replace("https://openalex.org/", "https://openalex.org/")

        yaml_lines.append("    found: true")
        yaml_lines.append(f"    doi: {yaml_quote(clean_doi(doi))}")
        yaml_lines.append(f"    cited_by_count: {cited_by_count}")
        yaml_lines.append(f"    openalex_id: {yaml_quote(openalex_id)}")
        yaml_lines.append(f"    source: \"OpenAlex\"")
        yaml_lines.append(f"    updated: {yaml_quote(today)}")

        note = format_metric_note(cited_by_count, journal_quartile, today)
        if note:
            notes[key] = note

        qmd_lines.extend(
            [
                f"**{title}**  ",
                f"{journal}, {year}.  ",
                f'<span class="meta">Citations: {cited_by_count} · Source: [OpenAlex]({openalex_url}) · Updated: {today}</span>',
                "",
            ]
        )

    if not found_any:
        qmd_lines.extend(
            [
                '<span class="meta">No DOI-based publication metrics were found. Add DOI fields to `publications.bib` and rerun the script.</span>',
                "",
            ]
        )

    DATA_OUT.write_text("\n".join(yaml_lines) + "\n", encoding="utf-8")
    QMD_OUT.write_text("\n".join(qmd_lines) + "\n", encoding="utf-8")

    if notes:
        updated_bib_text = update_bib_notes(bib_text, notes)
        BIB_PATH.write_text(updated_bib_text, encoding="utf-8")

    print(f"Written: {DATA_OUT}")
    print(f"Written: {QMD_OUT}")
    if notes:
        print(f"Updated notes in: {BIB_PATH}")
    print(f"Processed publications: {len(entries)}")


if __name__ == "__main__":
    main()
