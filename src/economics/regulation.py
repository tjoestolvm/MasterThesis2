"""Exemption-based growth (unntaksvekst): does a simulated cohort meet the § 12 criteria?

Produksjonsområdeforskriften § 12 first paragraph (b) allows growth regardless of the
area's colour for a site that, per cohort from sea transfer to slaughter, used at most
one medicinal and at most six non-medicinal lice treatments, and kept adult female lice
below 0.1 per fish at every count in weeks 13-39. The lice limit may be exceeded if no
more than one count per year reaches 0.17 and no four consecutive counts reach 0.10.
The lice test uses the biology's proxy (observed counts scaled by technology) and only
observed weeks; the remaining criteria (winter limits, biomass-reduction orders) are
not checked.
"""
import pandas as pd

MAX_MEDICINAL, MAX_NONMEDICINAL = 1, 6
LIMIT, HIGH, RUN = 0.10, 0.17, 4


def lice_criterion(rows):
    """True if the adult female lice proxy meets the § 12 limit or its tolerance."""
    counts = rows.loc[rows.adult_female_lice_proxy.notna()]
    dates = pd.to_datetime(counts.date)
    summer = counts.loc[dates.dt.isocalendar().week.between(13, 39).to_numpy()]
    if summer.empty:
        return True
    lice = summer.adult_female_lice_proxy.to_numpy()
    if (lice < LIMIT).all():
        return True
    years = dates[dates.dt.isocalendar().week.between(13, 39)].dt.year.to_numpy()
    high_per_year = pd.Series(lice >= HIGH).groupby(years).sum()
    # Consecutive counts within one year's weeks 13-39.
    run, longest, previous = 0, 0, None
    for exceeded, year in zip(lice >= LIMIT, years):
        run = run + 1 if exceeded and year == previous else int(exceeded)
        longest, previous = max(longest, run), year
    return bool(high_per_year.max() <= 1 and longest < RUN)


def unntak_eligibility(rows):
    """Treatment counts and the § 12 verdict for one scenario's economic input rows."""
    medicinal = int(rows.medicinal_treatment.sum())
    nonmedicinal = int(rows.nonmedicinal_treatment.sum())
    lice_ok = lice_criterion(rows)
    treatments_ok = medicinal <= MAX_MEDICINAL and nonmedicinal <= MAX_NONMEDICINAL
    return dict(medicinal_treatments=medicinal, nonmedicinal_treatments=nonmedicinal,
                unntak_lice_ok=lice_ok, unntak_treatments_ok=treatments_ok,
                unntak_eligible=bool(lice_ok and treatments_ok))
