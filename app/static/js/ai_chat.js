let currentFile = null;
let currentSessionId = null;

async function sendMessage() {
    const input = document.getElementById('chat-input');
    const btn = document.getElementById('send-btn');
    const profile = document.getElementById('profile_selector').value;
    const emptyState = document.getElementById('empty-state');
    
    const text = input.value.trim();
    if (!text && !currentFile) return;

    input.value = '';
    input.style.height = 'auto';
    btn.disabled = true;
    if (emptyState) emptyState.classList.add('d-none');

    appendMessage('user', text, {
        attachment_name: currentFile ? currentFile.name : null
    });

    const formData = new FormData();
    formData.append('prompt', text);
    formData.append('profile', profile);
    if (currentSessionId) formData.append('session_id', currentSessionId);
    if (currentFile) formData.append('file', currentFile);

    const typingId = appendTypingIndicator();
    scrollToBottom();

    try {
        const response = await fetch(CHAT_CONFIG.sendUrl, {
            method: 'POST',
            headers: {
                'X-CSRFToken': CHAT_CONFIG.csrfToken
            },
            body: formData
        });

        // Previne quebra de conversão em respostas HTML 500
        if (!response.ok) {
            const errText = await response.text();
            console.error("[HTTP ERROR]", response.status, errText);
            throw new Error(`Falha HTTP ${response.status}: O servidor retornou uma página de erro.`);
        }

        const result = await response.json();
        removeTypingIndicator(typingId);

        if (result.success) {
            appendMessage('model', result.text, {
                tokens_used: result.usage ? result.usage.total_tokens : 0
            });
            if (result.session_id) currentSessionId = result.session_id;
        } else {
            appendMessage('model', `Erro no Gateway: ${result.error}`, { is_error: true });
        }
    } catch (error) {
        removeTypingIndicator(typingId);
        console.error("Exceção na requisição:", error);
        appendMessage('model', "Erro crítico de conexão com o servidor. Verifique os logs do Docker ou o Console F12.", { is_error: true });
    } finally {
        btn.disabled = false;
        clearFile();
        scrollToBottom();
    }
}

function appendMessage(role, content, meta = {}) {
    const chatWindow = document.getElementById('chat-window');
    const template = document.createElement('div');
    
    if (role === 'user') {
        template.innerHTML = `
            <div class="d-flex justify-content-end mb-4 animate__animated animate__fadeIn">
                <div class="msg-container shadow-sm bg-primary text-white p-3 rounded-4 rounded-bottom-end-0" style="max-width: 80%;">
                    <div class="msg-content">${escapeHtml(content)}</div>
                    ${meta.attachment_name ? `
                        <div class="mt-2 pt-2 border-top border-white-50 small">
                            <i class="fas fa-paperclip me-1"></i> ${meta.attachment_name}
                        </div>
                    ` : ''}
                </div>
            </div>
        `;
    } else {
        template.innerHTML = `
            <div class="d-flex justify-content-start mb-4 animate__animated animate__fadeIn">
                <div class="me-2 mt-auto">
                    <div class="bg-warning rounded-circle d-flex align-items-center justify-content-center text-dark fw-bold" style="width: 35px; height: 35px;">
                        <i class="fas fa-star"></i>
                    </div>
                </div>
                <div class="d-flex flex-column align-items-start" style="max-width: 85%;">
                    <div class="bg-dark border border-secondary text-light p-3 rounded-4 rounded-top-start-0 shadow-sm w-100">
                        <div class="msg-content model">${formatAiResponse(content)}</div>
                    </div>
                    <div class="mt-1 ms-1 small text-muted" style="font-size: 0.7rem;">
                        ${meta.tokens_used ? `<i class="fas fa-coins me-1"></i>${meta.tokens_used} tokens • ` : ''} Gemini Master
                    </div>
                </div>
            </div>
        `;
    }

    chatWindow.appendChild(template);
    scrollToBottom();
}

function handleFileSelect(event) {
    const file = event.target.files[0];
    if (!file) return;
    currentFile = file;
    document.getElementById('file-name').innerText = file.name;
    document.getElementById('upload-preview').classList.remove('d-none');
}

function clearFile() {
    currentFile = null;
    document.getElementById('file-input').value = '';
    document.getElementById('upload-preview').classList.add('d-none');
}

function scrollToBottom() {
    const chatWindow = document.getElementById('chat-window');
    chatWindow.scrollTop = chatWindow.scrollHeight;
}

function appendTypingIndicator() {
    const id = 'typing-' + Date.now();
    const chatWindow = document.getElementById('chat-window');
    const div = document.createElement('div');
    div.id = id;
    div.className = 'd-flex justify-content-start mb-4 animate__animated animate__fadeIn';
    div.innerHTML = `
        <div class="bg-light p-3 rounded-4 rounded-top-start-0 shadow-sm border">
            <div class="typing-dots">
                <span>.</span><span>.</span><span>.</span>
            </div>
        </div>
    `;
    chatWindow.appendChild(div);
    return id;
}

function removeTypingIndicator(id) {
    const el = document.getElementById(id);
    if (el) el.remove();
}

function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

function formatAiResponse(text) {
    let formatted = escapeHtml(text);
    formatted = formatted.replace(/```([\s\S]*?)```/g, '<pre class="bg-black text-info p-2 rounded mt-2"><code>$1</code></pre>');
    formatted = formatted.replace(/\n/g, '<br>');
    return formatted;
}


// =======================================================
// DELETAR SESSÃO DE TESTE
// =======================================================
async function deleteSession(sessionId) {
    if (!confirm('Deseja excluir permanentemente este teste?')) return;
    
    try {
        const response = await fetch(`${CHAT_CONFIG.deleteUrlBase}${sessionId}`, {
            method: 'POST',
            headers: {
                'X-CSRFToken': CHAT_CONFIG.csrfToken,
                'Content-Type': 'application/json'
            }
        });
        
        if (!response.ok) throw new Error("Erro HTTP " + response.status);
        
        const result = await response.json();
        
        if (result.success) {
            // Recarrega a página para atualizar a lista lateral limpa
            window.location.reload();
        } else {
            alert("Erro ao excluir o teste: " + result.error);
        }
    } catch (error) {
        console.error("Exceção ao tentar excluir:", error);
        alert("Falha de conexão com o servidor ao tentar excluir.");
    }
}