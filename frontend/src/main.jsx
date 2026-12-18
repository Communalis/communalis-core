import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import "./styles.css";

const CONVERSATION_STORAGE_KEY = "communalis.conversation_id";

function assistantError(error) {
  if (error?.status === 422) {
    return "La question n’a pas pu être validée. Vérifiez son contenu puis réessayez.";
  }
  if (error?.status >= 500) {
    return "Le service a rencontré une erreur. Réessayez dans quelques instants.";
  }
  if (error?.status >= 400) {
    return `La requête n’a pas pu être traitée (erreur ${error.status}). Vérifiez la question puis réessayez.`;
  }
  return "Impossible de joindre Communalis. Vérifiez votre connexion puis réessayez.";
}

function transcriptMessages(items) {
  return items
    .filter((item) => (item.role === "user" || item.role === "assistant") && typeof item.content === "string")
    .map((item, index) => ({
      id: item.id || `restored-${index}`,
      role: item.role,
      content: item.content,
      ...(item.role === "assistant" ? { status: "answered", sources: [] } : {}),
    }));
}

function loadConversationId() {
  try {
    return window.localStorage.getItem(CONVERSATION_STORAGE_KEY);
  } catch {
    return null;
  }
}

function saveConversationId(conversationId) {
  try {
    window.localStorage.setItem(CONVERSATION_STORAGE_KEY, conversationId);
  } catch {
    // The in-memory ID still allows the current page to continue.
  }
}

function clearConversationId() {
  try {
    window.localStorage.removeItem(CONVERSATION_STORAGE_KEY);
  } catch {
    // Continue by creating a fresh conversation if browser storage is unavailable.
  }
}

function assistantErrorLabel(error) {
  if (error?.status >= 500) return "Le service est temporairement indisponible.";
  if (error?.status >= 400) return `La conversation n’a pas pu être chargée (erreur ${error.status}).`;
  return "Impossible de charger la conversation. Vérifiez votre connexion.";
}

function SourceList({ sources }) {
  if (!sources?.length) return null;

  return (
    <div className="sources">
      <h3 className="sources-title">Sources consultées</h3>
      <ul className="source-list">
        {sources.map((source, index) => (
          <li
            className="source-card"
            key={source.chunk_id || `${source.doc_id}-${index}`}
          >
            <span className="source-mark" aria-hidden="true">↗</span>
            <span className="source-copy">
              <span className="source-name">{source.title || source.doc_id}</span>
              {Number.isInteger(source.page) && (
                <span className="source-page">Page {source.page}</span>
              )}
            </span>
          </li>
        ))}
      </ul>
    </div>
  );
}

function AssistantMessage({ message }) {
  if (message.status === "loading") {
    return (
      <article className="message assistant-message" aria-label="Communalis répond">
        <div className="assistant-avatar" aria-hidden="true">C</div>
        <div className="message-content">
          <span className="message-label">Communalis</span>
          <div className="loading-line" role="status">
            <span className="loading-dots" aria-hidden="true"><i /><i /><i /></span>
            Recherche dans les documents…
          </div>
        </div>
      </article>
    );
  }

  if (message.status === "error") {
    return (
      <article className="message assistant-message" aria-label="Erreur de réponse">
        <div className="assistant-avatar error-avatar" aria-hidden="true">!</div>
        <div className="message-content">
          <span className="message-label">Problème de connexion</span>
          <p className="answer-text error-text">{message.content}</p>
        </div>
      </article>
    );
  }

  const refused = message.status === "refused";
  return (
    <article className={`message assistant-message ${refused ? "refused-message" : ""}`}>
      <div className={`assistant-avatar ${refused ? "refusal-avatar" : ""}`} aria-hidden="true">
        {refused ? "i" : "C"}
      </div>
      <div className="message-content">
        <span className="message-label">{refused ? "Réponse limitée" : "Communalis"}</span>
        <p className="answer-text">{message.content}</p>
        <SourceList sources={message.sources} />
      </div>
    </article>
  );
}

