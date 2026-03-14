import type { CardContext, EmiOption, RankedOffer } from "../types";
import { sortEmiOptions, sortOffers } from "../lib/offerUtils";
import { formatRupeesFromPaisa } from "../lib/currency";

type PopupRendererProps = {
  offers: RankedOffer[];
  allOptions: EmiOption[];
  cardContext: CardContext;
  fallback: boolean;
  mode: "personalized" | "default";
  selectedOfferId: string | null;
  onSelectOffer: (offerId: string) => void;
};

function movementCopy(offer: EmiOption): string {
  if (offer.personalized_rank === null) {
    return offer.reason ?? "Not eligible for this checkout.";
  }
  if (offer.personalized_rank < offer.default_rank) {
    return `Moved up from default #${offer.default_rank} because it matched this checkout better.`;
  }
  if (offer.personalized_rank > offer.default_rank) {
    return `Moved down from default #${offer.default_rank} because stronger options ranked above it.`;
  }
  return offer.reason ?? "Position unchanged from the Pine Labs default order.";
}


export function PopupRenderer({
  offers,
  allOptions,
  cardContext,
  fallback,
  mode,
  selectedOfferId,
  onSelectOffer
}: PopupRendererProps) {
  const sortedOffers = sortOffers(offers, mode);
  const sortedOptions = sortEmiOptions(allOptions, mode);
  const topRecommendations = sortedOffers.slice(0, 3);

  return (
    <section aria-label="EMI popup" className="panel">
      <div className="section-heading">
        <p className="eyebrow">Offer Explorer</p>
        <h2>{mode === "personalized" ? "Top 3 recommendations" : "Default EMI order"}</h2>
        <p className="section-copy">
          Detected card: {cardContext.bank_name} • {cardContext.card_type} • {cardContext.card_tier} •{" "}
          {cardContext.card_network}
        </p>
      </div>
      {fallback ? <p role="status">Fallback mode active. Showing safe offer list.</p> : null}

      <div className="recommendation-grid">
        {topRecommendations.map((offer, index) => (
          <article
            key={offer.offer_id}
            className={`recommendation-card ${selectedOfferId === offer.offer_id ? "recommendation-card-selected" : ""}`}
          >
            <p className="rank-chip">#{mode === "personalized" ? offer.rank : index + 1}</p>
            <h3>{offer.issuer_name}</h3>
            <p>
              {offer.tenure_in_month} months • {offer.offer_type.replace("_", "-")}
            </p>
            <p>{formatRupeesFromPaisa(offer.monthly_installment)} / month</p>
            <p className="selection-copy">
              {selectedOfferId === offer.offer_id ? "Selected for checkout" : "Selectable below in the full EMI list"}
            </p>
            <dl className="score-grid">
              <div>
                <dt>Total score</dt>
                <dd>{offer.score}</dd>
              </div>
              <div>
                <dt>Bank match</dt>
                <dd>{offer.score_breakdown.bank_match}</dd>
              </div>
              <div>
                <dt>Offer type</dt>
                <dd>{offer.score_breakdown.offer_type}</dd>
              </div>
              <div>
                <dt>History</dt>
                <dd>{offer.score_breakdown.historical_rate}</dd>
              </div>
            </dl>
          </article>
        ))}
      </div>

      <div className="section-heading compact">
        <h3>Full EMI list</h3>
        <p className="section-copy">
          You can inspect every discovered EMI option here, including offers filtered out for the current card.
        </p>
      </div>
      <div className="offer-table">
        <div className="offer-table-row offer-table-head">
          <span>Offer</span>
          <span>Monthly</span>
          <span>Status</span>
          <span>Why</span>
        </div>
        {sortedOptions.map((offer) => (
          <div key={offer.offer_id} className="offer-table-row">
            <div>
              <strong>{offer.issuer_name}</strong>
              <p>
                {offer.tenure_in_month} months • {offer.offer_type.replace("_", "-")}
              </p>
              {offer.status !== "filtered_out" ? (
                <label className="offer-selector offer-selector-inline">
                  <input
                    type="radio"
                    name="selected-offer"
                    checked={selectedOfferId === offer.offer_id}
                    onChange={() => onSelectOffer(offer.offer_id)}
                    aria-label={`${offer.issuer_name} ${offer.tenure_in_month} months`}
                  />
                  <span>{selectedOfferId === offer.offer_id ? "Selected" : "Choose offer"}</span>
                </label>
              ) : null}
            </div>
            <div>
              <strong>{formatRupeesFromPaisa(offer.monthly_installment)}</strong>
              <p>default #{offer.default_rank}</p>
            </div>
            <div>
              <span className={`pill pill-${offer.status}`}>{offer.status.replace("_", " ")}</span>
              <p>{offer.personalized_rank ? `personalized #${offer.personalized_rank}` : "not ranked"}</p>
            </div>
            <div>
              <p>{movementCopy(offer)}</p>
            </div>
          </div>
        ))}
      </div>
    </section>
  );
}
