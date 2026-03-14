import { useEffect, useState } from "react";
import { Bar, BarChart, CartesianGrid, Cell, LabelList, ResponsiveContainer, XAxis, YAxis } from "recharts";
import { fetchAnalyticsSummary } from "../lib/api";
import type { AnalyticsSummary } from "../types";

const EMPTY: AnalyticsSummary = {
  total_sessions: 0,
  emi_conversion_rate: 0,
  top_converting_offer: null,
  fallback_rate: 0,
  avg_score_rank1: 0,
  llm_invocation_rate: 0,
  period_days: 0,
  before_after_benchmark: {
    personalized_emi_rate: 0,
    default_order_emi_rate: 0,
    uplift_rate: 0,
    switched_offer_rate: 0,
    sample_size: 0,
  },
  sample_reasonings: [],
  recent_sessions: [],
};

export function AnalyticsPage({ refreshKey = 0 }: { refreshKey?: number }) {
  const [summary, setSummary] = useState<AnalyticsSummary>(EMPTY);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(false);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError(false);
    void fetchAnalyticsSummary()
      .then(r => { if (!cancelled) { setSummary(r); setLoading(false); } })
      .catch(() => { if (!cancelled) { setError(true); setLoading(false); } });
    return () => { cancelled = true; };
  }, [refreshKey]);

  const bm = summary.before_after_benchmark;
  const chartData = [
    { label: "Default order", rate: Number((bm.default_order_emi_rate * 100).toFixed(1)), fill: "#94a3b8" },
    { label: "Personalized", rate: Number((bm.personalized_emi_rate * 100).toFixed(1)), fill: "#22c55e" },
  ];
  const uplift = bm.uplift_rate * 100;
  const upliftPositive = uplift >= 0;

  return (
    <div className="analytics-page">
      <section className="hero-section">
        <div className="hero-text">
          <div className="eyebrow-tag">Real-time Metrics</div>
          <h1>EMI Conversion Analytics</h1>
          <p className="hero-sub">
            Live session outcomes measuring the uplift from personalized EMI ranking over the default Pine Labs order.
          </p>
        </div>
      </section>

      {loading && (
        <div className="status-bar status-bar-loading">
          <span className="spinner" /><span>Loading analytics…</span>
        </div>
      )}
      {error && (
        <div className="fallback-banner">
          Could not load analytics. Make sure the backend is running.
        </div>
      )}

      {!loading && !error && (
        <>
          <section className="kpi-row">
            <div className="kpi-card">
              <div className="kpi-value">{summary.total_sessions}</div>
              <div className="kpi-label">Total sessions</div>
            </div>
            <div className="kpi-card kpi-card-highlight">
              <div className="kpi-value">{(summary.emi_conversion_rate * 100).toFixed(1)}%</div>
              <div className="kpi-label">EMI conversion rate</div>
            </div>
            <div className="kpi-card">
              <div className="kpi-value">{(summary.fallback_rate * 100).toFixed(1)}%</div>
              <div className="kpi-label">Fallback rate</div>
            </div>
            <div className="kpi-card">
              <div className="kpi-value">{summary.avg_score_rank1.toFixed(1)}</div>
              <div className="kpi-label">Avg rank #1 score</div>
            </div>
            <div className="kpi-card">
              <div className="kpi-value">{(summary.llm_invocation_rate * 100).toFixed(1)}%</div>
              <div className="kpi-label">AI tie-break rate</div>
            </div>
            <div className="kpi-card">
              <div className="kpi-value">{summary.period_days}d</div>
              <div className="kpi-label">Window</div>
            </div>
          </section>

          <section className="analytics-section">
            <h2 className="section-title">Before vs After Personalization</h2>
            <p className="section-sub">
              Compares EMI conversion from personalized sessions against the baseline where customers received
              the default Pine Labs offer order.
            </p>

            <div className="ba-layout">
              <div className="ba-chart-card">
                <div className={`uplift-badge ${upliftPositive ? "uplift-positive" : "uplift-negative"}`}>
                  {upliftPositive ? "+" : ""}{uplift.toFixed(1)} pts uplift
                </div>
                <ResponsiveContainer width="100%" height={260}>
                  <BarChart data={chartData} margin={{ top: 24, right: 24, left: 0, bottom: 8 }}>
                    <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="rgba(0,0,0,0.06)" />
                    <XAxis dataKey="label" tickLine={false} axisLine={false} tick={{ fontSize: 13, fontWeight: 600 }} />
                    <YAxis tickLine={false} axisLine={false} domain={[0, 100]} tickFormatter={(v: number) => `${v}%`} tick={{ fontSize: 12 }} />
                    <Bar dataKey="rate" radius={[8, 8, 0, 0]} maxBarSize={80}>
                      {chartData.map(e => <Cell key={e.label} fill={e.fill} />)}
                      <LabelList dataKey="rate" position="top" formatter={(v: number) => `${v.toFixed(1)}%`} style={{ fontWeight: 700, fontSize: 13 }} />
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
                <p className="chart-footnote">Sample size: {bm.sample_size} session outcome{bm.sample_size !== 1 ? "s" : ""}</p>
              </div>

              <div className="ba-stats">
                <div className="ba-stat">
                  <div className="ba-stat-label">Default order EMI rate</div>
                  <div className="ba-stat-value ba-stat-muted">{(bm.default_order_emi_rate * 100).toFixed(1)}%</div>
                  <div className="ba-stat-desc">When offered in default Pine Labs order</div>
                </div>
                <div className="ba-divider" />
                <div className="ba-stat">
                  <div className="ba-stat-label">Personalized EMI rate</div>
                  <div className="ba-stat-value ba-stat-green">{(bm.personalized_emi_rate * 100).toFixed(1)}%</div>
                  <div className="ba-stat-desc">When offered in personalized order</div>
                </div>
                <div className="ba-divider" />
                <div className="ba-stat">
                  <div className="ba-stat-label">Offer switches</div>
                  <div className="ba-stat-value">{(bm.switched_offer_rate * 100).toFixed(1)}%</div>
                  <div className="ba-stat-desc">Sessions where top offer changed from default</div>
                </div>
                {summary.top_converting_offer && (
                  <>
                    <div className="ba-divider" />
                    <div className="ba-stat">
                      <div className="ba-stat-label">Top converting offer</div>
                      <div className="ba-stat-value">
                        {summary.top_converting_offer.issuer} {summary.top_converting_offer.tenure}m
                      </div>
                    </div>
                  </>
                )}
              </div>
            </div>
          </section>

          {summary.sample_reasonings.length > 0 && (
            <section className="analytics-section">
              <h2 className="section-title">AI Tie-break Reasoning</h2>
              <div className="reasoning-list">
                {summary.sample_reasonings.map((r, i) => (
                  <div key={i} className="reasoning-item">
                    <span className="reasoning-icon">🤖</span>
                    <span>{r}</span>
                  </div>
                ))}
              </div>
            </section>
          )}

          {summary.recent_sessions.length > 0 && (
            <section className="analytics-section">
              <h2 className="section-title">Recent Sessions</h2>
              <div className="sessions-table">
                <div className="sessions-head">
                  <span>Bank</span>
                  <span>Top Offer</span>
                  <span>Score</span>
                  <span>Flags</span>
                </div>
                {summary.recent_sessions.map(s => (
                  <div key={s.session_id} className="session-row">
                    <span className="session-bank">{s.bank_name}</span>
                    <span className="session-offer">
                      {s.ranked_offers[0]
                        ? `${s.ranked_offers[0].issuer_name} ${s.ranked_offers[0].tenure_in_month}m`
                        : "—"}
                    </span>
                    <span className="session-score">
                      {s.ranked_offers[0] ? s.ranked_offers[0].score : "—"}
                    </span>
                    <span className="session-flags">
                      {s.fallback_mode && <span className="flag-chip">fallback</span>}
                      {s.llm_invoked && <span className="flag-chip flag-llm">AI</span>}
                    </span>
                  </div>
                ))}
              </div>
            </section>
          )}
        </>
      )}
    </div>
  );
}
