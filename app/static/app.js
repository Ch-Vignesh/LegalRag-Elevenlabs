const state = {
    token: localStorage.getItem("legal_rag_token") || "",
    user: JSON.parse(localStorage.getItem("legal_rag_user") || "null"),
    documents: [],
    voiceRefreshTimer: null,
};

const elements = {
    registerForm: document.getElementById("register-form"),
    loginForm: document.getElementById("login-form"),
    uploadForm: document.getElementById("upload-form"),
    chatForm: document.getElementById("chat-form"),
    workspace: document.getElementById("workspace"),
    logoutButton: document.getElementById("logout-button"),
    welcomeText: document.getElementById("welcome-text"),
    documentList: document.getElementById("document-list"),
    documentSelect: document.getElementById("document-select"),
    uploadStatus: document.getElementById("upload-status"),
    globalStatus: document.getElementById("global-status"),
    chatResult: document.getElementById("chat-result"),
    answerOutput: document.getElementById("answer-output"),
    sourcesOutput: document.getElementById("sources-output"),
    voiceScope: document.getElementById("voice-scope"),
    voiceStatus: document.getElementById("voice-status"),
    voiceWidgetSlot: document.getElementById("voice-widget-slot"),
};

async function apiFetch(path, options = {}) {
    const headers = new Headers(options.headers || {});
    if (state.token) {
        headers.set("Authorization", `Bearer ${state.token}`);
    }

    if (!(options.body instanceof FormData) && !headers.has("Content-Type")) {
        headers.set("Content-Type", "application/json");
    }

    const response = await fetch(path, {
        ...options,
        headers,
    });

    const contentType = response.headers.get("content-type") || "";
    const payload = contentType.includes("application/json")
        ? await response.json()
        : await response.text();

    if (!response.ok) {
        const detail = typeof payload === "string" ? payload : payload.detail || "Request failed.";
        throw new Error(detail);
    }

    return payload;
}

function showBanner(message, isError = false) {
    elements.globalStatus.textContent = message;
    elements.globalStatus.classList.remove("hidden");
    elements.globalStatus.style.color = isError ? "#7a3416" : "#1f5533";
}

function clearBanner() {
    elements.globalStatus.textContent = "";
    elements.globalStatus.classList.add("hidden");
}

function persistSession() {
    if (state.token) {
        localStorage.setItem("legal_rag_token", state.token);
    } else {
        localStorage.removeItem("legal_rag_token");
    }

    if (state.user) {
        localStorage.setItem("legal_rag_user", JSON.stringify(state.user));
    } else {
        localStorage.removeItem("legal_rag_user");
    }
}

function clearVoiceRefreshTimer() {
    if (state.voiceRefreshTimer) {
        window.clearTimeout(state.voiceRefreshTimer);
        state.voiceRefreshTimer = null;
    }
}

function getSelectedDocumentId() {
    const value = elements.documentSelect.value || "";
    return value.trim() || null;
}

function getSelectedDocument() {
    const selectedDocumentId = getSelectedDocumentId();
    return state.documents.find((doc) => doc.id === selectedDocumentId) || null;
}

function syncVoiceScopeLabel() {
    if (!state.token || !state.user) {
        elements.voiceScope.textContent = "Voice scope will appear after you sign in.";
        return;
    }

    if (!state.documents.length) {
        elements.voiceScope.textContent = "Upload at least one indexed document to enable browser voice.";
        return;
    }

    const selectedDocument = getSelectedDocument();
    elements.voiceScope.textContent = selectedDocument
        ? `Voice scope: ${selectedDocument.filename}`
        : `Voice scope: all ${state.documents.length} uploaded documents`;
}

function resetVoiceWidget(message, isError = false) {
    clearVoiceRefreshTimer();
    elements.voiceWidgetSlot.innerHTML = `<div class="voice-placeholder">${message}</div>`;
    elements.voiceStatus.textContent = message;
    elements.voiceStatus.classList.toggle("status-error", isError);
}

function renderVoiceWidget(session) {
    const widget = document.createElement("elevenlabs-convai");
    widget.setAttribute("signed-url", session.signed_url);
    widget.setAttribute("variant", "expanded");
    widget.setAttribute("dynamic-variables", JSON.stringify(session.dynamic_variables));

    elements.voiceWidgetSlot.innerHTML = "";
    elements.voiceWidgetSlot.appendChild(widget);
}

function scheduleVoiceRefresh(expiresAt) {
    clearVoiceRefreshTimer();
    const expiresAtMs = new Date(expiresAt).getTime();
    if (Number.isNaN(expiresAtMs)) {
        return;
    }

    const refreshDelay = Math.max(30000, expiresAtMs - Date.now() - 120000);
    state.voiceRefreshTimer = window.setTimeout(() => {
        refreshVoiceWidget({ silent: true });
    }, refreshDelay);
}

async function refreshVoiceWidget({ silent = false } = {}) {
    syncVoiceScopeLabel();

    if (!state.token || !state.user) {
        resetVoiceWidget("Sign in and upload at least one document to enable the voice assistant.");
        return;
    }

    if (!state.documents.length) {
        resetVoiceWidget("Upload at least one indexed document to start a voice session.");
        return;
    }

    if (!silent) {
        elements.voiceStatus.textContent = "Preparing a fresh voice session...";
        elements.voiceStatus.classList.remove("status-error");
    }

    try {
        const payload = await apiFetch("/api/voice/session", {
            method: "POST",
            body: JSON.stringify({ document_id: getSelectedDocumentId() }),
        });
        renderVoiceWidget(payload);
        elements.voiceStatus.textContent = `Voice assistant ready. Session refreshes automatically before ${new Date(payload.expires_at).toLocaleTimeString()}.`;
        elements.voiceStatus.classList.remove("status-error");
        scheduleVoiceRefresh(payload.expires_at);
    } catch (error) {
        resetVoiceWidget(error.message, true);
    }
}

