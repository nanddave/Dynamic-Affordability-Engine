import type { EmiOption, RankedOffer } from "../types";

export function sortOffers(offers: RankedOffer[], mode: "personalized" | "default"): RankedOffer[] {
  const cloned = [...offers];
  if (mode === "default") {
    return cloned.sort((a, b) => a.default_rank - b.default_rank);
  }
  return cloned.sort((a, b) => a.rank - b.rank);
}

export function sortEmiOptions(options: EmiOption[], mode: "personalized" | "default"): EmiOption[] {
  const cloned = [...options];
  if (mode === "default") {
    return cloned.sort((a, b) => a.default_rank - b.default_rank);
  }
  return cloned.sort((a, b) => {
    const leftRank = a.personalized_rank ?? Number.MAX_SAFE_INTEGER;
    const rightRank = b.personalized_rank ?? Number.MAX_SAFE_INTEGER;
    if (leftRank !== rightRank) {
      return leftRank - rightRank;
    }
    return a.default_rank - b.default_rank;
  });
}
