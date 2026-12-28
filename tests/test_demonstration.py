import json

import pytest

from shorts import association, brain, demonstration as lab


@pytest.fixture
def teaching(tmp_path, monkeypatch):
    cards = [{k: f"test {k} {i}" for k in lab.FIELDS} for i in range(4)]
    path = tmp_path / "lesson004.json"
    path.write_text(json.dumps(cards), encoding="utf8")
    monkeypatch.setattr(association, "NOTES", tmp_path / "lesson003.json")
    return lab.examples()


@pytest.fixture
def local(monkeypatch):
    bodies = []

    def reply(endpoint, body, timeout):
        assert endpoint == "chat" and body["model"] == "qwen3:4b"
        bodies.append(body)
        keys = body["format"]["required"]
        return dict(
            model=association.MODEL,
            done_reason="stop",
            prompt_eval_count=750,
            message=dict(content=json.dumps({k: f"{k} {len(bodies)}" for k in keys})),
        )

    monkeypatch.setattr(brain, "api", reply)
    return bodies


def test_two_caption_control_preserves_stages(local, teaching):
    record = lab.baseline(lab.VISUALS[0], 1)
    assert len(local) == 4
    assert record["lines"] == ["line1 4", "line2 4"]
    assert list(local[1]["format"]["required"]) == [
        "event1",
        "link1",
        "event2",
        "link2",
    ]
    for request in local:
        prompt = request["messages"][1]["content"]
        assert "five" not in prompt.lower()
        assert all(card["caption"] not in prompt for card in teaching)


@pytest.mark.parametrize("rewrite", [False, True])
def test_worked_examples_and_order(teaching, local, rewrite):
    record = lab.demonstrate(lab.VISUALS[1], 2, rewrite=rewrite)
    assert len(teaching) == 6
    assert len(local) == (3 if rewrite else 1)
    prompt = local[0]["messages"][1]["content"]
    assert all(c[k] in prompt for c in teaching for k in lab.FIELDS)
    assert record["calls"][0]["messages"] == local[0]["messages"]
    assert record["lines"] == list(json.loads(record["calls"][-1]["raw"]).values())
    if rewrite:
        assert "line2 1" in local[1]["messages"][1]["content"]
        assert "edit1 2" in local[2]["messages"][1]["content"]
        assert "edit2 2" in local[2]["messages"][1]["content"]


def test_refuse_incomplete_or_oversize(teaching, local, monkeypatch):
    with pytest.raises(ValueError, match="budget"):
        lab.demonstrate("X" * 4096, 1)
    assert not local
    teaching[0]["weak"] = ""
    association.NOTES.with_name("lesson004.json").write_text(json.dumps(teaching[:4]))
    with pytest.raises(ValueError, match="Incomplete"):
        lab.examples()


def test_truncated_response(teaching, monkeypatch):
    monkeypatch.setattr(
        brain,
        "api",
        lambda *a, **k: dict(
            model=association.MODEL, done_reason="length", prompt_eval_count=750
        ),
    )
    with pytest.raises(ValueError, match="Incomplete"):
        lab.demonstrate(lab.VISUALS[2], 1)


@pytest.mark.parametrize(
    "pair",
    [
        ("He went out (a pause)", "Caption: the next day"),
        ("The lighthouse caught my telescope", "Unrelated"),
        (
            "Look at that rotating beacon above us",
            "Above us look at that rotating beacon",
        ),
    ],
)
def test_reused_material_or_labels(teaching, pair):
    teaching[0]["visual"] = "A distant lighthouse"
    teaching[0]["caption"] = "I bought a telescope"
    with pytest.raises(ValueError):
        lab.check_originality(pair, teaching, "An unrelated visual")
