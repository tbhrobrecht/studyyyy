from flashcard import Flashcard
from learn_simulator import LearnSimulator
import web_study


def use_temp_deck_dirs(tmp_path, monkeypatch):
    template_dir = tmp_path / "vocabulary_template"
    deck_dir = tmp_path / "practice_decks"
    monkeypatch.setattr(web_study, "TEMPLATE_DIR", template_dir)
    monkeypatch.setattr(web_study, "DECK_DIR", deck_dir)
    template_dir.mkdir()
    deck_dir.mkdir()
    return template_dir, deck_dir


def test_web_session_initializes_template_and_saves_review(tmp_path, monkeypatch):
    template_dir, deck_dir = use_temp_deck_dirs(tmp_path, monkeypatch)
    template_path = template_dir / "basics.csv"
    LearnSimulator([Flashcard("Term", "Definition")]).save_deck(str(template_path))

    session = web_study.StudySession.create("basics")
    task = session.public_state()["task"]

    assert task["mode"] == "review"
    result = session.submit_answer({"remembered": True})

    assert result["feedback"]["correct"] is True
    saved = LearnSimulator.load_deck(str(deck_dir / "basics.csv"))
    assert saved.cards[0].repetitions == 1
    assert saved.cards[0].last_review is not None


def test_web_session_advances_to_next_prompt_after_answer(tmp_path, monkeypatch):
    template_dir, _deck_dir = use_temp_deck_dirs(tmp_path, monkeypatch)
    template_path = template_dir / "basics.csv"
    cards = [
        Flashcard("First", "Definition 1"),
        Flashcard("Second", "Definition 2"),
    ]
    LearnSimulator(cards).save_deck(str(template_path))

    session = web_study.StudySession.create("basics")
    first_task = session.public_state()["task"]
    result = session.submit_answer({"remembered": True})

    assert first_task["prompt"] == "First"
    assert result["state"]["task"]["prompt"] == "Second"


def test_web_session_scores_mcq_choice(tmp_path, monkeypatch):
    _template_dir, deck_dir = use_temp_deck_dirs(tmp_path, monkeypatch)
    deck_path = deck_dir / "quiz.csv"
    card = Flashcard(
        question="Pick one",
        option_a="Wrong",
        option_b="Right",
        option_c="Also wrong",
        option_d="Nope",
        correct_answer="b",
        ease=2.5,
        repetitions=1,
    )
    LearnSimulator([card]).save_deck(str(deck_path))

    session = web_study.StudySession.create("quiz")
    task = session.public_state()["task"]
    correct_id = next(iter(session.current_task["correctIds"]))
    result = session.submit_answer({"selected": [correct_id]})

    assert task["mode"] == "choice"
    assert result["feedback"]["correct"] is True
    saved = LearnSimulator.load_deck(str(deck_path))
    assert saved.cards[0].repetitions == 2


def test_web_session_exposes_card_and_option_images(tmp_path, monkeypatch):
    _template_dir, deck_dir = use_temp_deck_dirs(tmp_path, monkeypatch)
    deck_path = deck_dir / "image_quiz.csv"
    card = Flashcard(
        question="Pick the labeled structure",
        option_a="Axon",
        option_b="Dendrite",
        option_c="Nucleus",
        option_d="Synapse",
        correct_answer="a",
        ease=2.5,
        repetitions=1,
        question_image="practice_decks/media/neuron.png",
        answer_image="practice_decks/media/axon.png",
        option_a_image="practice_decks/media/option_axon.png",
    )
    LearnSimulator([card]).save_deck(str(deck_path))

    session = web_study.StudySession.create("image_quiz")
    task = session.public_state()["task"]
    option_a = next(option for option in task["options"] if option["id"] == "a")

    assert task["media"]["question"] == "/media/practice_decks/media/neuron.png"
    assert option_a["image"] == "/media/practice_decks/media/option_axon.png"

    result = session.submit_answer({"selected": ["a"]})
    assert result["feedback"]["media"]["answer"] == "/media/practice_decks/media/axon.png"
