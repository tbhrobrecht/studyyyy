from flashcard import Flashcard
from learn_simulator import LearnSimulator


def make_cards(count):
    return [Flashcard(f"term_{i}", f"definition_{i}") for i in range(count)]


def test_build_initial_review_set_repeats_selected_cards():
    cards = make_cards(10)

    current_set, new_cards, next_index, carry_forward = (
        LearnSimulator._build_initial_review_set(cards)
    )

    assert len(new_cards) == 7
    assert len(current_set) == 14
    assert current_set[:7] == current_set[7:]
    assert next_index == 7
    assert carry_forward == []


def test_build_initial_review_set_prioritizes_carry_forward_cards():
    cards = make_cards(10)
    carry_forward = [cards[8], cards[9]]

    current_set, new_cards, next_index, remaining_carry = (
        LearnSimulator._build_initial_review_set(cards, 0, carry_forward)
    )

    assert new_cards[:2] == carry_forward
    assert len(new_cards) == 7
    assert current_set[:7] == current_set[7:]
    assert next_index == 5
    assert remaining_carry == []


def test_build_initial_review_set_handles_small_deck():
    cards = make_cards(3)

    current_set, new_cards, next_index, carry_forward = (
        LearnSimulator._build_initial_review_set(cards)
    )

    assert new_cards == cards
    assert current_set == cards + cards
    assert next_index == 3
    assert carry_forward == []


def test_cards_for_retry_keeps_unique_current_set_misses():
    cards = make_cards(4)
    incorrect_cards = [cards[1], cards[3], cards[1], Flashcard("outside", "x")]

    retry_cards = LearnSimulator._cards_for_retry(incorrect_cards, cards)

    assert retry_cards == [cards[1], cards[3]]
