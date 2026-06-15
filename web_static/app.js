const deckList = document.querySelector("#deck-list");
const deckCount = document.querySelector("#deck-count");
const refreshDecks = document.querySelector("#refresh-decks");
const shuffleToggle = document.querySelector("#shuffle-toggle");
const emptyState = document.querySelector("#empty-state");
const studyView = document.querySelector("#study-view");
const sessionLabel = document.querySelector("#session-label");
const sessionTitle = document.querySelector("#session-title");
const newSet = document.querySelector("#new-set");
const progressFill = document.querySelector("#progress-fill");
const progressText = document.querySelector("#progress-text");
const stageBars = document.querySelector("#stage-bars");
const stageBadge = document.querySelector("#stage-badge");
const modeBadge = document.querySelector("#mode-badge");
const questionWrap = document.querySelector("#question-wrap");
const answerWrap = document.querySelector("#answer-wrap");
const optionList = document.querySelector("#option-list");
const typedWrap = document.querySelector("#typed-wrap");
const studyActions = document.querySelector("#study-actions");
const feedback = document.querySelector("#feedback");

let decks = [];
let currentSession = null;
let currentTask = null;
let pendingTask = null;
let selectedDeckName = null;
let multiSelection = new Set();
let answerSubmitting = false;

const stageColors = ["#167c80", "#2d8a4d", "#b9841f", "#c75f4a", "#6d5fa8"];

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

function mediaImage(url, className = "card-media") {
  if (!url) return "";
  return `
    <figure class="${className}">
      <img src="${escapeHtml(url)}" alt="">
    </figure>
  `;
}

async function api(path, options = {}) {
  const response = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  const payload = await response.json();
  if (!response.ok) {
    throw new Error(payload.error || "Request failed");
  }
  return payload;
}

async function loadDecks() {
  deckList.innerHTML = `<div class="deck-card"><p class="deck-subtitle">Loading</p></div>`;
  try {
    const payload = await api("/api/decks");
    decks = payload.decks || [];
    deckCount.textContent = `${decks.length} deck${decks.length === 1 ? "" : "s"}`;
    renderDecks();
  } catch (error) {
    deckList.innerHTML = `<div class="deck-card"><p class="deck-subtitle">${escapeHtml(error.message)}</p></div>`;
  }
}

function renderDecks() {
  if (!decks.length) {
    deckList.innerHTML = `<div class="deck-card"><p class="deck-subtitle">No CSV templates or decks found.</p></div>`;
    return;
  }

  deckList.innerHTML = decks.map((deck) => deckCard(deck)).join("");
  deckList.querySelectorAll("[data-start]").forEach((button) => {
    button.addEventListener("click", () => startSession(button.dataset.start));
  });
}

function deckCard(deck) {
  const summary = deck.summary;
  const count = summary ? summary.cardCount : 0;
  const ease = summary ? summary.averageEase : "-";
  const reps = summary ? summary.averageRepetitions : "-";
  const sample = summary ? summary.sample : "New deck";
  const selected = deck.name === selectedDeckName ? " selected" : "";
  const action = deck.initialized ? "Study" : "Create deck";

  return `
    <article class="deck-card${selected}">
      <div class="deck-card-head">
        <div>
          <h3 class="deck-title">${escapeHtml(deck.name)}</h3>
          <p class="deck-subtitle">${escapeHtml(sample)}</p>
        </div>
        <span class="deck-pill">${escapeHtml(deck.format)}</span>
      </div>
      <div class="deck-stats">
        <div class="stat-box"><strong>${count}</strong><span>cards</span></div>
        <div class="stat-box"><strong>${ease}</strong><span>ease</span></div>
        <div class="stat-box"><strong>${reps}</strong><span>reps</span></div>
      </div>
      <button class="primary-button" type="button" data-start="${escapeHtml(deck.name)}">${action}</button>
    </article>
  `;
}

async function startSession(deckName) {
  selectedDeckName = deckName;
  renderDecks();
  clearFeedback();
  setStudyBusy(true);

  try {
    currentSession = await api("/api/sessions", {
      method: "POST",
      body: JSON.stringify({
        deckName,
        shuffleQuestions: shuffleToggle.checked,
      }),
    });
    currentTask = currentSession.task;
    pendingTask = null;
    renderSession(currentSession);
    renderTask(currentTask);
    await loadDecks();
  } catch (error) {
    showInlineError(error.message);
  } finally {
    setStudyBusy(false);
  }
}

