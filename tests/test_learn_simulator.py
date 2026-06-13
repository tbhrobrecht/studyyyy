import random
from types import SimpleNamespace

import pytest

from learn_simulator import LearnSimulator


@pytest.fixture(autouse=True)
def deterministic_random(monkeypatch):
    """Make random.sample and random.randint deterministic for tests."""
    monkeypatch.setattr(random, "sample", lambda seq, k: list(seq)[:k])
    monkeypatch.setattr(random, "randint", lambda a, b: a)  # always choose first position
    yield


def make_card(term, definition, formula=None):
    return SimpleNamespace(term=term, definition=definition, formula=formula)


def test_get_random_definitions_options_enough_options():
    """
    Verify that when there are enough other definitions available,
    _get_random_options returns the requested number of wrong options
    and excludes the correct definition.

    How it works:
    - Build a small deck with 6 unique definitions.
    - Request 4 random definition-options for the correct item 'def0'.
    - Using the deterministic random fixture, the selection is predictable.
    - Assert the returned list has length 4 and does not contain the correct item.
    """
    cards = [make_card(f"term{i}", f"def{i}") for i in range(6)]
    sim = LearnSimulator(cards)
    opts = sim._get_random_options("def0", "definition", count=4)
    assert len(opts) == 4
    assert "def0" not in opts


def test_get_random_terms_options_pads_when_few():
        # only one other term exists -> should pad to requested count
        """
        Verify that when there are too few term options available,
        _get_random_options pads the returned list with placeholder strings
        until it reaches the requested count.

        How it works:
        - Create a deck with only two terms (A and B).
        - Request 4 wrong term-options for 'A'.
        - The implementation should return existing other terms and
            append placeholder values like '[Option N]' to reach 4 items.
        """
        cards = [make_card("A", "a"), make_card("B", "b")]
        sim = LearnSimulator(cards)
        opts = sim._get_random_options("A", "term", count=4)
        assert len(opts) == 4
        assert "A" not in opts
        # placeholders should be present if necessary
        assert any(opt.startswith("[Option") for opt in opts) or len(opts) == 1
