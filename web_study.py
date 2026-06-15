import difflib
import random
import secrets
import shutil
import time
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import quote

from deck_manager import detect_deck_format
from flashcard import Flashcard
from learn_simulator import LearnSimulator


ROOT_DIR = Path(__file__).resolve().parent
TEMPLATE_DIR = ROOT_DIR / "vocabulary_template"
DECK_DIR = ROOT_DIR / "practice_decks"


def _media_url(reference):
    value = str(reference or "").strip()
    if not value:
        return None

    if value.startswith(("http://", "https://", "data:image/")):
        return value
    if value.startswith(("/media/", "/static/")):
        return value

    candidate = Path(value)
    if candidate.is_absolute():
        try:
            relative_path = candidate.resolve().relative_to(ROOT_DIR)
        except ValueError:
            return None
    else:
        relative_path = Path(value.replace("\\", "/"))

    if ".." in relative_path.parts:
        return None

    return f"/media/{quote(relative_path.as_posix(), safe='/')}"


def _card_media(card):
    media = {
        "question": _media_url(getattr(card, "question_image", None)),
        "answer": _media_url(getattr(card, "answer_image", None)),
        "explanation": _media_url(getattr(card, "explanation_image", None)),
    }
    return {key: value for key, value in media.items() if value}


def ensure_app_dirs():
    TEMPLATE_DIR.mkdir(exist_ok=True)
    DECK_DIR.mkdir(exist_ok=True)


def _safe_deck_name(name):
    deck_name = Path(str(name)).stem
    if not deck_name or deck_name != str(name).replace(".csv", ""):
        raise ValueError("Invalid deck name")
    return deck_name


def _stage_for(card):
    if card.repetitions == 0 or card.ease < 2.0:
        return 1
    if card.ease < 3.0:
        return 2
    if card.ease < 4.0:
        return 3
    if card.ease < 5.0:
        return 4
    return 5


def _stage_counts(cards):
    counts = {stage: 0 for stage in range(1, 6)}
    for card in cards:
        counts[_stage_for(card)] += 1
    total = len(cards) or 1
    return {
        str(stage): {
            "count": count,
            "percent": round((count / total) * 100, 1),
        }
        for stage, count in counts.items()
    }


def _card_label(card):
    return card.question if card.card_type == "mcq" else card.term


def _deck_summary(deck_path):
    try:
        sim = LearnSimulator.load_deck(str(deck_path))
    except (FileNotFoundError, KeyError, ValueError):
        return {
            "cardCount": 0,
            "averageEase": 0,
            "averageRepetitions": 0,
            "stageCounts": _stage_counts([]),
            "sample": "Unreadable deck",
        }

    cards = sim.cards
    if not cards:
        return {
            "cardCount": 0,
            "averageEase": 0,
            "averageRepetitions": 0,
            "stageCounts": _stage_counts([]),
            "sample": "Empty deck",
        }

    return {
        "cardCount": len(cards),
        "averageEase": round(sum(card.ease for card in cards) / len(cards), 2),
        "averageRepetitions": round(
            sum(card.repetitions for card in cards) / len(cards), 1
        ),
        "stageCounts": _stage_counts(cards),
        "sample": _card_label(cards[0]) or "Untitled card",
    }


def list_decks():
    ensure_app_dirs()
    templates = {path.stem: path for path in sorted(TEMPLATE_DIR.glob("*.csv"))}
    deck_paths = {path.stem: path for path in sorted(DECK_DIR.glob("*.csv"))}

    deck_names = sorted(set(templates) | set(deck_paths))
    decks = []
    for name in deck_names:
        template_path = templates.get(name)
        deck_path = deck_paths.get(name)
        active_path = deck_path or template_path
        deck_format = detect_deck_format(str(active_path)) if active_path else "unknown"

        summary = _deck_summary(deck_path) if deck_path else None
        decks.append({
            "name": name,
            "format": deck_format,
            "hasTemplate": template_path is not None,
            "initialized": deck_path is not None,
            "summary": summary,
        })

    return decks


def initialize_deck(deck_name):
    ensure_app_dirs()
    safe_name = _safe_deck_name(deck_name)
    deck_path = DECK_DIR / f"{safe_name}.csv"
    template_path = TEMPLATE_DIR / f"{safe_name}.csv"

    if deck_path.exists():
        return deck_path
    if not template_path.exists():
        raise FileNotFoundError(f"No template or deck found for '{safe_name}'")

    shutil.copy2(template_path, deck_path)
    return deck_path


def _wrong_vocab_options(cards, correct_item, attr, count=4):
    items = [
        getattr(card, attr)
        for card in cards
        if getattr(card, attr, None) and getattr(card, attr) != correct_item
    ]
    unique_items = list(dict.fromkeys(items))
    if len(unique_items) >= count:
        return random.sample(unique_items, count)

    options = unique_items[:]
    while len(options) < count:
        options.append(f"[Option {len(options) + 1}]")
    return options


