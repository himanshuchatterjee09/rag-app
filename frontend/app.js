const API_BASE = window.location.origin;

const messagesEl = document.getElementById('messages');
const inputEl = document.getElementById('questionInput');
const sendBtn = document.getElementById('sendBtn');
const charCount = document.getElementById('charCount');
const streamToggle = document.getElementById('streamToggle');
const clearBtn = document.getElementById('clearBtn');

// Auto-resize textarea
inputEl.addEventListener('input', () => {
  inputEl.style.height = 'auto';
  inputEl.style.height = Math.min(inputEl.scrollHeight, 160) + 'px';
  charCount.textContent = `${inputEl.value.length} / 2000`;
});

// Submit on Enter (Shift+Enter = newline)
inputEl.addEventListener('keydown', (e) => {
  if (e.key === 'Enter' && !e.shiftKey) {
    e.preventDefault();
    handleSend();
  }
});

sendBtn.addEventListener('click', handleSend);
clearBtn.addEventListener('click', () => {
  messagesEl.innerHTML = '';
  showWelcome();
});

function showWelcome() {
  messagesEl.innerHTML = `
    <div class="welcome">
      <div class="welcome-icon">
        <svg width="40" height="40" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
          <path d="M12 2L2 7L12 12L22 7L12 2Z" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>
          <path d="M2 17L12 22L22 17" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>
          <path d="M2 12L12 17L22 12" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>
        </svg>
      </div>
      <h2>Ask anything about your documents</h2>
      <p>I'll search through your knowledge base and answer using only what's in your documents.</p>
      <div class="suggestions">
        <button class="suggestion" onclick="fillQuestion('What are the main topics covered in the documents?')">What are the main topics covered?</button>
        <button class="suggestion" onclick="fillQuestion('Summarize the key points from the documents.')">Summarize key points</button>
        <button class="suggestion" onclick="fillQuestion('What are the most important findings?')">Most important findings</button>
      </div>
    </div>`;
}

function fillQuestion(q) {
  inputEl.value = q;
  inputEl.dispatchEvent(new Event('input'));
  inputEl.focus();
}

function removeWelcome() {
  const welcome = messagesEl.querySelector('.welcome');
  if (welcome) welcome.remove();
}

function appendMessage(role, content, sources = []) {
  const div = document.createElement('div');
  div.className = `message ${role}`;

  const label = role === 'user' ? 'You' : 'Assistant';
  const avatarLetter = role === 'user' ? 'U' : '✦';

  div.innerHTML = `
    <div class="message-meta">
      <div class="avatar ${role}">${avatarLetter}</div>
      <span>${label}</span>
    </div>
    <div class="message-bubble" id="bubble-${Date.now()}"></div>
    ${sources.length ? `
      <div class="sources-bar">
        <span style="font-size:11px;color:var(--text-muted)">Sources:</span>
        ${sources.map((s, i) => `
          <span class="source-chip" onclick='showSources(${JSON.stringify(sources)})'>[${i + 1}] ${s.title || 'Document'}</span>
        `).join('')}
        <button class="sources-btn" onclick='showSources(${JSON.stringify(sources)})'>View all</button>
      </div>` : ''}
  `;

  messagesEl.appendChild(div);
  messagesEl.scrollTop = messagesEl.scrollHeight;
  return div.querySelector('.message-bubble');
}

function addTypingIndicator() {
  const div = document.createElement('div');
  div.className = 'message bot';
  div.id = 'typing';
  div.innerHTML = `
    <div class="message-meta">
      <div class="avatar bot">✦</div>
      <span>Assistant</span>
    </div>
    <div class="message-bubble">
      <div class="typing-dots"><span></span><span></span><span></span></div>
    </div>`;
  messagesEl.appendChild(div);
  messagesEl.scrollTop = messagesEl.scrollHeight;
}

function removeTypingIndicator() {
  document.getElementById('typing')?.remove();
}

async function handleSend() {
  const question = inputEl.value.trim();
  if (!question || sendBtn.disabled) return;

  removeWelcome();
  inputEl.value = '';
  inputEl.style.height = 'auto';
  charCount.textContent = '0 / 2000';
  sendBtn.disabled = true;

  appendMessage('user', question);
  addTypingIndicator();

  const useStream = streamToggle.checked;

  try {
    if (useStream) {
      await handleStreamResponse(question);
    } else {
      await handleNormalResponse(question);
    }
  } catch (err) {
    removeTypingIndicator();
    const bubble = appendMessage('bot', '');
    bubble.textContent = `Error: ${err.message || 'Something went wrong. Please try again.'}`;
    bubble.style.color = 'var(--error)';
  } finally {
    sendBtn.disabled = false;
    inputEl.focus();
  }
}

async function handleNormalResponse(question) {
  const res = await fetch(`${API_BASE}/api/query`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ question, top_k: 5, stream: false }),
  });

  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || `HTTP ${res.status}`);
  }

  const data = await res.json();
  removeTypingIndicator();
  const bubble = appendMessage('bot', data.answer, data.sources);
  bubble.textContent = data.answer;
}

async function handleStreamResponse(question) {
  const res = await fetch(`${API_BASE}/api/query`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ question, top_k: 5, stream: true }),
  });

  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || `HTTP ${res.status}`);
  }

  removeTypingIndicator();
  const bubble = appendMessage('bot', '');
  let fullText = '';

  const reader = res.body.getReader();
  const decoder = new TextDecoder();

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;

    const chunk = decoder.decode(value, { stream: true });
    for (const line of chunk.split('\n')) {
      if (!line.startsWith('data: ')) continue;
      const payload = line.slice(6);
      if (payload === '[DONE]') break;
      fullText += payload;
      bubble.textContent = fullText;
      messagesEl.scrollTop = messagesEl.scrollHeight;
    }
  }
}

// Modal
function showSources(sources) {
  const body = document.getElementById('modalBody');
  body.innerHTML = sources.map((s, i) => `
    <div class="source-item">
      <div class="source-item-header">
        <div class="source-num">${i + 1}</div>
        <span class="source-score">Score: ${(s.score || 0).toFixed(3)}</span>
      </div>
      ${s.title ? `<div class="source-title">${escapeHtml(s.title)}</div>` : ''}
      <div class="source-content">${escapeHtml(s.content.slice(0, 400))}${s.content.length > 400 ? '…' : ''}</div>
      ${s.url ? `<div class="source-url"><a href="${escapeHtml(s.url)}" target="_blank" rel="noopener">${escapeHtml(s.url)}</a></div>` : ''}
    </div>
  `).join('');
  document.getElementById('modalOverlay').classList.add('open');
}

function closeModal() {
  document.getElementById('modalOverlay').classList.remove('open');
}

document.getElementById('modalOverlay').addEventListener('click', (e) => {
  if (e.target === e.currentTarget) closeModal();
});

function escapeHtml(str) {
  return String(str)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}
