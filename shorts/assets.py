"""Rights-noted local media reused across projects."""

from pathlib import Path
from uuid import uuid4

from PIL import Image

from .render import Project


def remember(folder, kind, source, credit):
    if kind not in ("photo", "cutout") or not source or not credit.strip():
        raise ValueError("Choose an image and enter its source and rights first.")
    with Image.open(source) as image:
        if kind == "cutout" and image.format != "PNG":
            raise ValueError("Choose a PNG cutout.")
        image.verify()
    folder = Path(folder) / "assets"
    folder.mkdir(exist_ok=True, parents=True)
    project = Project(topic=Path(source).stem, credit=credit.strip(), **{kind: source})
    path = folder / (uuid4().hex + ".json")
    project.save(path)
    return path


def catalog(folder):
    for path in (Path(folder) / "assets").glob("*.json"):
        try:
            item = Project.load(path)
            if Path(item.photo or item.cutout).is_file():
                yield item
        except (ValueError, OSError, TypeError):
            continue


def metadata(project):
    topic = project.topic.strip() or project.setup.strip()
    if not topic:
        raise ValueError("Enter a topic or setup first.")
    hashtag = "".join(c for c in topic.title() if c.isalnum())[:28]
    title = topic[:89].rstrip() + " #Shorts"
    return (
        f"{title}\n\n{project.setup.strip()}\nPulse Social • {project.style}"
        f"\n\n#Shorts #BritishComedy #{hashtag or 'Comedy'}\n\n"
        f"Tags: {topic}, {project.style}, British comedy, comedy shorts"
    )
