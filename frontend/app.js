/* ── State ──────────────────────────────────────────────────── */
const STORAGE_KEY = 'semantique_guesses';
const guesses = new Map(); // word -> {word, score, rank, tier, display}

/* ── DOM refs ───────────────────────────────────────────────── */
const form          = document.getElementById('guess-form');
const input         = document.getElementById('word-input');
const submitBtn     = document.getElementById('submit-btn');
const feedback      = document.getElementById('feedback');
const historyEl     = document.getElementById('history');
const historyHeader = document.getElementById('history-header');
const historyBody   = document.getElementById('history-body');
const guessCount    = document.getElementById('guess-count');
const clearBtn      = document.getElementById('clear-btn');
const noTarget      = document.getElementById('no-target-notice');

/* ── Init ───────────────────────────────────────────────────── */
async function init() {
  loadFromStorage();
  const stats = await fetchStats();
  if (!stats.has_target) {
    noTarget.style.display = 'block';
    input.disabled = true;
    submitBtn.disabled = true;
  }
  if (guesses.size > 0) {
    renderHistory();
  }
}

/* ── API ────────────────────────────────────────────────────── */
async function fetchStats() {
  try {
    const res = await fetch('/api/stats');
    return await res.json();
  } catch {
    return { has_target: false, vocabulary_size: 0 };
  }
}

async function submitGuess(word) {
  submitBtn.disabled = true;
  clearFeedback();

  try {
    const res = await fetch('/api/guess', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ word }),
    });
    const data = await res.json();

    if (data.error === 'not_in_vocabulary') {
      showFeedback(`"${escapeHtml(word)}" n'est pas dans le vocabulaire.`, 'error');
      return;
    }
    if (data.error === 'no_target_word') {
      showFeedback('Aucun mot cible défini. Revenez plus tard.', 'error');
      return;
    }
    if (data.error === 'single_word_only') {
      showFeedback('Entrez un seul mot, sans espaces.', 'error');
      return;
    }
    if (data.error === 'empty_word') {
      return;
    }

    // Already guessed?
    if (guesses.has(data.word)) {
      showFeedback(`Vous avez déjà essayé "${escapeHtml(data.word)}".`, 'info');
      return;
    }

    guesses.set(data.word, data);
    saveToStorage();
    renderHistory();
    input.value = '';

    if (data.rank === 0) {
      showFeedback('🎉 Félicitations ! Vous avez trouvé le mot mystère !', 'success');
    }
  } catch {
    showFeedback('Erreur de connexion. Réessayez.', 'error');
  } finally {
    submitBtn.disabled = false;
    input.focus();
  }
}

/* ── Render ─────────────────────────────────────────────────── */
function renderHistory() {
  if (guesses.size === 0) {
    historyHeader.style.display = 'none';
    historyEl.style.display = 'none';
    return;
  }

  const sorted = [...guesses.values()].sort((a, b) => {
    // Mots trouvés (rank 0) en premier
    if (a.rank === 0) return -1;
    if (b.rank === 0) return 1;
    // Dans le top 1000 : rang croissant (meilleur = plus petit rang)
    if (a.rank !== null && b.rank !== null) return a.rank - b.rank;
    if (a.rank !== null) return -1;
    if (b.rank !== null) return 1;
    // Hors top 1000 : score décroissant
    return b.score - a.score;
  });

  historyBody.innerHTML = '';
  sorted.forEach((g, i) => {
    const barFill = computeBarFill(g);
    const row = document.createElement('tr');
    row.className = `tier-${g.tier}`;
    row.style.setProperty('--bar-pct', `${barFill}%`);
    row.innerHTML = `
      <td>${i + 1}</td>
      <td>${escapeHtml(g.word)}</td>
      <td><div class="bar-cell"></div></td>
      <td>${escapeHtml(g.display)}</td>
    `;
    historyBody.appendChild(row);
  });

  guessCount.textContent = `${guesses.size} essai${guesses.size > 1 ? 's' : ''}`;
  historyHeader.style.display = 'flex';
  historyEl.style.display = 'table';
}

function computeBarFill(g) {
  if (g.rank === 0) return 100;
  if (g.rank !== null) {
    // rank 1 → ~99%, rank 1000 → ~10%
    return Math.max(10, Math.round(100 - (g.rank / 1000) * 90));
  }
  // Hors top 1000 : toujours en dessous du minimum top 1000 (10%)
  return Math.min(9, Math.max(1, Math.round(g.score / 10)));
}

/* ── Feedback ───────────────────────────────────────────────── */
function showFeedback(msg, type) {
  feedback.textContent = msg;
  feedback.className = type;
}

function clearFeedback() {
  feedback.textContent = '';
  feedback.className = '';
}

/* ── Persistence ────────────────────────────────────────────── */
function saveToStorage() {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify([...guesses.entries()]));
  } catch { /* quota exceeded — ignore */ }
}

function loadFromStorage() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return;
    const entries = JSON.parse(raw);
    for (const [word, data] of entries) {
      guesses.set(word, data);
    }
  } catch {
    localStorage.removeItem(STORAGE_KEY);
  }
}

/* ── Utils ──────────────────────────────────────────────────── */
function escapeHtml(str) {
  return String(str)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

/* ── Events ─────────────────────────────────────────────────── */
form.addEventListener('submit', (e) => {
  e.preventDefault();
  const word = input.value.trim().toLowerCase();
  if (word) submitGuess(word);
});

clearBtn.addEventListener('click', () => {
  guesses.clear();
  localStorage.removeItem(STORAGE_KEY);
  clearFeedback();
  renderHistory();
  input.focus();
});

/* ── Bootstrap ──────────────────────────────────────────────── */
init();
