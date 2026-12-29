"""School intake, durable local outputs, held-out tests and existing UI."""
import datetime as dt
import json
import sqlite3
import tkinter as tk
from pathlib import Path

import pytest
from shorts import brain, comedy_school as school, lab, studio


def card(video="123", **updates):
    # Synthetic fixture tests validation only. Never used as a real reference.
    data = dict(id=f"sample-{video}", source_url=f"https://www.tiktok.com/@example/video/{video}",
                creator="@example", caption="A small ordinary expectation",
                dialogue="None documented", visual="Someone gestures awkwardly.",
                timing="The gesture comes after the setup.", expectation="A normal response",
                payoff="A surprising implication", explanation="The reaction changes the meaning.",
                expression="Awkward glance", audio="Not observed", avoid="Do not explain the reaction.",
                lesson="Let an awkward gesture supply the implication.",
                original_example="A clerk receives a circular letter and quietly bins it.",
                observation_notes="Synthetic fixture, not actual video", mechanisms=["dark humour", "awkward"],
                cues=["gesture", "awkward"], complete_video=True)
    data.update(updates)
    return data


def save(folder, data):
    folder.mkdir(parents=True, exist_ok=True)
    (folder / (data["id"] + ".json")).write_text(json.dumps(data), encoding="utf8")


def fake_api(calls):
    def call(endpoint, body, timeout):
        assert endpoint == "chat" and body["model"] == "qwen3:4b"
        assert body["options"]["num_thread"] in (1, 2) and body["options"]["num_gpu"] == 0
        calls.append(body)
        return dict(model=school.MODEL, done_reason="stop", prompt_eval_count=200,
                    message=dict(content=json.dumps({k: "Model test text " + k for k in body["format"]["required"]})))
    return call


def test_intake_photo_partial_duplicate_and_unobserved(tmp_path):
    save(tmp_path, card())
    save(tmp_path, card("456", media_type="photo", complete_video=False, complete_media=True,
                        source_url="https://www.tiktok.com/@example/photo/456?foo=bar"))
    save(tmp_path, card("789", complete_video=False))
    save(tmp_path, card("111", payoff="Not observed"))
    save(tmp_path, card("999", source_url="https://www.tiktok.com/@example/video/123?foo=bar"))
    rows, errors = school.intake(tmp_path)
    assert len(rows) == 3 and len(errors) == 2
    assert [r["media_type"] for r in school.educational_records(tmp_path)] == ["video", "photo"]
    assert all("?" not in r["source_url"] for r in rows)
    assert school.progress(tmp_path, rows, errors)["complete_photos"] == 1
    with pytest.raises(ValueError):
        school.validate(card(media_type="photo"))
    with pytest.raises(ValueError):
        school.validate(card(complete_video=False, complete_media=True))
    with pytest.raises(ValueError):
        school.validate(card(source_url="https://tiktok.com.evil.invalid/@example/video/123"))


def test_search_and_retrieve_without_ratings(tmp_path):
    folder = tmp_path / "intake"
    data = card(lesson="Recognise unique deadpan gesture", cues=["unique", "gesture"],
                mechanisms=["unique", "gesture"])
    save(folder, data)
    lib = brain.Library(tmp_path / "db", school_intake=folder)
    lib.rate("work", "Deadpan", ("old setup", "old ending"), None, "Shite")
    with sqlite3.connect(lib.db) as db:
        before = db.execute("select * from joke_feedback").fetchall()
    matches = lib.reference_records("unique")
    assert len(matches) == 1 and matches[0]["rating"] is None
    assert matches[0]["id"] == data["id"] and not lib.records()
    assert lib.reference_lessons("", "", "unique gesture")[0]["id"] == data["id"]
    with sqlite3.connect(lib.db) as db:
        assert db.execute("select * from joke_feedback").fetchall() == before


