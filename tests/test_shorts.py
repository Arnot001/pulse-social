import subprocess
from pathlib import Path

import pytest
from PIL import Image, ImageChops, ImageStat

from shorts.render import Project, export, frames


def test_portable_project(tmp_path):
    photo = tmp_path / "original.png"
    Image.new("RGB", (300, 200), "navy").save(photo)
    p = Project(str(photo), "Monday?", "Absolutely not.")
    for name in ("one.json", "two.json"):
        p.save(tmp_path / name)
    photo.unlink()
    assert len(list((tmp_path / "media").iterdir())) == 1
    restored = Project.load(tmp_path / "two.json")
    assert frames(restored)[0].size == (1080, 1920)
    restored.reveal = 9
    with pytest.raises(ValueError):
        frames(restored)


def verify(p, target):
    from imageio_ffmpeg import get_ffmpeg_exe

    export(p, target)
    result = subprocess.run([get_ffmpeg_exe(), "-v", "info", "-xerror", "-i", str(target),
                             "-vf", "scale=270:480", "-pix_fmt", "rgb24", "-f", "rawvideo", "-"],
                            capture_output=True, check=True)
    assert b"h264" in result.stderr and b"1080x1920" in result.stderr
    stride = 270*480*3
    assert len(result.stdout) == stride * 30 * p.seconds
    before, after = frames(p)
    for index, expected in [(0, before), (int(p.reveal*30)-1, before),
                            (int(p.reveal*30)+7, after), (30*p.seconds-1, after)]:
        frame = Image.frombytes("RGB", (270, 480), result.stdout[index*stride:(index+1)*stride])
        reference = expected.resize(frame.size)
        for centre in (p.top, p.bottom):
            y = round(480*centre/100)
            box = (0, y-50, 270, y+50)
            diff = ImageChops.difference(reference.crop(box), frame.crop(box))
            assert max(ImageStat.Stat(diff).mean) < 5
        frame.save(target.with_name(f"frame-{index}.png"))


def test_real_video(tmp_path):
    photo = tmp_path / "photo.png"
    Image.new("RGB", (360, 640), "teal").save(photo)
    verify(Project(str(photo), "HR called.", "I let it go to voicemail.", 2, 1, 25, 65),
           tmp_path / "video.mp4")


if __name__ == "__main__":
    folder = Path("proof")
    project = Project(str(folder / "office.png"), "HR asked where I see myself in five years.",
                      "According to the vet, that’s ambitious.", topic="Performance review")
    project.save(folder / "review.json")
    verify(Project.load(folder / "review.json"), folder / "review.mp4")