function renderWorkspace() {
    const authenticated = Boolean(state.token && state.user);
    elements.workspace.classList.toggle("hidden", !authenticated);
    if (!authenticated) {
        elements.documentList.innerHTML = "";
        elements.documentSelect.innerHTML = '<option value="">All my documents</option>';
        elements.chatResult.classList.add("hidden");
        resetVoiceWidget("Sign in and upload at least one document to enable the voice assistant.");
        return;
    }

    elements.welcomeText.textContent = `Welcome, ${state.user.username}`;
    syncVoiceScopeLabel();
}

function renderDocuments() {
    if (!state.documents.length) {
        elements.documentList.innerHTML = "<li class=\"document-item\"><strong>No documents yet</strong><span class=\"document-meta\">Upload a PDF or DOCX to start querying.</span></li>";
        elements.documentSelect.innerHTML = '<option value="">All my documents</option>';
        syncVoiceScopeLabel();
        return;
    }

    elements.documentList.innerHTML = state.documents
        .map((doc) => {
            const timestamp = new Date(doc.upload_timestamp).toLocaleString();
            return `
                <li class="document-item">
                    <strong>${doc.filename}</strong>
                    <span class="document-meta">Uploaded ${timestamp}</span>
                </li>
            `;
        })
        .join("");

    const selectedDocumentId = getSelectedDocumentId();
    elements.documentSelect.innerHTML = [
        '<option value="">All my documents</option>',
        ...state.documents.map((doc) => `<option value="${doc.id}">${doc.filename}</option>`),
    ].join("");
    if (selectedDocumentId) {
        elements.documentSelect.value = selectedDocumentId;
    }
    syncVoiceScopeLabel();
}

async function loadDocuments() {
    if (!state.token) {
        return;
    }

    state.documents = await apiFetch("/api/documents");
    renderDocuments();
}

function setSessionFromAuth(payload) {
    state.token = payload.access_token;
    state.user = payload.user;
    persistSession();
    renderWorkspace();
}

elements.registerForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    clearBanner();

    const formData = new FormData(elements.registerForm);
    const body = Object.fromEntries(formData.entries());

    try {
        const payload = await apiFetch("/auth/register", {
            method: "POST",
            body: JSON.stringify(body),
        });
        setSessionFromAuth(payload);
        await loadDocuments();
        await refreshVoiceWidget({ silent: true });
        showBanner("Account created and authenticated.");
        elements.registerForm.reset();
    } catch (error) {
        showBanner(error.message, true);
    }
});

elements.loginForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    clearBanner();

    const formData = new FormData(elements.loginForm);
    const body = Object.fromEntries(formData.entries());

    try {
        const payload = await apiFetch("/auth/login", {
            method: "POST",
            body: JSON.stringify(body),
        });
        setSessionFromAuth(payload);
        await loadDocuments();
        await refreshVoiceWidget({ silent: true });
        showBanner("Login successful.");
        elements.loginForm.reset();
    } catch (error) {
        showBanner(error.message, true);
    }
});

elements.logoutButton.addEventListener("click", () => {
    state.token = "";
    state.user = null;
    state.documents = [];
    persistSession();
    clearVoiceRefreshTimer();
    renderWorkspace();
    renderDocuments();
    showBanner("Session cleared.");
});

elements.uploadForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    clearBanner();
    elements.uploadStatus.textContent = "Uploading and indexing...";

    const formData = new FormData(elements.uploadForm);

    try {
        const payload = await apiFetch("/api/upload_document", {
            method: "POST",
            body: formData,
        });
        elements.uploadStatus.textContent = `Indexed ${payload.chunk_count} chunks from ${payload.document.filename}.`;
        elements.uploadForm.reset();
        await loadDocuments();
        await refreshVoiceWidget({ silent: true });
    } catch (error) {
        elements.uploadStatus.textContent = error.message;
        showBanner(error.message, true);
    }
});

elements.chatForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    clearBanner();
    elements.chatResult.classList.add("hidden");

    const body = {
        document_id: getSelectedDocumentId(),
        language: document.getElementById("language-input").value.trim() || null,
        query: document.getElementById("query-input").value.trim(),
    };

    try {
        const payload = await apiFetch("/api/chat", {
            method: "POST",
            body: JSON.stringify(body),
        });
        elements.answerOutput.textContent = payload.answer;
        elements.sourcesOutput.innerHTML = payload.sources
            .map(
                (source) => `
                    <article class="source-card">
                        <strong>${source.filename}</strong>
                        <p>Score: ${source.score}</p>
                        <p>${source.excerpt}</p>
                    </article>
                `,
            )
            .join("");
        elements.chatResult.classList.remove("hidden");
    } catch (error) {
        showBanner(error.message, true);
    }
});

elements.documentSelect.addEventListener("change", async () => {
    syncVoiceScopeLabel();
    if (!state.token || !state.documents.length) {
        return;
    }

    await refreshVoiceWidget({ silent: true });
});

async function bootstrap() {
    renderWorkspace();
    renderDocuments();
    if (!state.token) {
        return;
    }

    try {
        await loadDocuments();
        await refreshVoiceWidget({ silent: true });
    } catch (error) {
        state.token = "";
        state.user = null;
        persistSession();
        clearVoiceRefreshTimer();
        renderWorkspace();
        renderDocuments();
        showBanner(`Stored session is no longer valid: ${error.message}`, true);
    }
}

bootstrap();
