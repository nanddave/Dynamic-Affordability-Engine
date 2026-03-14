import paymentOptions from "../data/payment-options.json";


export function PaymentOptionsPanel() {
  return (
    <section className="panel">
      <div className="section-heading">
        <p className="eyebrow">Payment Catalog</p>
        <h2>All payment methods available in the Pine Labs flow</h2>
        <p className="section-copy">
          The demo focuses on EMI ranking, but this catalog keeps the broader payment landscape visible.
        </p>
      </div>

      <div className="method-grid">
        {paymentOptions.payment_methods.map((method) => (
          <article key={method.type} className="method-card">
            <div className="method-header">
              <strong>{method.label}</strong>
              <span className={`pill ${method.demo_ready ? "pill-demo" : "pill-muted"}`}>
                {method.demo_ready ? "shown in demo" : "catalog only"}
              </span>
            </div>
            <p className="method-type">{method.type}</p>
            <p>{method.description}</p>
          </article>
        ))}
      </div>

      <div className="two-column">
        <article className="panel inset-panel">
          <h3>EMI offer types</h3>
          <ul className="plain-list">
            {paymentOptions.emi_offer_types.map((offerType) => (
              <li key={offerType.type}>
                <strong>{offerType.label}</strong>
                <span> {offerType.description}</span>
              </li>
            ))}
          </ul>
        </article>

        <article className="panel inset-panel">
          <h3>Visa and Mastercard test cards</h3>
          <ul className="plain-list">
            {paymentOptions.test_cards.map((card) => (
              <li key={card.name}>
                <strong>{card.name}</strong>
                <span>
                  {" "}
                  {card.card_number} • {card.issuer_bank} • {card.category}
                </span>
              </li>
            ))}
          </ul>
        </article>
      </div>
    </section>
  );
}
