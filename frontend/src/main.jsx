import { useState } from "react";
import { createRoot } from "react-dom/client";
import "./styles.css";

function App() {
  const [question, setQuestion] = useState("");
  const [messages, setMessages] = useState([]);

  async function submit(event) {
    event.preventDefault();
    const value = question.trim();
    if (!value) return;

    setMessages((current) => [...current, `Vous: ${value}`, "Communalis: Recherche en cours..."]);
    setQuestion("");

    try {
      const response = await fetch("/v1/ask", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question: value, scope: "ecosystem", language: "fr" }),
      });
      if (!response.ok) {
        throw new Error("Réponse API invalide");
      }
      const data = await response.json();
      setMessages((current) => {
        const updated = [...current];
        updated[updated.length - 1] = `Communalis: ${data.answer}`;
        return updated;
      });
    } catch {
      setMessages((current) => {
        const updated = [...current];
        updated[updated.length - 1] = "Communalis: Le service est actuellement indisponible.";
        return updated;
      });
    }
  }

  return (
    <main className="mx-auto min-h-screen max-w-3xl px-5 py-12">
      <h1 className="text-3xl font-bold text-slate-900">Communalis</h1>
      <section className="mt-6 space-y-3" aria-live="polite">
        {messages.map((message, index) => (
          <article
            key={index}
            className="rounded-xl border border-slate-200 bg-white px-4 py-3 text-slate-700 shadow-sm"
          >
            {message}
          </article>
        ))}
      </section>
      <form className="mt-6 flex gap-3" onSubmit={submit}>
        <input
          className="min-w-0 flex-1 rounded-lg border border-slate-300 bg-white px-4 py-3 outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100"
          value={question}
          onChange={(event) => setQuestion(event.target.value)}
          placeholder="Posez une question..."
        />
        <button
          className="rounded-lg bg-indigo-600 px-5 py-3 font-medium text-white hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-60"
          type="submit"
        >
          Envoyer
        </button>
      </form>
    </main>
  );
}

createRoot(document.getElementById("root")).render(<App />);
