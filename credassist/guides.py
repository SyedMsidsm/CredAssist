"""Loads the guides and splits them into sections by heading."""
import re
import tomllib
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Literal

HEADING = re.compile(r"^(#{1,3})\s+(.*)$")


@dataclass(frozen=True)
class Source:
    name: str
    url: str
    checked: date


@dataclass(frozen=True)
class Section:
    id: str
    guide_title: str
    heading: str  # "Escalation Matrix: Level 1: Branch Manager" for nested headings
    kind: Literal["credit", "bank"]
    text: str  # plain text: no heading, no ** or ` marks, no Sources line
    sources: tuple[Source, ...]


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def load_sections(content_dir: Path) -> list[Section]:
    content_dir = Path(content_dir)
    config = tomllib.loads((content_dir / "guides.toml").read_text(encoding="utf-8"))
    sources = {key: Source(**value) for key, value in config.get("sources", {}).items()}
    sections: list[Section] = []

    for guide in config["guides"]:
        parent, heading, lines, used = "", "", [], []

        def close() -> None:
            if heading and lines:
                sections.append(Section(
                    f"{guide['id']}#{_slug(heading)}", guide["title"], heading,
                    guide["kind"], "\n".join(lines), tuple(used),
                ))

        for line in (content_dir / guide["file"]).read_text(encoding="utf-8").splitlines():
            match = HEADING.match(line)
            if match:
                close()
                level, title = len(match[1]), match[2].strip()
                if level == 2:
                    parent = title
                heading = "" if level == 1 else title if level == 2 or not parent else f"{parent}: {title}"
                lines, used = [], []
            elif line.startswith("Sources:"):
                for key in line.removeprefix("Sources:").split(","):
                    if key.strip() not in sources:
                        raise ValueError(f"{guide['file']}: unknown source {key.strip()}")
                    used.append(sources[key.strip()])
            else:
                line = line.replace("**", "").replace("`", "").rstrip()
                if line:
                    lines.append(line)
        close()
    return sections