function setStudyBusy(isBusy) {
  studyView.classList.toggle("busy", isBusy);
}

function renderSession(state) {
  emptyState.classList.add("hidden");
  studyView.classList.remove("hidden");
  sessionLabel.textContent = "Current deck";
  sessionTitle.textContent = state.deckName;
  renderProgress(state.progress);
}

function renderProgress(progress) {
  const percent = progress?.percent ?? 0;
  progressFill.style.width = `${percent}%`;
  progressText.textContent = `${progress?.position ?? 0}/${progress?.total ?? 0}`;
  renderStageBars(progress?.stageCounts || {});
}

function renderStageBars(counts) {
  stageBars.innerHTML = [1, 2, 3, 4, 5].map((stage, index) => {
    const item = counts[String(stage)] || { count: 0, percent: 0 };
    return `
      <div class="stage-bar">
        <div class="stage-bar-track">
          <div class="stage-bar-fill" style="width:${item.percent}%;background:${stageColors[index]}"></div>
        </div>
        <span>S${stage} ${item.count}</span>
      </div>
    `;
  }).join("");
}

function renderTask(task) {
  clearFeedback();
  clearStudySurface();

  if (!task) {
    renderComplete();
    return;
  }

  currentTask = task;
  multiSelection = new Set();
  stageBadge.textContent = `Stage ${task.stage}`;
  modeBadge.textContent = modeLabel(task);

  questionWrap.innerHTML = `
    <span class="prompt-label">${promptLabel(task)}</span>
    <div class="prompt-text">${escapeHtml(task.prompt)}</div>
    ${mediaImage(task.media?.question)}
    ${task.formula ? `<div class="formula-text">${escapeHtml(task.formula)}</div>` : ""}
  `;

  if (task.mode === "review") {
    renderReviewTask(task);
  } else if (task.mode === "choice") {
    renderChoiceTask(task);
  } else {
    renderTypedTask(task);
  }
}

function clearStudySurface() {
  questionWrap.innerHTML = "";
  answerWrap.innerHTML = "";
  optionList.innerHTML = "";
  typedWrap.innerHTML = "";
  studyActions.innerHTML = "";
}

function clearFeedback() {
  feedback.className = "feedback hidden";
  feedback.innerHTML = "";
}

function modeLabel(task) {
  if (task.mode === "review") return "Review";
  if (task.mode === "typed") return "Typed";
  if (task.multi) return "Multiple answer";
  return "Choice";
}

function promptLabel(task) {
  const labels = {
    review: "Prompt",
    mcq: "Question",
    definition_to_term: "Definition",
    term_to_definition: "Term",
  };
  return labels[task.direction] || labels[task.mode] || "Prompt";
}

function renderReviewTask(task) {
  answerWrap.innerHTML = `
    <div class="answer-box hidden" id="revealed-answer">
      <div>${escapeHtml(task.answer)}</div>
      ${mediaImage(task.media?.answer)}
    </div>
  `;
  studyActions.innerHTML = `
    <button class="secondary-button" type="button" id="show-answer">Show answer</button>
    <button class="primary-button hidden" type="button" id="remembered">Remembered</button>
    <button class="danger-button hidden" type="button" id="missed">Needs review</button>
  `;
  document.querySelector("#show-answer").addEventListener("click", revealReviewAnswer);
  document.querySelector("#remembered").addEventListener("click", () => submitAnswer({ remembered: true }));
  document.querySelector("#missed").addEventListener("click", () => submitAnswer({ remembered: false }));
}

function revealReviewAnswer() {
  const revealedAnswer = document.querySelector("#revealed-answer");
  const showAnswer = document.querySelector("#show-answer");
  const remembered = document.querySelector("#remembered");
  const missed = document.querySelector("#missed");

  if (!revealedAnswer || !showAnswer || !remembered || !missed) return;
  revealedAnswer.classList.remove("hidden");
  showAnswer.classList.add("hidden");
  remembered.classList.remove("hidden");
  missed.classList.remove("hidden");
}

