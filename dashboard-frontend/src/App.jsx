import { useState, useRef, useEffect } from "react";

const BACKEND = "http://127.0.0.1:8082";
const SESSION_ID = `session_${Math.random().toString(16).slice(2, 10)}`;

const Icons = {
  Overview: () => <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><rect x="3" y="3" width="7" height="9" rx="1"/><rect x="14" y="3" width="7" height="5" rx="1"/><rect x="14" y="12" width="7" height="9" rx="1"/><rect x="3" y="16" width="7" height="5" rx="1"/></svg>,
  Chat: () => <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/></svg>,
  Search: () => <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>,
  Docs: () => <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/></svg>,
  Stats: () => <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><line x1="18" y1="20" x2="18" y2="10"/><line x1="12" y1="20" x2="12" y2="4"/><line x1="6" y1="20" x2="6" y2="14"/></svg>,
  Send: () => <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5"><line x1="22" y1="2" x2="11" y2="13"/><polygon points="22 2 15 22 11 13 2 9 22 2"/></svg>,
  Logs: () => <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><line x1="8" y1="13" x2="16" y2="13"/><line x1="8" y1="17" x2="16" y2="17"/></svg>,
};

function renderMessage(text) {
  if (!text) return "";
  const lines = text.split("\n");
  let html = [];
  let tableRows = [];
  let inTable = false;
  let inCode = false;
  let codeLines = [];
  let inList = false;

  const inline = (s) => s
    .replace(/\*\*(.*?)\*\*/g, "<strong>$1</strong>")
    .replace(/`([^`]+)`/g, '<code class="ic">$1</code>');

  for (let i = 0; i < lines.length; i++) {
    const line = lines[i];

    if (line.startsWith("```")) {
      if (!inCode) {
        if (inList) { html.push("</ul>"); inList = false; }
        inCode = true; codeLines = [];
      } else {
        inCode = false;
        html.push(`<pre class="cb"><code>${codeLines.join("\n")}</code></pre>`);
        codeLines = [];
      }
      continue;
    }
    if (inCode) { codeLines.push(line); continue; }

    if (line.trim().startsWith("|")) {
      if (inList) { html.push("</ul>"); inList = false; }
      if (line.includes("---")) continue;
      inTable = true;
      const cells = line.split("|").map(c => c.trim()).filter((_, i, a) => i > 0 && i < a.length - 1);
      tableRows.push(cells);
      continue;
    }
    if (inTable) {
      const head = tableRows[0];
      const body = tableRows.slice(1);
      html.push(`<div class="tbl-wrap"><table><thead><tr>${head.map(h => `<th>${inline(h)}</th>`).join("")}</tr></thead><tbody>${body.map(r => `<tr>${r.map(c => `<td>${inline(c)}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`);
      tableRows = []; inTable = false;
    }

    const t = line.trim();
    if (!t) {
      if (inList) { html.push("</ul>"); inList = false; }
      html.push('<div style="height:8px"></div>');
    } else if (t.startsWith("# ")) {
      if (inList) { html.push("</ul>"); inList = false; }
      html.push(`<h1 class="mh1">${inline(t.slice(2))}</h1>`);
    } else if (t.startsWith("## ")) {
      if (inList) { html.push("</ul>"); inList = false; }
      html.push(`<h2 class="mh2">${inline(t.slice(3))}</h2>`);
    } else if (t.startsWith("### ")) {
      if (inList) { html.push("</ul>"); inList = false; }
      html.push(`<h3 class="mh3">${inline(t.slice(4))}</h3>`);
    } else if (t.startsWith("- ") || t.startsWith("* ")) {
      if (!inList) { html.push('<ul class="ml">'); inList = true; }
      html.push(`<li>${inline(t.slice(2))}</li>`);
    } else {
      if (inList) { html.push("</ul>"); inList = false; }
      html.push(`<p class="mp">${inline(t)}</p>`);
    }
  }
  if (inList) html.push("</ul>");
  if (inTable && tableRows.length) {
    const head = tableRows[0]; const body = tableRows.slice(1);
    html.push(`<div class="tbl-wrap"><table><thead><tr>${head.map(h => `<th>${h}</th>`).join("")}</tr></thead><tbody>${body.map(r => `<tr>${r.map(c => `<td>${c}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`);
  }
  if (inCode) html.push(`<pre class="cb"><code>${codeLines.join("\n")}</code></pre>`);
  return html.join("");
}

export default function App() {
  const [tab, setTab] = useState("overview");
  const [msgs, setMsgs] = useState([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [searchQ, setSearchQ] = useState("");
  const [searchRes, setSearchRes] = useState([]);
  const [searching, setSearching] = useState(false);
  const [stats, setStats] = useState(null);
  const [logs, setLogs] = useState([]);
  const [msgCount, setMsgCount] = useState(0);
  const bottomRef = useRef(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [msgs, loading]);

  useEffect(() => {
    if (tab === "stats") fetchStats();
    if (tab === "logs") fetchLogs();
  }, [tab]);

  const fetchStats = async () => {
    try { const r = await fetch(`${BACKEND}/stats`); setStats(await r.json()); } catch {}
  };
  const fetchLogs = async () => {
    try { const r = await fetch(`${BACKEND}/logs`); setLogs(await r.json()); } catch {}
  };

  const sendMsg = async () => {
    if (!input.trim() || loading) return;
    const text = input.trim();
    setInput("");
    setMsgs(p => [...p, { role: "user", text }]);
    setMsgCount(c => c + 1);
    setLoading(true);
    try {
      const r = await fetch(`${BACKEND}/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: text, session_id: SESSION_ID })
      });
      const d = await r.json();
      setMsgs(p => [...p, { role: "bot", text: d.response || d.detail || "Нет ответа" }]);
    } catch {
      setMsgs(p => [...p, { role: "bot", text: "⚠️ Бэкенд недоступен. Убедись что запущен `uvicorn dashboard_backend:app --port 8082`" }]);
    }
    setLoading(false);
  };

  const doSearch = async () => {
    if (!searchQ.trim() || searching) return;
    setSearching(true); setSearchRes([]);
    try {
      const r = await fetch(`${BACKEND}/search?q=${encodeURIComponent(searchQ)}`);
      setSearchRes(await r.json());
    } catch { setSearchRes([]); }
    setSearching(false);
  };

  const COMMANDS = [
    { group: "Основные команды", color: "#10b981", items: ["/start", "/help", "/clear", "/status", "/settings", "/analytics"] },
    { group: "Администратор", color: "#6366f1", items: ["/tools", "/users", "/search", "/resources", "/prompts", "/getresource", "/mystats", "/private"] },
    { group: "MCP инструменты", color: "#f59e0b", items: ["fs_read_file", "fs_write_file", "fetch_web_data", "execute_sql_query", "whisper_stt_process"] },
  ];

  const navItems = [
    { id: "overview", icon: <Icons.Overview />, label: "Обзор" },
    { id: "chat", icon: <Icons.Chat />, label: "Диалог" },
    { id: "search", icon: <Icons.Search />, label: "Поиск" },
    { id: "commands", icon: <Icons.Docs />, label: "Команды" },
    { id: "stats", icon: <Icons.Stats />, label: "Статистика" },
    { id: "logs", icon: <Icons.Logs />, label: "Логи" },
  ];

  return (
    <div className="root">
      <style>{`
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');
        *, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }
        body { background: #0d0d0d; color: #ececec; font-family: 'Inter', sans-serif; }
        .root { display: flex; height: 100vh; background: #0d0d0d; }

        /* Sidebar */
        .sidebar { width: 220px; background: #111111; border-right: 1px solid #1f1f1f; display: flex; flex-direction: column; padding: 16px 10px; flex-shrink: 0; }
        .brand { display: flex; align-items: center; gap: 10px; padding: 8px 10px 20px; border-bottom: 1px solid #1f1f1f; margin-bottom: 12px; }
        .brand-icon { width: 32px; height: 32px; background: linear-gradient(135deg, #10b981, #059669); border-radius: 8px; display: flex; align-items: center; justify-content: center; font-weight: 700; font-size: 15px; color: #fff; flex-shrink: 0; }
        .brand-name { font-size: 14px; font-weight: 700; color: #fff; }
        .brand-sub { font-size: 10px; color: #666; margin-top: 1px; }
        .nav-btn { display: flex; align-items: center; gap: 10px; padding: 9px 12px; border-radius: 8px; border: none; background: transparent; color: #888; cursor: pointer; font-family: 'Inter', sans-serif; font-size: 13px; width: 100%; text-align: left; transition: all .15s; }
        .nav-btn:hover { background: #1a1a1a; color: #ececec; }
        .nav-btn.active { background: #1a1a1a; color: #10b981; }
        .nav-btn.active svg { stroke: #10b981; }
        .sidebar-footer { margin-top: auto; padding: 12px 10px 0; border-top: 1px solid #1f1f1f; display: flex; align-items: center; gap: 8px; }
        .online-dot { width: 7px; height: 7px; border-radius: 50%; background: #10b981; box-shadow: 0 0 6px #10b981; flex-shrink: 0; }

        /* Main */
        .main { flex: 1; display: flex; flex-direction: column; overflow: hidden; }

        /* Page */
        .page { flex: 1; overflow-y: auto; padding: 32px; }
        .page-title { font-size: 22px; font-weight: 700; color: #fff; margin-bottom: 6px; }
        .page-sub { font-size: 13px; color: #666; margin-bottom: 28px; }

        /* Overview cards */
        .overview-hero { background: linear-gradient(135deg, #111 0%, #161616 100%); border: 1px solid #222; border-radius: 12px; padding: 28px 32px; margin-bottom: 24px; }
        .overview-hero h1 { font-size: 26px; font-weight: 700; color: #fff; margin-bottom: 8px; }
        .overview-hero p { font-size: 14px; color: #888; line-height: 1.7; max-width: 560px; }
        .hero-btn { display: inline-flex; align-items: center; gap: 6px; margin-top: 18px; background: #10b981; color: #fff; border: none; padding: 9px 18px; border-radius: 8px; font-family: 'Inter', sans-serif; font-size: 13px; font-weight: 600; cursor: pointer; transition: opacity .15s; }
        .hero-btn:hover { opacity: .85; }
        .cards-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 14px; }
        .card { background: #111; border: 1px solid #1f1f1f; border-radius: 10px; padding: 20px; transition: border-color .2s; }
        .card:hover { border-color: #333; }
        .card-icon { width: 34px; height: 34px; border-radius: 8px; background: #1a1a1a; display: flex; align-items: center; justify-content: center; margin-bottom: 14px; color: #10b981; }
        .card h3 { font-size: 14px; font-weight: 600; color: #fff; margin-bottom: 6px; }
        .card p { font-size: 12px; color: #666; line-height: 1.6; }

        /* Chat */
        .chat-wrap { display: flex; flex-direction: column; height: 100vh; }
        .chat-header { padding: 14px 24px; border-bottom: 1px solid #1f1f1f; background: #111; display: flex; justify-content: space-between; align-items: center; flex-shrink: 0; }
        .chat-header-title { font-size: 14px; font-weight: 600; color: #fff; }
        .clear-btn { background: transparent; border: 1px solid #2a2a2a; color: #888; padding: 5px 12px; border-radius: 6px; font-family: 'Inter', sans-serif; font-size: 12px; cursor: pointer; transition: all .15s; }
        .clear-btn:hover { border-color: #ef4444; color: #ef4444; }
        .chat-body { flex: 1; overflow-y: auto; padding: 24px; display: flex; flex-direction: column; gap: 18px; }
        .chat-body::-webkit-scrollbar { width: 4px; }
        .chat-body::-webkit-scrollbar-track { background: transparent; }
        .chat-body::-webkit-scrollbar-thumb { background: #2a2a2a; border-radius: 2px; }
        .empty-state { display: flex; flex-direction: column; align-items: center; justify-content: center; flex: 1; gap: 20px; }
        .empty-state h3 { font-size: 16px; color: #fff; font-weight: 600; }
        .hints { display: flex; flex-wrap: wrap; gap: 8px; justify-content: center; }
        .hint-btn { background: #111; border: 1px solid #222; color: #aaa; padding: 7px 14px; border-radius: 20px; font-family: 'Inter', sans-serif; font-size: 12px; cursor: pointer; transition: all .15s; }
        .hint-btn:hover { border-color: #10b981; color: #10b981; }
        .msg-user { display: flex; justify-content: flex-end; }
        .bubble-user { background: #1a1a1a; color: #ececec; padding: 11px 16px; border-radius: 14px 14px 4px 14px; max-width: 65%; font-size: 14px; line-height: 1.6; border: 1px solid #222; }
        .msg-bot { display: flex; gap: 12px; max-width: 85%; }
        .bot-avatar { width: 28px; height: 28px; border-radius: 50%; background: linear-gradient(135deg, #10b981, #059669); display: flex; align-items: center; justify-content: center; font-size: 11px; font-weight: 700; color: #fff; flex-shrink: 0; margin-top: 2px; }
        .bubble-bot { background: #111; border: 1px solid #1f1f1f; padding: 14px 18px; border-radius: 4px 14px 14px 14px; flex: 1; min-width: 0; }
        .typing { display: flex; gap: 4px; align-items: center; padding: 4px 0; }
        .dot { width: 6px; height: 6px; border-radius: 50%; background: #10b981; animation: bounce .9s infinite; }
        .dot:nth-child(2) { animation-delay: .15s; }
        .dot:nth-child(3) { animation-delay: .3s; }
        @keyframes bounce { 0%,100%{opacity:.3;transform:scale(.8)} 50%{opacity:1;transform:scale(1.1)} }

        /* Input */
        .input-area { padding: 16px 24px; border-top: 1px solid #1f1f1f; background: #111; flex-shrink: 0; }
        .input-box { display: flex; background: #0d0d0d; border: 1px solid #2a2a2a; border-radius: 10px; padding: 6px 8px 6px 16px; align-items: center; gap: 8px; transition: border-color .2s; }
        .input-box:focus-within { border-color: #10b981; }
        .input-box input { flex: 1; background: transparent; border: none; color: #ececec; font-family: 'Inter', sans-serif; font-size: 14px; outline: none; padding: 6px 0; }
        .input-box input::placeholder { color: #444; }
        .send-btn { width: 34px; height: 34px; border-radius: 8px; border: none; background: #10b981; color: #fff; display: flex; align-items: center; justify-content: center; cursor: pointer; transition: all .15s; flex-shrink: 0; }
        .send-btn:hover { background: #059669; }
        .send-btn:disabled { background: #1f1f1f; color: #444; cursor: not-allowed; }

        /* Markdown styles */
        .mh1 { font-size: 20px; font-weight: 700; color: #fff; margin: 16px 0 8px; }
        .mh2 { font-size: 17px; font-weight: 600; color: #fff; margin: 14px 0 6px; }
        .mh3 { font-size: 15px; font-weight: 600; color: #e5e5e5; margin: 12px 0 5px; }
        .mp { font-size: 14px; color: #d1d5db; line-height: 1.7; margin-bottom: 4px; }
        .ml { padding-left: 20px; margin: 8px 0; }
        .ml li { font-size: 14px; color: #d1d5db; line-height: 1.7; margin-bottom: 3px; }
        .ic { background: #1a1a1a; color: #10b981; padding: 1px 6px; border-radius: 4px; font-family: monospace; font-size: 12px; border: 1px solid #2a2a2a; }
        .cb { background: #0a0a0a; border: 1px solid #222; border-radius: 8px; padding: 14px 16px; margin: 10px 0; overflow-x: auto; font-family: monospace; font-size: 13px; color: #a3e635; line-height: 1.6; }
        .tbl-wrap { overflow-x: auto; margin: 12px 0; border-radius: 8px; border: 1px solid #1f1f1f; }
        .tbl-wrap table { width: 100%; border-collapse: collapse; font-size: 13px; }
        .tbl-wrap th { background: #161616; color: #10b981; padding: 10px 14px; text-align: left; font-weight: 600; border-bottom: 1px solid #222; white-space: nowrap; }
        .tbl-wrap td { padding: 9px 14px; color: #d1d5db; border-bottom: 1px solid #1a1a1a; }
        .tbl-wrap tr:last-child td { border-bottom: none; }
        .tbl-wrap tr:hover td { background: #131313; }

        /* Search */
        .search-input-wrap { display: flex; gap: 10px; margin-bottom: 20px; }
        .search-input { flex: 1; background: #111; border: 1px solid #222; border-radius: 8px; padding: 10px 16px; color: #ececec; font-family: 'Inter', sans-serif; font-size: 14px; outline: none; transition: border-color .2s; }
        .search-input:focus { border-color: #10b981; }
        .search-btn { background: #10b981; border: none; border-radius: 8px; padding: 10px 20px; color: #fff; font-family: 'Inter', sans-serif; font-size: 13px; font-weight: 600; cursor: pointer; transition: opacity .15s; white-space: nowrap; }
        .search-btn:hover { opacity: .85; }
        .search-btn:disabled { opacity: .4; cursor: not-allowed; }
        .result-card { background: #111; border: 1px solid #1f1f1f; border-radius: 10px; padding: 16px 18px; margin-bottom: 10px; transition: border-color .2s; }
        .result-card:hover { border-color: #2a2a2a; }
        .result-card a { color: #6366f1; text-decoration: none; font-size: 15px; font-weight: 600; display: block; margin-bottom: 5px; }
        .result-card a:hover { color: #818cf8; }
        .result-card p { font-size: 13px; color: #888; line-height: 1.6; margin-bottom: 5px; }
        .result-url { font-size: 11px; color: #444; font-family: monospace; }

        /* Commands */
        .cmd-group { background: #111; border: 1px solid #1f1f1f; border-radius: 10px; padding: 20px; margin-bottom: 14px; }
        .cmd-group-title { font-size: 13px; font-weight: 600; margin-bottom: 5px; }
        .cmd-group-desc { font-size: 12px; color: #666; margin-bottom: 14px; line-height: 1.5; }
        .cmd-tags { display: flex; flex-wrap: wrap; gap: 6px; }
        .cmd-tag { background: #1a1a1a; border: 1px solid #222; padding: 4px 10px; border-radius: 6px; font-size: 12px; font-family: monospace; }

        /* Stats */
        .stats-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 14px; margin-bottom: 24px; }
        .stat-card { background: #111; border: 1px solid #1f1f1f; border-radius: 10px; padding: 20px; }
        .stat-val { font-size: 28px; font-weight: 700; margin-bottom: 4px; }
        .stat-label { font-size: 13px; font-weight: 500; color: #aaa; margin-bottom: 2px; }
        .stat-sub { font-size: 11px; color: #555; }

        /* Logs */
        .log-table { background: #111; border: 1px solid #1f1f1f; border-radius: 10px; overflow: hidden; }
        .log-table table { width: 100%; border-collapse: collapse; font-size: 12px; font-family: monospace; }
        .log-table th { background: #161616; color: #666; padding: 9px 14px; text-align: left; font-weight: 500; border-bottom: 1px solid #1f1f1f; font-size: 11px; text-transform: uppercase; letter-spacing: .5px; }
        .log-table td { padding: 8px 14px; border-bottom: 1px solid #161616; color: #aaa; word-break: break-all; }
        .log-table tr:last-child td { border-bottom: none; }
        .log-INFO .lvl { color: #10b981; }
        .log-ERROR .lvl { color: #ef4444; }
        .log-WARNING .lvl { color: #f59e0b; }
        .log-DEBUG .lvl { color: #6366f1; }
        .refresh-btn { background: #111; border: 1px solid #222; color: #888; padding: 7px 14px; border-radius: 7px; font-family: 'Inter', sans-serif; font-size: 12px; cursor: pointer; margin-bottom: 14px; transition: all .15s; }
        .refresh-btn:hover { border-color: #10b981; color: #10b981; }
      `}</style>

      {/* Sidebar */}
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-icon">B</div>
          <div>
            <div className="brand-name">Batyr AI</div>
            <div className="brand-sub">Dashboard v1.0</div>
          </div>
        </div>
        <nav style={{ display: "flex", flexDirection: "column", gap: "2px", flex: 1 }}>
          {navItems.map(n => (
            <button key={n.id} className={`nav-btn${tab === n.id ? " active" : ""}`} onClick={() => setTab(n.id)}>
              {n.icon} {n.label}
            </button>
          ))}
        </nav>
        <div className="sidebar-footer">
          <div className="online-dot" />
          <span style={{ fontSize: "11px", color: "#555" }}>Сервер онлайн</span>
        </div>
      </aside>

      {/* Main */}
      <main className="main">

        {/* Overview */}
        {tab === "overview" && (
          <div className="page">
            <div className="overview-hero">
              <h1>Добро пожаловать в Batyr AI</h1>
              <p>Панель управления телеграм-ботом. Мониторинг сообщений, логи в реальном времени, поиск через DuckDuckGo и полная документация команд.</p>
              <button className="hero-btn" onClick={() => setTab("chat")}>
                Открыть диалог →
              </button>
            </div>
            <div className="cards-grid">
              {[
                { icon: <Icons.Chat />, title: "Диалог с ботом", desc: "Отправляй сообщения напрямую через веб-интерфейс с поддержкой Markdown и таблиц." },
                { icon: <Icons.Search />, title: "Глобальный поиск", desc: "Поиск через DuckDuckGo без трекеров прямо из дашборда." },
                { icon: <Icons.Stats />, title: "Статистика", desc: "Количество сообщений, уникальных пользователей и статистика команд." },
                { icon: <Icons.Logs />, title: "Логи бота", desc: "Читай bot.log в реальном времени с фильтрацией по уровню." },
              ].map((c, i) => (
                <div key={i} className="card">
                  <div className="card-icon">{c.icon}</div>
                  <h3>{c.title}</h3>
                  <p>{c.desc}</p>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Chat */}
        {tab === "chat" && (
          <div className="chat-wrap">
            <div className="chat-header">
              <div>
                <div className="chat-header-title">Консоль диалога</div>
                <div style={{ fontSize: "11px", color: "#555", marginTop: "1px" }}>Сообщений в сессии: {msgCount}</div>
              </div>
              <button className="clear-btn" onClick={() => { setMsgs([]); setMsgCount(0); }}>Очистить</button>
            </div>

            <div className="chat-body">
              {msgs.length === 0 && (
                <div className="empty-state">
                  <div style={{ width: 48, height: 48, borderRadius: "50%", background: "linear-gradient(135deg,#10b981,#059669)", display: "flex", alignItems: "center", justifyContent: "center", fontSize: 20, fontWeight: 700, color: "#fff" }}>B</div>
                  <h3>Batyr AI готов к работе</h3>
                  <div className="hints">
                    {["Покажи статус", "Список команд", "Сделай SQL запрос", "Что умеешь?"].map((h, i) => (
                      <button key={i} className="hint-btn" onClick={() => setInput(h)}>{h}</button>
                    ))}
                  </div>
                </div>
              )}
              {msgs.map((m, i) => m.role === "user" ? (
                <div key={i} className="msg-user"><div className="bubble-user">{m.text}</div></div>
              ) : (
                <div key={i} className="msg-bot">
                  <div className="bot-avatar">B</div>
                  <div className="bubble-bot" dangerouslySetInnerHTML={{ __html: renderMessage(m.text) }} />
                </div>
              ))}
              {loading && (
                <div className="msg-bot">
                  <div className="bot-avatar">B</div>
                  <div className="bubble-bot"><div className="typing"><div className="dot"/><div className="dot"/><div className="dot"/></div></div>
                </div>
              )}
              <div ref={bottomRef} />
            </div>

            <div className="input-area">
              <div className="input-box">
                <input value={input} onChange={e => setInput(e.target.value)} onKeyDown={e => e.key === "Enter" && sendMsg()} placeholder="Напиши сообщение..." />
                <button className="send-btn" onClick={sendMsg} disabled={loading || !input.trim()}><Icons.Send /></button>
              </div>
            </div>
          </div>
        )}

        {/* Search */}
        {tab === "search" && (
          <div className="page">
            <div className="page-title">Глобальный поиск</div>
            <div className="page-sub">Поиск через DuckDuckGo — без рекламы и трекеров</div>
            <div className="search-input-wrap">
              <input className="search-input" value={searchQ} onChange={e => setSearchQ(e.target.value)} onKeyDown={e => e.key === "Enter" && doSearch()} placeholder="Введи запрос..." />
              <button className="search-btn" onClick={doSearch} disabled={searching || !searchQ.trim()}>{searching ? "Ищем..." : "Найти"}</button>
            </div>
            {searching && <div style={{ color: "#666", fontSize: 13 }}>Загрузка результатов...</div>}
            {searchRes.map((r, i) => (
              <div key={i} className="result-card">
                <a href={r.url} target="_blank" rel="noreferrer">{r.title || "Без названия"}</a>
                <p>{r.snippet}</p>
                <div className="result-url">{r.url}</div>
              </div>
            ))}
            {!searching && searchRes.length === 0 && searchQ && <div style={{ color: "#555", fontSize: 13 }}>Ничего не найдено. Попробуй другой запрос.</div>}
          </div>
        )}

        {/* Commands */}
        {tab === "commands" && (
          <div className="page">
            <div className="page-title">Команды бота</div>
            <div className="page-sub">Все зарегистрированные хэндлеры и MCP инструменты</div>
            {COMMANDS.map((g, i) => (
              <div key={i} className="cmd-group">
                <div className="cmd-group-title" style={{ color: g.color }}>{g.group}</div>
                <div className="cmd-group-desc">{
                  i === 0 ? "Основные команды для всех пользователей" :
                  i === 1 ? "Команды с правами администратора" :
                  "Встроенные инструменты MCP сервера"
                }</div>
                <div className="cmd-tags">
                  {g.items.map((cmd, j) => <span key={j} className="cmd-tag" style={{ color: g.color }}>{cmd}</span>)}
                </div>
              </div>
            ))}
          </div>
        )}

        {/* Stats */}
        {tab === "stats" && (
          <div className="page">
            <div className="page-title">Статистика</div>
            <div className="page-sub">Данные с бэкенда в реальном времени</div>
            <button className="refresh-btn" onClick={fetchStats}>↻ Обновить</button>
            {stats ? (
              <>
                <div className="stats-grid">
                  {[
                    { val: stats.messages_total, label: "Сообщений всего", sub: "с запуска", color: "#10b981" },
                    { val: stats.messages_today, label: "Сегодня", sub: new Date().toLocaleDateString("ru"), color: "#6366f1" },
                    { val: stats.unique_users, label: "Пользователей", sub: "уникальных", color: "#f59e0b" },
                    { val: stats.commands_total, label: "Команд", sub: `${Object.keys(stats.commands || {}).length} уникальных`, color: "#ec4899" },
                  ].map((s, i) => (
                    <div key={i} className="stat-card">
                      <div className="stat-val" style={{ color: s.color }}>{s.val}</div>
                      <div className="stat-label">{s.label}</div>
                      <div className="stat-sub">{s.sub}</div>
                    </div>
                  ))}
                </div>
                {stats.commands && Object.keys(stats.commands).length > 0 && (
                  <div className="log-table">
                    <table>
                      <thead><tr><th>Команда</th><th>Использований</th></tr></thead>
                      <tbody>
                        {Object.entries(stats.commands).sort((a,b) => b[1]-a[1]).map(([cmd, cnt], i) => (
                          <tr key={i}><td style={{ color: "#10b981", fontFamily: "monospace" }}>{cmd}</td><td style={{ color: "#ececec" }}>{cnt}</td></tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
                <div style={{ marginTop: 16, background: "#111", border: "1px solid #1f1f1f", borderRadius: 10, padding: "14px 18px" }}>
                  <div style={{ fontSize: 12, color: "#555", marginBottom: 4 }}>Uptime</div>
                  <div style={{ fontSize: 18, fontWeight: 600, color: "#fff" }}>{stats.uptime}</div>
                </div>
              </>
            ) : (
              <div style={{ color: "#555", fontSize: 13 }}>Нет данных. Убедись что бэкенд запущен на порту 8082.</div>
            )}
          </div>
        )}

        {/* Logs */}
        {tab === "logs" && (
          <div className="page">
            <div className="page-title">Логи бота</div>
            <div className="page-sub">Читается из bot.log напрямую</div>
            <button className="refresh-btn" onClick={fetchLogs}>↻ Обновить логи</button>
            <div className="log-table">
              <table>
                <thead><tr><th>Уровень</th><th>Сообщение</th></tr></thead>
                <tbody>
                  {logs.length === 0 && <tr><td colSpan={2} style={{ color: "#444", textAlign: "center", padding: 20 }}>Логов нет или файл bot.log пустой</td></tr>}
                  {logs.map((l, i) => (
                    <tr key={i} className={`log-${l.level}`}>
                      <td className="lvl" style={{ whiteSpace: "nowrap", width: 80 }}>{l.level}</td>
                      <td>{l.msg}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}

      </main>
    </div>
  );
}
