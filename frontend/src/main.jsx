import { useState } from "react";
import { createRoot } from "react-dom/client";
import "./styles.css";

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

  async function submit(event) {
    event.preventDefault();
    const value = question.trim();
    if (!value || sending) return;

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
        body: JSON.stringify({ question: value, scope: "ecosystem", language: "fr" }),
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

        <section className="conversation" aria-label="Conversation" aria-live="polite" aria-relevant="additions text">
          {messages.length === 0 ? (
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
            disabled={sending}
          />
          <div className="composer-footer">
            <span className="composer-hint">Les réponses peuvent être limitées aux documents disponibles.</span>
            <button type="submit" disabled={sending || !question.trim()}>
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
