import React, { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import "./style.css";

const euro = new Intl.NumberFormat("fr-FR", {
  style: "currency",
  currency: "EUR",
});
const monthName = (value) =>
  new Intl.DateTimeFormat("fr-FR", {
    month: "long",
    year: "numeric",
    timeZone: "UTC",
  }).format(new Date(value));
async function read(url, options) {
  const response = await fetch(url, options);
  if (!response.ok)
    throw new Error(
      response.status === 503
        ? "Aucun lot exploitable. Vérifiez la publication du pipeline."
        : "La requête a échoué.",
    );
  return response.json();
}

function Assistant() {
  const [question, setQuestion] = useState("");
  const [mode, setMode] = useState("chat");
  const [result, setResult] = useState(null);
  const [busy, setBusy] = useState(false);
  async function submit(event) {
    event.preventDefault();
    if (!question.trim()) return;
    setBusy(true);
    setResult(null);
    try {
      setResult(
        mode === "chat"
          ? await read("/chat", {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify({ question }),
            })
          : await read("/reports/search?q=" + encodeURIComponent(question)),
      );
    } catch (error) {
      setResult({ error: error.message });
    } finally {
      setBusy(false);
    }
  }
  return (
    <section id="documents">
      <h2>Documents opérationnels</h2>
      <form onSubmit={submit}>
        <label>
          Action
          <select
            value={mode}
            onChange={(e) => {
              setMode(e.target.value);
              setResult(null);
            }}
            disabled={busy}
          >
            <option value="chat">Poser une question</option>
            <option value="search">Chercher un passage</option>
          </select>
        </label>
        <label>
          Question ou mots-clés
          <input
            required
            maxLength={500}
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder="Qui vérifie la réserve à Lille ?"
          />
        </label>
        <button disabled={busy}>{busy ? "Recherche…" : "Consulter"}</button>
      </form>
      <div aria-live="polite">
        {result?.error && <p>{result.error}</p>}
        {result?.answer && <p>{result.answer}</p>}
        {result?.status === "model_unavailable" && (
          <p>Vérifiez qu’Ollama est lancé et que le modèle est installé. Vous pouvez aussi choisir « Chercher un passage ».</p>
        )}
        {result?.citations?.map((c) => (
          <a key={c.url} href={c.url}>
            {c.document} · {c.section}
          </a>
        ))}
        {result?.results?.length === 0 && <p>Aucun passage trouvé.</p>}
        {result?.results?.map((c) => (
          <article key={c.url + c.section}>
            <a href={c.url}>{c.section}</a>
            <p>{c.text}</p>
          </article>
        ))}
      </div>
    </section>
  );
}

function Dashboard() {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [month, setMonth] = useState("");
  useEffect(() => {
    read("/kpis")
      .then(setData)
      .catch((e) => setError(e.message));
  }, []);
  const rows = (data?.months || []).filter(
    (r) => !month || r.order_month === month,
  );
  const cents = (key) =>
    rows.reduce((sum, r) => sum + Math.round(Number(r[key]) * 100), 0) / 100;
  const orders = rows.reduce((sum, r) => sum + r.orders_with_sales, 0);
  const units = rows.reduce((sum, r) => sum + r.units_sold, 0);
  const net = cents("net_sales_before_refunds_eur");
  const cards = [
    ["Ventes nettes avant remboursements", euro.format(net)],
    ["Ventes brutes", euro.format(cents("gross_sales_eur"))],
    ["Remises", euro.format(cents("discounts_eur"))],
    ["Commandes", orders],
    ["Unités vendues", units],
    [
      "Panier moyen avant remboursements",
      orders ? euro.format(net / orders) : "—",
    ],
  ];
  return (
    <>
      <header>
        <strong>
          Northstar <span>Retail</span>
        </strong>
        <nav>
          <a href="#ventes">Ventes</a>
          <a href="#documents">Documents</a>
        </nav>
      </header>
      <main>
        <h1>Ventes et opérations</h1>
        <section id="ventes">
          <h2>Ventes mensuelles</h2>
          {error ? (
            <p role="alert">{error}</p>
          ) : !data ? (
            <p>Chargement…</p>
          ) : (
            <>
              <p>
                Dernière publication ·{" "}
                {new Date(data.ingested_at_utc).toLocaleString("fr-FR")}
              </p>
              <label>
                Mois
                <select
                  value={month}
                  onChange={(e) => setMonth(e.target.value)}
                >
                  <option value="">Tous les mois</option>
                  {data.months.map((r) => (
                    <option key={r.order_month} value={r.order_month}>
                      {monthName(r.order_month)}
                    </option>
                  ))}
                </select>
              </label>
              {rows.length ? (
                <>
                  <div className="cards">
                    {cards.map(([label, value]) => (
                      <article key={label}>
                        <small>{label}</small>
                        <b>{value}</b>
                      </article>
                    ))}
                  </div>
                  <table>
                    <caption>Détail par mois</caption>
                    <thead>
                      <tr>
                        <th>Mois</th>
                        <th>Ventes nettes</th>
                        <th>Unités</th>
                      </tr>
                    </thead>
                    <tbody>
                      {rows.map((r) => (
                        <tr key={r.order_month}>
                          <td>{monthName(r.order_month)}</td>
                          <td>{euro.format(r.net_sales_before_refunds_eur)}</td>
                          <td>{r.units_sold}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </>
              ) : (
                <p>Ce lot ne contient aucune vente valide.</p>
              )}
            </>
          )}
        </section>
        <Assistant />
      </main>
    </>
  );
}
createRoot(document.getElementById("root")).render(<Dashboard />);
