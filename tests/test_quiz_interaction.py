import random
import msvcrt

from flashcard import Flashcard
from learn_simulator import LearnSimulator


def test_quiz_term_to_definition_correct_selection(monkeypatch):
        """
        Simulate a stage-3 quiz interaction (term -> definition) and assert
        the Flashcard is updated correctly after a correct selection.

        How it works:
        - Create a target Flashcard that qualifies for stage 3 (ease >= 3).
        - Add additional cards to supply wrong options for the multiple-choice.
        - Monkeypatch random.sample and random.randint to make option
            generation deterministic and place the correct answer at position 1.
        - Monkeypatch msvcrt.getch to simulate the user pressing '1'.
        - Call _study_card_set_with_tracking with the single target card and assert that
            the card's repetitions, interval, and ease reflect a correct review.
        """
        # Prepare cards: target card will be stage 3 (ease >= 3 and repetitions > 0)
        target = Flashcard('T', 'Correct Definition', ease=3.5, repetitions=1)
        # Add several other cards to supply wrong definitions
        others = [Flashcard(f'O{i}', f'Def{i}') for i in range(1, 6)]

        sim = LearnSimulator([target] + others)

        # Make random deterministic: sample returns first k items, randint picks position 1
        monkeypatch.setattr(random, 'sample', lambda seq, k: list(seq)[:k])
        monkeypatch.setattr(random, 'randint', lambda a, b: 1)

        # Simulate user pressing '1' to select the first option (which we arrange to be correct)
        monkeypatch.setattr(msvcrt, 'getch', lambda: b'1')
        monkeypatch.setattr(sim, '_display_set_statistics', lambda stats: None)

        completed, incorrect = sim._study_card_set_with_tracking([target])

        # Ensure the set completed and the card was reviewed (repetitions increased)
        assert completed == [target]
        assert incorrect == []
        assert target.repetitions == 2
        # For the second repetition, interval should be set to 6 per SM-2
        assert target.interval == 6
        # Ease should be updated but remain >= 1.3
        assert target.ease >= 1.3