function renderChoiceTask(task) {
  optionList.innerHTML = task.options.map((option) => `
    <button class="option-button" type="button" data-option="${escapeHtml(option.id)}">
      <span class="option-label">${escapeHtml(option.label)}</span>
      ${mediaImage(option.image, "option-media")}
    </button>
  `).join("");

  optionList.querySelectorAll("[data-option]").forEach((button) => {
    button.addEventListener("click", () => {
      if (task.multi) {
        toggleMultiOption(button);
      } else {
        submitAnswer({ selected: [button.dataset.option] });
      }
    });
  });

  const hintButton = task.allowHint
    ? `<button class="secondary-button" type="button" id="hint-button">Hint</button>`
    : "";
  const submitButton = task.multi
    ? `<button class="primary-button" type="button" id="submit-multi">Submit</button>`
    : "";
  studyActions.innerHTML = `${hintButton}${submitButton}`;

  const hint = document.querySelector("#hint-button");
  if (hint) hint.addEventListener("click", requestHint);

  const submit = document.querySelector("#submit-multi");
  if (submit) {
    submit.addEventListener("click", () => {
      if (multiSelection.size) {
        submitAnswer({ selected: [...multiSelection] });
      }
    });
  }
}

function toggleMultiOption(button) {
  const optionId = button.dataset.option;
  if (multiSelection.has(optionId)) {
    multiSelection.delete(optionId);
    button.classList.remove("selected");
  } else {
    multiSelection.add(optionId);
    button.classList.add("selected");
  }
}

function renderTypedTask(task) {
  typedWrap.innerHTML = `
    <input id="typed-answer" class="typed-input" autocomplete="off" placeholder="Type answer">
  `;
  studyActions.innerHTML = `<button class="primary-button" type="button" id="submit-typed">Submit</button>`;
  const input = document.querySelector("#typed-answer");
  document.querySelector("#submit-typed").addEventListener("click", () => {
    submitAnswer({ answer: input.value });
  });
  input.addEventListener("keydown", (event) => {
    if (event.key === "Enter") submitTypedAnswer();
  });
  input.focus();
}

function submitTypedAnswer() {
  const input = document.querySelector("#typed-answer");
  if (input) submitAnswer({ answer: input.value });
}

async function requestHint() {
  if (!currentSession?.id) return;
  try {
    const payload = await api(`/api/sessions/${currentSession.id}/hint`, {
      method: "POST",
      body: JSON.stringify({}),
    });
    currentTask = payload.task;
    renderTask(currentTask);
  } catch (error) {
    showInlineError(error.message);
  }
}