def _choice_options(correct_labels, wrong_labels):
    options = []
    correct_ids = set()
    correct_labels = list(correct_labels)

    for index, label in enumerate(wrong_labels):
        options.append({"id": f"wrong_{index}", "label": label})

    for index, label in enumerate(correct_labels):
        option_id = f"correct_{index}"
        options.append({"id": option_id, "label": label})
        correct_ids.add(option_id)

    random.shuffle(options)
    return options, correct_ids


def _similarity(left, right):
    return difflib.SequenceMatcher(
        None,
        str(left or "").strip().lower(),
        str(right or "").strip().lower(),
    ).ratio()


@dataclass
class StudySession:
    deck_name: str
    deck_path: Path
    sim: LearnSimulator
    shuffle_questions: bool = False
    id: str = field(default_factory=lambda: secrets.token_urlsafe(12))
    queue: list = field(default_factory=list)
    position: int = 0
    correct_count: int = 0
    incorrect_count: int = 0
    hint_count: int = 0
    current_task: dict | None = None

    @classmethod
    def create(cls, deck_name, shuffle_questions=False):
        deck_path = initialize_deck(deck_name)
        sim = LearnSimulator.load_deck(str(deck_path))
        session = cls(
            deck_name=Path(deck_path).stem,
            deck_path=deck_path,
            sim=sim,
            shuffle_questions=shuffle_questions,
        )
        session._build_queue()
        return session

    def _build_queue(self):
        all_cards = sorted(self.sim.cards, key=lambda card: card.repetitions)
        if not all_cards:
            self.queue = []
            return

        if any(_stage_for(card) == 1 for card in all_cards):
            current_set, _new_cards, _next_index, _carry = (
                LearnSimulator._build_initial_review_set(all_cards)
            )
            self.queue = current_set
        else:
            current_set, _hardest = self.sim._build_randomized_review_set(set())
            self.queue = current_set

        if self.shuffle_questions:
            random.shuffle(self.queue)

    def _card_index(self, card):
        for index, candidate in enumerate(self.sim.cards):
            if candidate is card:
                return index
        return -1

    @property
    def complete(self):
        return self.position >= len(self.queue)

    def progress(self):
        total = len(self.queue)
        return {
            "position": min(self.position, total),
            "total": total,
            "percent": round((min(self.position, total) / total) * 100, 1)
            if total else 100,
            "correct": self.correct_count,
            "incorrect": self.incorrect_count,
            "hints": self.hint_count,
            "stageCounts": _stage_counts(self.sim.cards),
        }

    def public_state(self):
        return {
            "id": self.id,
            "deckName": self.deck_name,
            "complete": self.complete,
            "progress": self.progress(),
            "task": self.next_task(),
        }

    def next_task(self):
        if self.complete:
            self.current_task = None
            return None

        if self.current_task is None:
            self.current_task = self._make_task(self.queue[self.position])
        return self._public_task(self.current_task)

    def _make_task(self, card):
        stage = _stage_for(card)
        base = {
            "id": secrets.token_urlsafe(8),
            "cardIndex": self._card_index(card),
            "cardType": card.card_type,
            "stage": stage,
            "startedAt": time.time(),
            "usedHint": False,
            "allowHint": stage in (2, 3),
            "formula": card.formula if getattr(card, "formula", None) else None,
            "explanation": card.explanation if getattr(card, "explanation", None) else "",
            "media": _card_media(card),
        }

        if stage == 1:
            if card.card_type == "mcq":
                front = card.question
                back = card.get_answer_text()
            else:
                front = card.term
                back = card.definition
            return {
                **base,
                "mode": "review",
                "direction": "review",
                "prompt": front,
                "answer": back,
            }

        if card.card_type == "mcq":
            options = card.get_all_options()
            correct_ids = card.get_correct_answers_set()
            letters = card.get_available_option_letters()
            shuffled = letters if card.question_kind == "tf" else random.sample(letters, len(letters))
            option_list = [
                {
                    "id": letter,
                    "label": options[letter],
                    "image": _media_url(card.get_option_images().get(letter)),
                }
                for letter in shuffled
            ]
            return {
                **base,
                "mode": "choice",
                "direction": "mcq",
                "prompt": card.question,
                "multi": card.has_multiple_correct_answers(),
                "options": option_list,
                "visibleOptionIds": [option["id"] for option in option_list],
                "correctIds": correct_ids,
                "answer": card.get_answer_text(),
            }

        if stage == 2:
            wrong_options = _wrong_vocab_options(self.sim.cards, card.term, "term")
            options, correct_ids = _choice_options([card.term], wrong_options)
            return {
                **base,
                "mode": "choice",
                "direction": "definition_to_term",
                "prompt": card.definition,
                "multi": False,
                "options": options,
                "visibleOptionIds": [option["id"] for option in options],
                "correctIds": correct_ids,
                "answer": card.term,
            }

        if stage == 3:
            wrong_options = _wrong_vocab_options(
                self.sim.cards, card.definition, "definition"
            )
            options, correct_ids = _choice_options([card.definition], wrong_options)
            return {
                **base,
                "mode": "choice",
                "direction": "term_to_definition",
                "prompt": card.term,
                "multi": False,
                "options": options,
                "visibleOptionIds": [option["id"] for option in options],
                "correctIds": correct_ids,
                "answer": card.definition,
            }

        if stage == 4:
            return {
                **base,
                "mode": "typed",
                "direction": "term_to_definition",
                "prompt": card.term,
                "answer": card.definition,
            }

        return {
            **base,
            "mode": "typed",
            "direction": "definition_to_term",
            "prompt": card.definition,
            "answer": card.term,
        }

    def _public_task(self, task):
        public = {
            key: value
            for key, value in task.items()
            if key not in {"correctIds", "startedAt"}
        }
        if task.get("mode") == "choice":
            visible = set(task["visibleOptionIds"])
            public["options"] = [
                option for option in task["options"] if option["id"] in visible
            ]
        return public

    def hint(self):
        task = self.current_task
        if not task or task.get("mode") != "choice" or not task.get("allowHint"):
            return self.next_task()

        visible = set(task["visibleOptionIds"])
        correct = set(task["correctIds"])
        wrong_visible = [option_id for option_id in visible if option_id not in correct]
        if wrong_visible:
            remove_count = min(max(1, len(wrong_visible) // 2), len(wrong_visible))
            for option_id in random.sample(wrong_visible, remove_count):
                visible.remove(option_id)
            task["visibleOptionIds"] = [
                option["id"] for option in task["options"] if option["id"] in visible
            ]
        task["usedHint"] = True
        return self._public_task(task)

    def submit_answer(self, payload):
        if self.complete:
            return {
                "complete": True,
                "feedback": None,
                "state": self.public_state(),
            }

        task = self.current_task or self._make_task(self.queue[self.position])
        self.current_task = task
        card = self.queue[self.position]
        response_time = max(0.0, time.time() - task["startedAt"])
        used_hint = bool(task.get("usedHint") or payload.get("usedHint"))

        quality, correct, score, similarity = self._score_answer(task, payload)
        card.review(quality, stage=task["stage"], response_time=response_time)

        if correct:
            self.correct_count += 1
        else:
            self.incorrect_count += 1
        if used_hint:
            self.hint_count += 1

        self.sim.save_deck(str(self.deck_path))
        self.position += 1
        self.current_task = None
        next_task = self.next_task()

        return {
            "complete": self.complete,
            "feedback": {
                "correct": correct,
                "score": score,
                "similarity": similarity,
                "quality": quality,
                "usedHint": used_hint,
                "answer": task.get("answer"),
                "explanation": task.get("explanation") or "",
                "media": {
                    key: value
                    for key, value in task.get("media", {}).items()
                    if key in {"answer", "explanation"}
                },
                "ease": round(card.ease, 2),
                "interval": card.interval,
            },
            "state": {
                "id": self.id,
                "deckName": self.deck_name,
                "complete": self.complete,
                "progress": self.progress(),
                "task": next_task,
            },
        }

    def _score_answer(self, task, payload):
        mode = task["mode"]
        if mode == "review":
            remembered = bool(payload.get("remembered"))
            return (5 if remembered else 1), remembered, 1.0 if remembered else 0.0, None

        if mode == "choice":
            selected = payload.get("selected", [])
            if isinstance(selected, str):
                selected = [selected]
            selected_set = set(selected)
            correct_set = set(task["correctIds"])

            if task.get("multi"):
                total_correct = len(correct_set) or 1
                correctly_selected = len(correct_set.intersection(selected_set))
                incorrectly_selected = len(selected_set - correct_set)
                score = max(
                    0.0,
                    (correctly_selected / total_correct) - (incorrectly_selected * 0.25),
                )
                quality = 1 + (score * 4)
                return quality, score >= 0.5, round(score, 2), None

            correct = selected_set == correct_set
            if correct and task.get("usedHint"):
                return 3, True, 1.0, None
            return (5 if correct else 1), correct, 1.0 if correct else 0.0, None

        typed_answer = payload.get("answer", "")
        similarity = _similarity(typed_answer, task.get("answer"))
        if similarity > 0.7:
            return 5, True, 1.0, round(similarity, 2)
        if similarity > 0.3:
            return 3, True, 0.5, round(similarity, 2)
        return 1, False, 0.0, round(similarity, 2)
