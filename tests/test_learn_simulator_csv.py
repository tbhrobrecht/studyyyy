import csv

from learn_simulator import LearnSimulator
from flashcard import Flashcard


def test_save_load_deck_without_formula(tmp_path):
    """
    Ensure that saving a deck without any formulas produces a CSV
    without a 'formula' header, and that loading the file restores
    Flashcard objects with no formula.

    How it works:
    - Create two Flashcard objects without formulas and save them to a tmp file.
    - Read the file directly with csv.DictReader to assert the header and rows.
    - Use LearnSimulator.load_deck to re-load the deck and verify the objects.
    """
    cards = [Flashcard('A', 'a', interval=6), Flashcard('B', 'b')]
    sim = LearnSimulator(cards)
    p = tmp_path / 'deck.csv'
    sim.save_deck(str(p))

    # Inspect file header and rows
    with open(p, newline='', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        assert 'formula' not in (reader.fieldnames or [])
        assert 'interval' in (reader.fieldnames or [])
        rows = list(reader)
        assert len(rows) == 2
        assert rows[0]['term'] == 'A'
        assert rows[0]['interval'] == '6'

    # Load back using class method
    loaded = LearnSimulator.load_deck(str(p))
    assert len(loaded.cards) == 2
    assert loaded.cards[0].term == 'A'
    assert loaded.cards[0].interval == 6
    assert loaded.cards[0].formula is None


def test_save_load_deck_with_formula(tmp_path):
    """
    Ensure that saving a deck with at least one card that has a formula
    includes a 'formula' column in the CSV and that loading restores
    the formula value on the Flashcard.

    How it works:
    - Create Flashcards where one contains a formula string.
    - Save the deck and inspect the CSV header and rows directly.
    - Reload with LearnSimulator.load_deck and assert the formula exists.
    """
    cards = [Flashcard('X', 'x', formula='x = y + 1'), Flashcard('Y', 'y')]
    sim = LearnSimulator(cards)
    p = tmp_path / 'deck.csv'
    sim.save_deck(str(p))

    # Inspect file header and rows
    with open(p, newline='', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        assert 'formula' in (reader.fieldnames or [])
        assert 'interval' in (reader.fieldnames or [])
        rows = list(reader)
        assert rows[0]['formula'] == 'x = y + 1'

    # Load back using class method
    loaded = LearnSimulator.load_deck(str(p))
    assert any(c.formula == 'x = y + 1' for c in loaded.cards)


def test_save_load_deck_with_images(tmp_path):
    cards = [
        Flashcard(
            'Neuron',
            'A signal-processing cell',
            question_image='practice_decks/media/neuron_prompt.png',
            answer_image='practice_decks/media/neuron_answer.png',
        )
    ]
    sim = LearnSimulator(cards)
    p = tmp_path / 'deck.csv'
    sim.save_deck(str(p))

    with open(p, newline='', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        assert 'question_image' in (reader.fieldnames or [])
        assert 'answer_image' in (reader.fieldnames or [])
        row = next(reader)
        assert row['question_image'] == 'practice_decks/media/neuron_prompt.png'

    loaded = LearnSimulator.load_deck(str(p))
    assert loaded.cards[0].question_image == 'practice_decks/media/neuron_prompt.png'
    assert loaded.cards[0].answer_image == 'practice_decks/media/neuron_answer.png'