async function submitAnswer(payload) {
  if (!currentSession?.id) return;
  if (answerSubmitting) return;
  answerSubmitting = true;
  disableStudyActions(true);
  try {
    const result = await api(`/api/sessions/${currentSession.id}/answer`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
    currentSession = result.state;
    pendingTask = result.state.task;
    renderProgress(result.state.progress);
    renderAnsweredState();
    renderFeedback(result.feedback, result.complete);
    await loadDecks();
  } catch (error) {
    showInlineError(error.message);
  } finally {
    answerSubmitting = false;
    disableStudyActions(false);
  }
}

function renderAnsweredState() {
  answerWrap.innerHTML = "";
  optionList.innerHTML = "";
  typedWrap.innerHTML = "";
  studyActions.innerHTML = "";
}

function disableStudyActions(disabled) {
  [...studyActions.querySelectorAll("button"), ...optionList.querySelectorAll("button")].forEach((button) => {
    button.disabled = disabled;
  });
}

function renderFeedback(data, complete) {
  if (!data) return;
  const status = data.correct ? "Correct" : "Needs review";
  feedback.className = `feedback ${data.correct ? "correct" : "incorrect"}`;
  feedback.innerHTML = `
    <h3>${status}</h3>
    <p class="feedback-detail">Next interval: ${data.interval} day${data.interval === 1 ? "" : "s"} · Ease: ${data.ease}</p>
    <p><strong>Answer:</strong> ${escapeHtml(data.answer)}</p>
    ${mediaImage(data.media?.answer)}
    ${data.explanation ? `<p><strong>Explanation:</strong> ${escapeHtml(data.explanation)}</p>` : ""}
    ${mediaImage(data.media?.explanation)}
    ${data.similarity !== null && data.similarity !== undefined ? `<p class="feedback-detail">Similarity: ${Math.round(data.similarity * 100)}%</p>` : ""}
    <div class="study-actions">
      <button class="primary-button" type="button" id="continue-button">${complete ? "Finish" : "Continue"}</button>
    </div>
  `;
  document.querySelector("#continue-button").addEventListener("click", () => {
    continueFromFeedback(complete);
  });
}

function continueFromFeedback(complete) {
  if (complete) {
    renderComplete();
  } else {
    clearFeedback();
    renderTask(pendingTask);
  }
}

function renderComplete() {
  currentTask = null;
  pendingTask = null;
  clearStudySurface();
  clearFeedback();
  stageBadge.textContent = "Done";
  modeBadge.textContent = "Saved";
  questionWrap.innerHTML = `
    <span class="prompt-label">Session</span>
    <div class="prompt-text">Set complete</div>
  `;
  answerWrap.innerHTML = `
    <div class="answer-box">
      ${currentSession.progress.correct} correct · ${currentSession.progress.incorrect} needs review · ${currentSession.progress.hints} hints
    </div>
  `;
  studyActions.innerHTML = `<button class="primary-button" type="button" id="restart-button">Study another set</button>`;
  document.querySelector("#restart-button").addEventListener("click", () => {
    if (selectedDeckName) startSession(selectedDeckName);
  });
}

function keyboardTargetIsTextInput(event) {
  const target = event.target;
  if (!target) return false;
  const tagName = target.tagName;
  return (
    target.isContentEditable ||
    tagName === "INPUT" ||
    tagName === "TEXTAREA" ||
    tagName === "SELECT"
  );
}

function feedbackIsVisible() {
  return !feedback.classList.contains("hidden");
}

function handleStudyKeydown(event) {
  if (event.repeat || !currentSession) return;

  if (keyboardTargetIsTextInput(event)) {
    return;
  }

  const key = event.key.toLowerCase();

  if (feedbackIsVisible()) {
    if (key === "enter" || key === " ") {
      event.preventDefault();
      const complete = currentSession.complete || !pendingTask;
      continueFromFeedback(complete);
    }
    return;
  }

  if (!currentTask) {
    if ((key === "enter" || key === " ") && selectedDeckName) {
      event.preventDefault();
      startSession(selectedDeckName);
    }
    return;
  }

  if (currentTask.mode === "review") {
    const showAnswer = document.querySelector("#show-answer");
    const answerIsHidden = showAnswer && !showAnswer.classList.contains("hidden");
    if ((key === "enter" || key === " ") && answerIsHidden) {
      event.preventDefault();
      revealReviewAnswer();
      return;
    }
    if (!answerIsHidden && (key === " " || key === "enter" || key === "1" || key === "y")) {
      event.preventDefault();
      submitAnswer({ remembered: true });
      return;
    }
    if (!answerIsHidden && (key === "2" || key === "n")) {
      event.preventDefault();
      submitAnswer({ remembered: false });
    }
    return;
  }

  if (currentTask.mode === "choice") {
    if (key === "h" && currentTask.allowHint) {
      event.preventDefault();
      requestHint();
      return;
    }

    const optionNumber = Number.parseInt(key, 10);
    const optionButtons = [...optionList.querySelectorAll("[data-option]")];
    if (Number.isInteger(optionNumber) && optionNumber >= 1 && optionNumber <= optionButtons.length) {
      event.preventDefault();
      optionButtons[optionNumber - 1].click();
      return;
    }

    if (currentTask.multi && key === "enter" && multiSelection.size) {
      event.preventDefault();
      submitAnswer({ selected: [...multiSelection] });
    }
  }
}

function showInlineError(message) {
  emptyState.classList.add("hidden");
  studyView.classList.remove("hidden");
  sessionLabel.textContent = "Error";
  sessionTitle.textContent = "Could not continue";
  clearStudySurface();
  feedback.className = "feedback incorrect";
  feedback.innerHTML = `<h3>${escapeHtml(message)}</h3>`;
}

refreshDecks.addEventListener("click", loadDecks);
newSet.addEventListener("click", () => {
  if (selectedDeckName) startSession(selectedDeckName);
});
document.addEventListener("keydown", handleStudyKeydown);

loadDecks();