def test_course_stages_preserve_all_raw_outputs_and_resume(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(brain, "api", fake_api(calls))
    reference = school.validate(card())
    deadline = school.utc() + dt.timedelta(minutes=10)
    assert school.study_one(tmp_path, reference, deadline)
    assert len(calls) == 5
    prompts = [b["messages"][-1]["content"] for b in calls]
    assert reference["payoff"] not in prompts[0] and reference["payoff"] in prompts[1]
    assert "Model test text rule" in prompts[2]
    assert "Model test text revision" in prompts[4]
    root = tmp_path / "studies" / reference["id"]
    assert len(list(root.glob("*-attempt-*.json"))) == 5
    assert school.read(root/"complete.json")["student"]["rewrite"]["caption"] == "Model test text caption"
    assert "caption unchanged after critique" in school.read(root/"complete.json")["format_flags"]["rewrite"]
    assert school.study_one(tmp_path, reference, deadline) and len(calls) == 5
    with pytest.raises(ValueError, match="changed"):
        school.study_one(tmp_path, dict(reference, payoff="Different"), deadline)


def test_failed_model_attempt_retained_then_retry(tmp_path, monkeypatch):
    def invalid(*args, **kwargs):
        return dict(model=school.MODEL, done_reason="stop", prompt_eval_count=200,
                    message=dict(content="this is incomplete JSON"))
    monkeypatch.setattr(brain, "api", invalid)
    assert school.request(tmp_path, "stage", "Study", ("caption",), 32) is None
    failed = school.read(tmp_path/"stage-attempt-01.json")
    assert failed["status"] == "failed" and failed["response"]["message"]["content"] == "this is incomplete JSON"
    calls = []
    monkeypatch.setattr(brain, "api", fake_api(calls))
    assert school.request(tmp_path, "stage", "Study", ("caption",), 32)["caption"] == "Model test text caption"
    assert len(calls) == 1
    school.request(tmp_path, "stage", "Study", ("caption",), 32)
    assert len(calls) == 1 and school.read(tmp_path/"stage-attempt-01.json") == failed


def test_exam_matched_arms_no_feedback_and_held_out(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(brain, "api", fake_api(calls))
    reference = school.validate(card())
    deadline = school.utc()+dt.timedelta(minutes=5)
    assert school.study_one(tmp_path, reference, deadline)
    scene = dict(id="new", visual="An awkward gesture", dialogue="Silent", timing="Pause",
                 source_url="", evidence="written unseen visual; not real footage")
    with pytest.raises(ValueError, match="already studied"):
        school.exam(tmp_path, [dict(scene, source_url=reference["source_url"])], [reference], deadline)
    school.exam(tmp_path, [scene], [reference], deadline)
    exam_calls = calls[-4:]
    a, b = [c["messages"][-1]["content"] for c in exam_calls[::2]]
    assert ("Mechanism notes" in a) != ("Mechanism notes" in b)
    assert all("An awkward gesture" in c["messages"][-1]["content"] for c in exam_calls)
    assert all(c["options"] == exam_calls[0]["options"] for c in exam_calls)
    rows = list(lab.comparisons(tmp_path/"exam"))
    assert len(rows) == 1 and rows[0][1]["votes"] == [None]*3
    lib = brain.Library(tmp_path/"library")
    path, row = rows[0]
    lab.record_vote(path,row,0,"neither",lib,note="Human review example")
    assert not lib.blocked()
    school.exam(tmp_path, [scene], [reference], deadline)
    assert len(calls) == 9 and school.read(path)["review_notes"][0] == "Human review example"


def test_resume_pause_never_calls_model(tmp_path, monkeypatch):
    calls=[]
    monkeypatch.setattr(brain, "api", fake_api(calls))
    (tmp_path/"pause.flag").write_text("pause")
    assert not school.study_one(tmp_path, school.validate(card()),
                                school.utc() + dt.timedelta(minutes=5))
    assert not calls


def test_ui_exposes_established_school_cards_read_only(tmp_path, monkeypatch):
    folder=tmp_path/"intake"
    save(folder, card())
    library=brain.Library(tmp_path/"db", school_intake=folder)
    monkeypatch.setattr(studio, "Library", lambda: library)
    root=tk.Tk()
    root.withdraw()
    try:
        win=studio.Studio(root)
        win.show_educational_references()
        win.update()
        selector=next(w for w in win.educational_window.winfo_children()
                      if isinstance(w,studio.ttk.Combobox))
        assert len(selector.cget("values")) == 9
        selector.current(8)
        selector.event_generate("<<ComboboxSelected>>")
        win.update()
        viewer=next(w for w in win.educational_window.winfo_children() if isinstance(w,tk.Text))
        assert viewer.cget("state") == "disabled"
        assert all(x in viewer.get("1.0","end") for x in ("Original_Example", "Synthetic fixture", "@example"))
    finally:
        root.destroy()


def test_persistent_student_memory_separate_from_established_evidence(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(brain, "api", fake_api(calls))
    src = tmp_path/"intake"
    new = school.validate(card())
    save(src, new)
    runs = tmp_path/"runs"
    run = runs/"comedy-school-test"
    assert school.study_one(run, new, school.utc()+dt.timedelta(minutes=5))
    lib = brain.Library(tmp_path/"db", school_intake=src, school_runs=runs)
    row = next(r for r in lib.reference_records() if r["id"] == new["id"])
    assert row["student_rule"] == "Model test text rule"
    assert "not a human rating" in row["student_provenance"] and row["rating"] is None
    assert not lib.records() and not lib.blocked()
    lessons = lib.reference_lessons("","","awkward gesture")
    assert all("student_rule" not in lesson for lesson in lessons)
    assert school.progress(run, [new], [])["completed_tiktok_studies"] == 1
    assert len(school.legacy_references()) == 8
    assert all(not r["complete_video"] and r["source_kind"] == "legacy" for r in school.legacy_references())


def test_mechanical_diagnostics_do_not_rate_or_rewrite():
    line = "The joke is that she is standing in the kitchen and talking about what the video shows."
    flags = school.caption_flags(line, line, [line])
    assert len(flags) == 4

def observed_exam(n):
    return [dict(card(str(10000+i)), complete_media=True, media_type="video")
            for i in range(n)]


def test_twenty_holdout_limit_and_missing_or_partial(tmp_path):
    path = tmp_path / "exam.json"
    with pytest.raises(ValueError, match="manifest"):
        school.find_exam(path, require_observed=True)
    rows = observed_exam(20)
    path.write_text(json.dumps(rows), encoding="utf8")
    assert len(school.find_exam(path, require_observed=True)) == 20
    path.write_text(json.dumps(observed_exam(21)), encoding="utf8")
    with pytest.raises(ValueError, match="1-20"):
        school.find_exam(path, require_observed=True)
    rows[0]["complete_media"] = False
    path.write_text(json.dumps(rows), encoding="utf8")
    with pytest.raises(ValueError, match="completely observed"):
        school.find_exam(path, require_observed=True)


def test_course_clock_waits_for_complete_disjoint_corpus(tmp_path, monkeypatch):
    folder = tmp_path / "intake"
    path = tmp_path / "comedy-school-exam.json"
    run = tmp_path / "run"
    called = []
    monkeypatch.setattr(school, "local_model_available", lambda: called.append(True))
    path.write_text(json.dumps(observed_exam(20)), encoding="utf8")
    save(folder, card("1"))
    with pytest.raises(ValueError, match="1/80 teaching"):
        school.run_course(run, folder, path)
    assert not called and not (run / "course.json").exists()
    for i in range(2, 81):
        save(folder, card(str(i)))
    assert len(school.course_material(run, folder, path)[2]) == 80
    save(folder, card("10000"))
    with pytest.raises(ValueError, match="overlaps"):
        school.course_material(run, folder, path)
    assert all(r["id"] != "sample-10000" for r in school.educational_records(folder))
    (folder / "sample-10000.json").unlink()
    prior = school.validate(card("10000"))
    school.snapshot_reference(run / "studies" / prior["id"], prior)
    with pytest.raises(ValueError, match="prior study"):
        school.course_material(run, folder, path)


def private_card(**updates):
    data = card("private", source_url="", creator="Not observed",
                source_kind="user_recording", source_file="private-upload.mp4",
                library_file_id="libfile_example012345", approx_window_seconds=[0, 10],
                media_type="video", complete_media=True)
    data.update(updates)
    return data


def test_private_recording_provenance_and_holdout(tmp_path):
    folder = tmp_path / "intake"
    exam_path = tmp_path / school.EXAM_FILE.name
    save(folder, card("1"))
    save(folder, private_card())
    save(folder, private_card(id="duplicate", approx_window_seconds=[1, 8]))
    save(folder, private_card(id="separate", approx_window_seconds=[10, 20]))
    rows, errors = school.intake(folder)
    assert len(rows) == 3 and len(errors) == 1
    private = next(r for r in rows if r["source_kind"] == "user_recording")
    assert private["source_url"] == ""
    assert private["library_file_id"] == "libfile_example012345"
    assert school.source_label(private).startswith("Private user recording")
    with pytest.raises(ValueError, match="unverified post"):
        school.validate(private_card(source_url="https://www.tiktok.com/@example/video/99"))
    with pytest.raises(ValueError, match="time range"):
        school.validate(private_card(approx_window_seconds=[10, 1]))
    held = private_card(id="held", approx_window_seconds=[15, 18])
    exam_path.write_text(json.dumps([held]), encoding="utf8")
    assert len(school.find_exam(exam_path, require_observed=True)) == 1
    with pytest.raises(ValueError, match="overlaps"):
        school.course_material(tmp_path/"run", folder, exam_path)
    results = school.educational_records(folder)
    assert all(not school.same_source(r, held) for r in results)
    assert any(r["source_kind"] == "user_recording" and r["rating"] is None for r in results)


def test_exam_interpretation_retains_modality_mismatch_without_answer(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(brain, "api", fake_api(calls))
    reference = school.validate(card())
    deadline = school.utc() + dt.timedelta(minutes=5)
    assert school.study_one(tmp_path, reference, deadline)
    scene = private_card(id="held", caption="TEXT CUE caption says yes",
                         dialogue="SPOKEN CUE says no", audio="SOUND CUE soft laugh",
                         visual="An awkward gesture", expression="EXPRESSION CUE grin",
                         timing="TIMING CUE sudden pause")
    scene.update(evidence="private recording", payoff="SECRET WORKED ANSWER")
    school.exam(tmp_path, [scene], [reference], deadline)
    prompts = [c["messages"][-1]["content"] for c in calls[-4:]]
    for p in prompts[::2]:
        assert all(cue in p for cue in ("TEXT CUE", "SPOKEN CUE", "SOUND CUE", "EXPRESSION CUE", "TIMING CUE"))
        assert "SECRET WORKED ANSWER" not in p
    for p in prompts[1::2]:
        assert "TEXT CUE" not in p and "SPOKEN CUE" in p and "SOUND CUE" in p
        assert "SECRET WORKED ANSWER" not in p
    assert (("Mechanism notes" in prompts[0]) != ("Mechanism notes" in prompts[2]))
    assert school.read(tmp_path/"exam"/"pair-01.json")["votes"] == [None]*3
