import { useState } from "react";
import { CheckoutPage } from "./components/CheckoutPage";
import { AnalyticsPage } from "./components/AnalyticsPage";

export default function App() {
  const [tab, setTab] = useState<"demo" | "analytics">("demo");
  const [analyticsRefreshKey, setAnalyticsRefreshKey] = useState(0);

  return (
    <div className="app-shell">
      <header className="app-header">
        <div className="header-inner">
          <div className="header-brand">
            <span className="brand-icon">⚡</span>
            <div>
              <div className="brand-name">Affordability Engine</div>
              <div className="brand-sub">Pine Labs · EMI Personalization</div>
            </div>
          </div>
          <nav className="header-nav">
            <button
              className={`nav-tab ${tab === "demo" ? "nav-tab-active" : ""}`}
              onClick={() => setTab("demo")}
            >
              Live Demo
            </button>
            <button
              className={`nav-tab ${tab === "analytics" ? "nav-tab-active" : ""}`}
              onClick={() => setTab("analytics")}
            >
              Analytics
            </button>
          </nav>
        </div>
      </header>
      <main className="app-main">
        {tab === "demo" ? (
          <CheckoutPage onOutcomeLogged={() => setAnalyticsRefreshKey(k => k + 1)} />
        ) : (
          <AnalyticsPage refreshKey={analyticsRefreshKey} />
        )}
      </main>
    </div>
  );
}
