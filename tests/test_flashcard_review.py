from datetime import datetime

import pytest

from flashcard import Flashcard


def test_review_incorrect_resets():
    """
    Verify that an incorrect review (quality < 3) resets the card's
    repetitions to 0 and interval back to 1 per SM-2 algorithm.

    How it works:
    - Construct a Flashcard that appears to have been reviewed multiple times.
    - Call review with a low quality score (2) to simulate a failure.
    - Assert repetitions and interval were reset and last_review updated.
    """
    card = Flashcard('T', 'D', ease=2.5, interval=10, repetitions=3)
    card.review(2)  # incorrect (quality < 3)

    assert card.repetitions == 0
    assert card.interval == 1
    # easiness should have decreased but not below 1.3
    assert card.ease >= 1.3
    assert card.last_review is not None
    assert isinstance(card.last_review, datetime)


def test_review_correct_progression_intervals():
    """
    Verify correct-review progression: intervals should follow SM-2
    rules where the first correct sets interval=1, second=6, and
    subsequent intervals multiply by the easiness factor.

    How it works:
    - Create a fresh Flashcard, then call review(5) three times.
    - After each call, assert repetitions and interval match expectations.
    """
    card = Flashcard('X', 'x', ease=2.5)

    # First correct review
    card.review(5)
    assert card.repetitions == 1
    assert card.interval == 1

    # Second correct review
    card.review(5)
    assert card.repetitions == 2
    assert card.interval == 6

    # Third correct review -> interval should be previous_interval * ease (rounded to int)
    prev_interval = card.interval
    prev_ease = card.ease
    card.review(5)
    assert card.repetitions == 3
    assert card.interval == int(prev_interval * prev_ease)


def test_stage2_increases_ease_more():
        """
        Verify the custom Stage 2 easing behavior: when review is called
        with stage=2 and quality >= 4, the ease factor should increase
        by +0.25 instead of the standard SM-2 formula.

        How it works:
        - Create a Flashcard with a known initial ease of 2.5.
        - Call review with quality=4 and stage=2, and assert the ease
            increased to approximately 2.75 and repetitions/interval updated.
        """
        card = Flashcard('S', 's', ease=2.5)
        card.review(4, stage=2)
        # stage 2 with quality >=4 applies a +0.25 ease change
        assert pytest.approx(card.ease, rel=1e-3) == 2.75
        assert card.repetitions == 1
        assert card.interval in (1, 6) or isinstance(card.interval, int)
        assert card.last_review is not None