function App() {
  const [question, setQuestion] = useState("");
  const [messages, setMessages] = useState([]);
  const [sending, setSending] = useState(false);
  const [conversationId, setConversationId] = useState(null);
  const [conversationStatus, setConversationStatus] = useState("loading");
  const [conversationError, setConversationError] = useState("");
  const [retryCount, setRetryCount] = useState(0);

  useEffect(() => {
    let active = true;

    async function restoreOrCreateConversation() {
      setConversationStatus("loading");
      setConversationError("");
      let savedId = loadConversationId();

      try {
        if (savedId) {
          const response = await fetch(`/v1/conversations/${encodeURIComponent(savedId)}`);
          if (response.status === 404 || response.status === 422) {
            clearConversationId();
            savedId = null;
            if (active) setMessages([]);
          } else if (!response.ok) {
            const error = new Error("Conversation request failed");
            error.status = response.status;
            throw error;
          } else {
            const data = await response.json();
            if (typeof data.id !== "string" || !Array.isArray(data.messages)) {
              throw new Error("Invalid conversation response");
            }
            if (active) {
              setConversationId(data.id);
              setMessages(transcriptMessages(data.messages));
              setConversationStatus("ready");
            }
            saveConversationId(data.id);
            return;
          }
        }

        const response = await fetch("/v1/conversations", { method: "POST" });
        if (!response.ok) {
          const error = new Error("Conversation creation failed");
          error.status = response.status;
          throw error;
        }
        const data = await response.json();
        if (typeof data.id !== "string") {
          throw new Error("Invalid conversation response");
        }
        saveConversationId(data.id);
        if (active) {
          setConversationId(data.id);
          setMessages(transcriptMessages(Array.isArray(data.messages) ? data.messages : []));
          setConversationStatus("ready");
        }
      } catch (error) {
        if (active) {
          setConversationId(savedId);
          setConversationError(assistantErrorLabel(error));
          setConversationStatus("error");
        }
      }
    }

    restoreOrCreateConversation();
    return () => {
      active = false;
    };
  }, [retryCount]);

  async function submit(event) {
    event.preventDefault();
    const value = question.trim();
    if (!value || sending || conversationStatus !== "ready" || !conversationId) return;

    const requestId = `assistant-${Date.now()}`;
    setMessages((current) => [
      ...current,
      { id: `user-${requestId}`, role: "user", content: value },
      { id: requestId, role: "assistant", status: "loading" },
    ]);
    setQuestion("");
    setSending(true);

    try {
      const response = await fetch("/v1/ask", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          question: value,
          scope: "ecosystem",
          language: "fr",
          conversation_id: conversationId,
        }),
      });
      if (!response.ok) {
        const error = new Error("API request failed");
        error.status = response.status;
        throw error;
      }

      const data = await response.json();
      if (typeof data.answer !== "string" || !data.answer.trim()) {
        throw new Error("Invalid API response");
      }
      const returnedId = typeof data.conversation_id === "string"
        ? data.conversation_id
        : conversationId;
      if (returnedId !== conversationId) {
        setConversationId(returnedId);
        saveConversationId(returnedId);
      }
      setMessages((current) => current.map((message) => (
        message.id === requestId
          ? {
              ...message,
              content: data.answer,
              sources: Array.isArray(data.sources) ? data.sources : [],
              status: data.answerable === false ? "refused" : "answered",
            }
          : message
      )));
    } catch (error) {
      setMessages((current) => current.map((message) => (
        message.id === requestId
          ? { ...message, content: assistantError(error), status: "error" }
          : message
      )));
    } finally {
      setSending(false);
    }
  }

  const canSubmit = conversationStatus === "ready" && !sending && Boolean(question.trim());

  return (
    <main className="app-shell">
      <header className="topbar">
        <a className="brand" href="#accueil" aria-label="Communalis, accueil">
          <span className="brand-symbol" aria-hidden="true">C</span>
          <span>Communalis</span>
        </a>
        <span className="topbar-caption">Assistant documentaire</span>
      </header>

      <section className="chat-shell" aria-labelledby="chat-heading">
        <div className="chat-heading">
          <span className="eyebrow">Votre espace de recherche</span>
          <h1 id="chat-heading">Posez votre question</h1>
          <p>Les réponses s’appuient sur les documents disponibles et affichent leurs sources.</p>
        </div>

        {conversationStatus === "error" && (
          <div className="conversation-alert" role="alert">
            <p>{conversationError}</p>
            <button type="button" onClick={() => setRetryCount((count) => count + 1)}>
              Réessayer
            </button>
          </div>
        )}

        <section className="conversation" aria-label="Conversation" aria-live="polite" aria-relevant="additions text">
          {conversationStatus === "loading" && messages.length === 0 ? (
            <div className="empty-state" role="status">
              <span className="loading-dots large-dots" aria-hidden="true"><i /><i /><i /></span>
              <h2>Préparation de votre conversation…</h2>
            </div>
          ) : messages.length === 0 ? (
            <div className="empty-state">
              <div className="empty-icon" aria-hidden="true">✳</div>
              <h2>Que souhaitez-vous savoir ?</h2>
              <p>Posez une question sur les informations présentes dans le corpus documentaire.</p>
            </div>
          ) : (
            messages.map((message) => (
              message.role === "user" ? (
                <article className="message user-message" key={message.id}>
                  <div className="user-avatar" aria-hidden="true">Vous</div>
                  <p>{message.content}</p>
                </article>
              ) : <AssistantMessage key={message.id} message={message} />
            ))
          )}
        </section>

        <form className="composer" onSubmit={submit}>
          <label className="sr-only" htmlFor="question">Votre question</label>
          <textarea
            id="question"
            value={question}
            onChange={(event) => setQuestion(event.target.value)}
            placeholder="Écrivez votre question ici…"
            rows={2}
            maxLength={4000}
            required
            disabled={conversationStatus !== "ready" || sending}
          />
          <div className="composer-footer">
            <span className="composer-hint">
              {conversationStatus === "loading"
                ? "Chargement de votre conversation…"
                : "Les réponses peuvent être limitées aux documents disponibles."}
            </span>
            <button type="submit" disabled={!canSubmit}>
              {sending ? "Recherche…" : "Envoyer"}
              {!sending && <span aria-hidden="true">↑</span>}
            </button>
          </div>
        </form>
      </section>
      <footer className="page-footer">Communalis · Les sources accompagnent les réponses documentaires</footer>
    </main>
  );
}

createRoot(document.getElementById("root")).render(<App />);
