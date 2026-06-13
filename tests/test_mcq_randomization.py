"""
Unit tests for MCQ randomization feature
"""
import random
import msvcrt
from flashcard import Flashcard
from learn_simulator import LearnSimulator


def test_mcq_randomization_single_answer(monkeypatch):
    """Test that MCQ options are randomized and user input maps correctly"""
    
    # Create MCQ card
    card = Flashcard(
        question="Test question?",
        option_a="Option A",
        option_b="Option B (correct)",
        option_c="Option C",
        option_d="Option D",
        correct_answer="b",
        ease=2.5,
        repetitions=0
    )
    
    simulator = LearnSimulator([card])
    
    # Mock random.shuffle to create a known order: ['d', 'b', 'a', 'c']
    # This means option 2 will be the correct answer 'b'
    def mock_shuffle(lst):
        # Rearrange list to ['d', 'b', 'a', 'c']
        if len(lst) == 4 and set(lst) == {'a', 'b', 'c', 'd'}:
            lst[0], lst[1], lst[2], lst[3] = 'd', 'b', 'a', 'c'
    
    monkeypatch.setattr(random, 'shuffle', mock_shuffle)
    
    # Simulate user pressing '2' (which should map to 'b')
    monkeypatch.setattr(msvcrt, 'getch', lambda: b'2')
    
    # Call the MCQ practice mode
    result, response_time = simulator._mcq_practice_mode(card, allow_hints=False)
    
    # Verify correct answer was recognized
    assert result == True
    assert response_time is not None


def test_mcq_randomization_multi_answer(monkeypatch):
    """Test that multi-answer MCQ randomization works correctly"""
    
    # Create multi-answer MCQ card
    card = Flashcard(
        question="Select all correct answers",
        option_a="Correct 1",
        option_b="Incorrect 1",
        option_c="Correct 2",
        option_d="Incorrect 2",
        correct_answer="a,c",
        ease=2.5,
        repetitions=0
    )
    
    simulator = LearnSimulator([card])
    
    # Mock random.shuffle to create known order: ['c', 'a', 'b', 'd']
    # Correct answers 'a' and 'c' are now at positions 2 and 1
    def mock_shuffle(lst):
        if len(lst) == 4 and set(lst) == {'a', 'b', 'c', 'd'}:
            lst[0], lst[1], lst[2], lst[3] = 'c', 'a', 'b', 'd'
    
    monkeypatch.setattr(random, 'shuffle', mock_shuffle)
    
    # Simulate user entering '1,2' (which should map to 'c' and 'a')
    input_sequence = list('1,2\r')
    input_iter = iter(input_sequence)
    
    def mock_getch():
        try:
            char = next(input_iter)
            return char.encode() if char != '\r' else b'\r'
        except StopIteration:
            return b'\x1b'  # ESC if we run out
    
    monkeypatch.setattr(msvcrt, 'getch', mock_getch)
    
    # Call the MCQ practice mode
    result, response_time = simulator._mcq_practice_mode(card, allow_hints=False)
    
    # Verify correct answer was recognized (both correct answers selected)
    assert result == True
    assert response_time is not None


def test_mcq_randomization_incorrect_answer(monkeypatch):
    """Test that incorrect answers are properly detected with randomization"""
    
    # Create MCQ card
    card = Flashcard(
        question="Test question?",
        option_a="Option A (correct)",
        option_b="Option B",
        option_c="Option C",
        option_d="Option D",
        correct_answer="a",
        ease=2.5,
        repetitions=0
    )
    
    simulator = LearnSimulator([card])
    
    # Mock random.shuffle to create known order: ['b', 'c', 'd', 'a']
    # Correct answer 'a' is now at position 4
    def mock_shuffle(lst):
        if len(lst) == 4 and set(lst) == {'a', 'b', 'c', 'd'}:
            lst[0], lst[1], lst[2], lst[3] = 'b', 'c', 'd', 'a'
    
    monkeypatch.setattr(random, 'shuffle', mock_shuffle)
    
    # Simulate user pressing '1' (which maps to 'b', incorrect)
    monkeypatch.setattr(msvcrt, 'getch', lambda: b'1')
    
    # Call the MCQ practice mode
    result, response_time = simulator._mcq_practice_mode(card, allow_hints=False)
    
    # Verify incorrect answer was recognized
    assert result == False
    assert response_time is not None


def test_mcq_hint_with_randomization(monkeypatch):
    """Test that hints work correctly with randomized options"""
    
    # Create MCQ card
    card = Flashcard(
        question="Test question?",
        option_a="Option A",
        option_b="Option B (correct)",
        option_c="Option C",
        option_d="Option D",
        correct_answer="b",
        ease=2.5,
        repetitions=0
    )
    
    simulator = LearnSimulator([card])
    
    # Mock random.shuffle for initial display
    shuffle_calls = [0]
    def mock_shuffle(lst):
        shuffle_calls[0] += 1
        if shuffle_calls[0] == 1 and len(lst) == 4:
            # First shuffle: ['a', 'b', 'c', 'd'] - no change
            pass
    
    monkeypatch.setattr(random, 'shuffle', mock_shuffle)
    
    # Mock random.sample for hint (remove wrong options)
    def mock_sample(seq, k):
        # Return first k items for predictable hint behavior
        return list(seq)[:k]
    
    monkeypatch.setattr(random, 'sample', mock_sample)
    
    # Simulate: first 'h' for hint, then '2' for answer
    inputs = [b'h', b'2']
    input_iter = iter(inputs)
    
    monkeypatch.setattr(msvcrt, 'getch', lambda: next(input_iter))
    
    # Call the MCQ practice mode
    result, response_time = simulator._mcq_practice_mode(card, allow_hints=True)
    
    # Verify hint was used and correct answer given
    assert result == "hint_correct"
    assert response_time is not None


if __name__ == "__main__":
    import pytest
    pytest.main([__file__, "-v"])
