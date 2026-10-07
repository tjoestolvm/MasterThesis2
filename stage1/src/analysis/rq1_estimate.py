"""
Estimate the pre-registered RQ1 models -- specification v1.0 and nothing else.

Reads `src/analysis/rq1_prespec.py`, recomputes its fingerprint, and refuses to
run unless it equals the fingerprint recorded in `docs/PREREGISTRATION_RQ1.md`.
Fits every model in `MODELS` for every outcome it applies to. It does not select
variables, drop terms by significance, or try alternatives that are not listed.

Implementation choices that are NOT specification choices, stated so they
cannot be mistaken for one:
- NB2 is fitted by Newton's method and, only if that fails to converge, by
  BFGS. The estimator is unchanged; which optimiser converged is recorded.
- Conley standard errors (R7) use a Bartlett kernel on great-circle distance
  between localities with a 50 km cutoff. Observations of the same locality in
  different years sit at distance zero and receive full weight, so R7 nests
  within-locality dependence. Pairs of different localities within 50 km are
  weighted whether or not they are in the same year. No small-sample correction
  is applied, whereas the statsmodels cluster SEs of every other model carry
  G/(G-1)*(N-1)/(N-K) (a factor of about 1.0016 on the SE here). A 2-D Bartlett
  kernel is not guaranteed positive semi-definite, so the smallest eigenvalue
  of each Conley covariance is recorded in the manifest, not repaired.
- One-SD scaling uses the standard deviation over the M1 locality-years of each
  outcome. For log_depth and the NYTEK terms, which are missing for part of M1,
  that is the SD over the M1 rows where the term is observed -- not over the
  M3 / M4 samples -- and, like every SD here, it is pooled over locality-years,
  so a stable site characteristic is weighted by its years in the sample.
- The restricted cubic spline (R1) uses Harrell's parameterisation with three
  knots at the 10th, 50th and 90th percentiles of the M1 sample. Its two basis
  coefficients are reported as `temp_rcs_lin` and `temp_rcs_nl` with beta and
  SE only: neither is a per-SD rate ratio comparable to the linear `temp`
  coefficient. The temperature association under R1 is the whole curve in
  spline_curve.csv.

Writes (output/tables/rq1/):
    coefficients_long.csv     every term, every model, both outcomes
    main_{treat,lice}.csv/.md M1-M4c, rate ratio per SD [95% CI]
    robustness_{treat,lice}.csv/.md  core terms across M1 and R1-R7
    holm.csv                  the ten headline hypotheses
    model_diagnostics.csv     N, localities, pseudo-R2, dispersion, convergence
    estimator_divergence.csv  PPML against NB2 for the treatment outcome
    spline_curve.csv          R1 predicted rate ratio across temperature
    estimation_manifest.json  fingerprint, commits, input hashes, timestamp
"""

from __future__ import annotations

import hashlib
import json
import os
import platform
import re
import subprocess
import sys
import warnings
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm
from statsmodels.stats.multitest import multipletests

from src.analysis import rq1_prespec as P

ROOT = Path(__file__).resolve().parents[2]
PROC = ROOT / "data" / "processed"
OUT = ROOT / "output" / "tables" / "rq1"
PREREG = ROOT / "docs" / "PREREGISTRATION_RQ1.md"
Z = 1.959963984540054
EARTH_R_KM = 6371.0088
CONLEY_KM = 50.0

INPUTS = {
    "site_year_burden": PROC / "site_year_burden.csv",
    "site_geography": PROC / "site_geography.csv",
    "site_norkyst_year": PROC / "site_norkyst_year.csv",
    "site_norkyst_clim": PROC / "site_norkyst_clim.csv",
    "site_depth": PROC / "site_depth.csv",
    "nytek_sites": PROC / "nytek_sites.csv",
    "population_frame": PROC / "population_frame.csv",
}
# the script that writes each input (nytek_sites is written by a fetcher)
PRODUCERS = {
    "site_year_burden": "src/build/site_year_burden.py",
    "site_geography": "src/build/site_geography.py",
    "site_norkyst_year": "src/build/site_norkyst.py",
    "site_norkyst_clim": "src/build/site_norkyst.py",
    "site_depth": "src/build/site_depth.py",
    "nytek_sites": "src/fetch/nytek.py",
    "population_frame": "src/build/population_frame.py",
}


# ---------------------------------------------------------------------------
# guard: the specification must be exactly the pre-registered one
# ---------------------------------------------------------------------------

def check_fingerprint() -> str:
    doc = PREREG.read_text(encoding="utf-8")
    m = re.search(r"Specification fingerprint\*\*\s*\|\s*\*\*`([0-9a-f]{16})`\*\*", doc)
    if not m:
        raise SystemExit("cannot find the fingerprint in docs/PREREGISTRATION_RQ1.md")
    if m.group(1) != P.SPEC_FINGERPRINT:
        raise SystemExit(
            f"SPECIFICATION MISMATCH: pre-registered {m.group(1)}, module "
            f"{P.SPEC_FINGERPRINT}. The specification was changed after "
            "pre-registration. Stop, record a deviation, bump SPEC_VERSION.")
    return m.group(1)


# ---------------------------------------------------------------------------
# data
# ---------------------------------------------------------------------------

def strict_bool(s: pd.Series, name: str) -> pd.Series:
    """Boolean flag with no missing values. `astype(bool)` would turn NaN into True."""
    if s.isna().any():
        raise RuntimeError(f"{name}: {int(s.isna().sum())} missing values in a "
                           "boolean flag; refusing to guess")
    if s.dtype == object:
        s = s.map({"True": True, "False": False, True: True, False: False})
        if s.isna().any():
            raise RuntimeError(f"{name}: values other than True/False")
    return s.astype(bool)


def unique_by_site(df: pd.DataFrame, name: str) -> pd.DataFrame:
    """One row per site_nr; duplicates allowed only when they are identical."""
    d = df.drop_duplicates()
    if d["site_nr"].duplicated().any():
        n = int(d["site_nr"].duplicated().sum())
        raise RuntimeError(f"{name}: {n} site_nr with conflicting rows")
    return d


def assemble() -> pd.DataFrame:
    rd = lambda k: pd.read_csv(INPUTS[k], encoding="utf-8-sig")
    b = rd("site_year_burden")
    b = b[strict_bool(b["in_rq1_population"], "in_rq1_population")][[
        "site_nr", "iso_year", "production_area_id", "is_special_purpose",
        "eligible_burden_rate", "eligible_lice_level", "n_trtrec_weeks_fish",
        "n_weeks_fish_reported", "lice_af_mean_counted", "n_weeks_lice_counted"]]
    geo = rd("site_geography")[["site_nr", "iso_year", "nn_dist_km", "nbr_kernel"]]
    yr = rd("site_norkyst_year")[["site_nr", "iso_year", "temp3_mean_w1_40",
                                  "sal3_mean_w1_40", "strat_s15_minus_s3_w1_40"]]
    clim = rd("site_norkyst_clim")[["site_nr", "curr3_mean_clim"]]
    dep = rd("site_depth")[["site_nr", "depth_median"]]
    ny = unique_by_site(rd("nytek_sites")[["site_nr", "current_15m_50y", "hs_wind_50y",
                                           "wind_50y", "ice_thickness_mm"]], "nytek_sites")
    fr = unique_by_site(rd("population_frame")[["site_nr", "lat", "lon"]],
                        "population_frame lat/lon")

    t = (b.merge(geo, on=["site_nr", "iso_year"], how="left", validate="one_to_one")
          .merge(yr, on=["site_nr", "iso_year"], how="left", validate="one_to_one")
          .merge(clim, on="site_nr", how="left", validate="many_to_one")
          .merge(dep, on="site_nr", how="left", validate="many_to_one")
          .merge(ny, on="site_nr", how="left", validate="many_to_one")
          .merge(fr, on="site_nr", how="left", validate="many_to_one"))

    # plausibility rule -- pre-registered, applied before any transform
    for col, rule in P.PLAUSIBILITY_RULES.items():
        v = t[col]
        ok = eval(rule, {}, {"value": v})           # rules are fixed literals in the spec
        t.loc[~ok.fillna(False), col] = np.nan

    fn = {"identity": lambda x: x, "log": np.log, "log1p": np.log1p}
    for name, (src, tr, *_rest) in P.TERMS.items():
        with np.errstate(divide="ignore", invalid="ignore"):
            t[name] = fn[tr](t[src].astype(float))
        bad = t[name].notna() & ~np.isfinite(t[name])
        if bad.any():
            raise RuntimeError(f"{name}: {int(bad.sum())} non-finite values after "
                               f"{tr}({src}); an input outside the transform's domain")
    for col in ("eligible_burden_rate", "eligible_lice_level", "is_special_purpose"):
        t[col] = strict_bool(t[col], col)
    return t


def sample_mask(t: pd.DataFrame, expr: str, outcome: str) -> pd.Series:
    o = P.OUTCOMES[outcome]
    base = (strict_bool(t[o["eligibility"]], o["eligibility"])
            & t[[*P.CORE]].notna().all(axis=1))
    parts = {
        "base": base,
        "depth": base & t["log_depth"].notna(),
    }
    parts["nytek"] = parts["depth"] & t[P.NYTEK].notna().all(axis=1)
    exposure = t[o["exposure"]]
    known = {
        "base": parts["base"], "depth": parts["depth"], "nytek": parts["nytek"],
        "base & ~is_special_purpose": parts["base"] & ~t["is_special_purpose"],
        "base & exposure>=4": parts["base"] & (exposure >= 4),
        "base & exposure>=13": parts["base"] & (exposure >= 13),
        "base & exposure>=26": parts["base"] & (exposure >= 26),
        "base & iso_year<=2023": parts["base"] & (t["iso_year"] <= 2023),
        "base & iso_year>=2024": parts["base"] & (t["iso_year"] >= 2024),
    }
    if expr not in known:
        raise SystemExit(f"sample expression not implemented: {expr!r}")
    m = known[expr]
    if t.loc[m, "site_nr"].isin(P.NORKYST_UNRESOLVED).any():
        raise RuntimeError("a NorKyst-unresolved locality entered a sample")
    return m


# ---------------------------------------------------------------------------
# design matrix
# ---------------------------------------------------------------------------

def rcs3(x: pd.Series, knots: np.ndarray) -> pd.Series:
    """Harrell restricted cubic spline, 3 knots: the single non-linear term."""
    k1, k2, k3 = knots
    p = lambda u: np.clip(u, 0, None) ** 3
    return (p(x - k1) - p(x - k2) * (k3 - k1) / (k3 - k2)
            + p(x - k3) * (k2 - k1) / (k3 - k2)) / (k3 - k1) ** 2


def design(d: pd.DataFrame, terms: list[str], fe: list[str],
           knots: np.ndarray | None) -> pd.DataFrame:
    cols = {}
    for term in terms:
        if term == "temp_rcs3":
            cols["temp_rcs_lin"] = d["temp"]
            cols["temp_rcs_nl"] = rcs3(d["temp"], knots)
        else:
            cols[term] = d[term]
    X = pd.DataFrame(cols, index=d.index)
    if "year" in fe:
        X = X.join(pd.get_dummies(d["iso_year"], prefix="yr", drop_first=True)
                   .astype(float))
    if "production_area" in fe:
        X = X.join(pd.get_dummies(d["production_area_id"].astype(int), prefix="po",
                                  drop_first=True).astype(float))
    return sm.add_constant(X, has_constant="add").astype(float)


# ---------------------------------------------------------------------------
# estimation
# ---------------------------------------------------------------------------

def conley_cov(res, X: pd.DataFrame, d: pd.DataFrame, w: np.ndarray | None) -> np.ndarray:
    """Spatial HAC sandwich for a Poisson log-link GLM."""
    mu = res.fittedvalues.to_numpy() if hasattr(res.fittedvalues, "to_numpy") else res.fittedvalues
    y = res.model.endog
    ww = np.ones_like(mu) if w is None else w
    Xa = X.to_numpy()
    S = Xa * (ww * (y - mu))[:, None]                   # score contributions
    B = Xa.T @ (Xa * (ww * mu)[:, None])                # Fisher information
    lat = np.radians(d["lat"].to_numpy())
    lon = np.radians(d["lon"].to_numpy())
    meat = np.zeros((Xa.shape[1], Xa.shape[1]))
    step = 500
    for a in range(0, len(lat), step):
        la, lo = lat[a:a + step, None], lon[a:a + step, None]
        h = (np.sin((lat[None, :] - la) / 2) ** 2
             + np.cos(la) * np.cos(lat[None, :]) * np.sin((lon[None, :] - lo) / 2) ** 2)
        dist = 2 * EARTH_R_KM * np.arcsin(np.sqrt(np.clip(h, 0, 1)))
        K = np.clip(1 - dist / CONLEY_KM, 0, None)
        meat += S[a:a + step].T @ (K @ S)
    Binv = np.linalg.inv(B)
    return Binv @ meat @ Binv


def fit(model: dict, outcome: str, t: pd.DataFrame, knots: np.ndarray) -> dict:
    o = P.OUTCOMES[outcome]
    d = t[sample_mask(t, model["sample"], outcome)].copy()
    X = design(d, model["terms"], model["fe"], knots)
    y = d[o["y"]].astype(float).to_numpy()
    groups = pd.factorize(d["site_nr"])[0]
    offset = np.log(d[o["exposure"]].to_numpy(float)) if o["offset"] else None
    weights = d[o["weights"]].to_numpy(float) if o["weights"] else None
    mid = model["id"]
    info = dict(model=mid, outcome=outcome, role=model["role"], n=len(d),
                n_localities=d["site_nr"].nunique(), estimator="PPML/QML",
                optimiser="IRLS", converged=True, alpha=np.nan, dispersion=np.nan,
                pseudo_r2=np.nan, cov="cluster(locality)")

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        if mid == "R3_estimator" and outcome == "treat":
            info["estimator"] = "NB2"
            nb = sm.NegativeBinomial(y, X, offset=offset, loglike_method="nb2")
            res = None
            for method in ("newton", "bfgs"):
                try:
                    r = nb.fit(method=method, maxiter=500, disp=0, cov_type="cluster",
                               cov_kwds={"groups": groups})
                    if r.mle_retvals.get("converged", False):
                        res, info["optimiser"] = r, method
                        break
                except Exception:
                    continue
            if res is None:
                info["converged"] = False
                return dict(info=info, coefs=pd.DataFrame())
            params, bse = res.params.iloc[:-1], res.bse.iloc[:-1]
            info["alpha"] = float(res.params.iloc[-1])
            pvals = res.pvalues.iloc[:-1]
        else:
            use_w = None if (mid == "R3_estimator" and outcome == "lice") else weights
            if mid == "R3_estimator":
                info["estimator"] = "QML unweighted"
            glm = sm.GLM(y, X, family=sm.families.Poisson(), offset=offset,
                         var_weights=use_w)
            res = glm.fit(cov_type="cluster", cov_kwds={"groups": groups})
            info["converged"] = bool(res.converged)
            info["pseudo_r2"] = 1 - res.deviance / res.null_deviance
            info["dispersion"] = res.pearson_chi2 / res.df_resid
            params, bse, pvals = res.params, res.bse, res.pvalues
            if mid == "R7_conley50":
                V = conley_cov(res, X, d, use_w)
                # a 2-D Bartlett kernel is not guaranteed PSD; record, never repair
                info["_conley_min_eig"] = float(np.linalg.eigvalsh((V + V.T) / 2).min())
                bse = pd.Series(np.sqrt(np.diag(V)), index=params.index)
                from scipy import stats
                pvals = pd.Series(2 * stats.norm.sf(np.abs(params / bse)),
                                  index=params.index)
                info["cov"] = f"Conley Bartlett {CONLEY_KM:.0f} km"

    rows = []
    for term in params.index:
        if term == "const" or term.startswith(("yr_", "po_")):
            continue
        rows.append(dict(model=mid, outcome=outcome, term=term,
                         beta=params[term], se=bse[term], p=pvals[term]))
    info["_res"] = res
    info["_X"] = X
    return dict(info=info, coefs=pd.DataFrame(rows))


def spline_curve(res, X: pd.DataFrame, knots: np.ndarray, grid: np.ndarray,
                 ref: float) -> pd.DataFrame:
    """Rate ratio of temp relative to `ref`, holding all else fixed, with delta-method CI."""
    b = res.params
    V = res.cov_params()
    names = ["temp_rcs_lin", "temp_rcs_nl"]
    out = []
    r_nl = float(rcs3(pd.Series([ref]), knots).iloc[0])
    for g in grid:
        g_nl = float(rcs3(pd.Series([g]), knots).iloc[0])
        a = np.array([g - ref, g_nl - r_nl])
        est = a @ b[names].to_numpy()
        se = np.sqrt(a @ V.loc[names, names].to_numpy() @ a)
        out.append(dict(temp=g, rr=np.exp(est), lo=np.exp(est - Z * se),
                        hi=np.exp(est + Z * se)))
    return pd.DataFrame(out)


# ---------------------------------------------------------------------------
# reporting
# ---------------------------------------------------------------------------

def fmt(rr, lo, hi, beta, se):
    if pd.isna(rr):     # spline basis: no per-SD rate ratio exists
        return f"b = {beta:.3f} (SE {se:.3f})"
    return f"{rr:.3f} [{lo:.3f}, {hi:.3f}]"


def wide(coefs: pd.DataFrame, diag: pd.DataFrame, models: list[str],
         outcome: str, term_order: list[str]) -> pd.DataFrame:
    c = coefs[(coefs["outcome"] == outcome) & coefs["model"].isin(models)]
    c = c.assign(cell=[fmt(r.rr_sd, r.lo_sd, r.hi_sd, r.beta, r.se)
                       for r in c.itertuples()])
    w = c.pivot(index="term", columns="model", values="cell")
    w = w.reindex([x for x in term_order if x in w.index])[
        [m for m in models if m in w.columns]].fillna("")
    dg =diag[(diag["outcome"] == outcome) & diag["model"].isin(models)].set_index("model")
    for lab, col, f in (("N (locality-years)", "n", "{:.0f}"),
                        ("Localities", "n_localities", "{:.0f}"),
                        ("Pseudo-R2", "pseudo_r2", "{:.3f}"),
                        ("Pearson dispersion", "dispersion", "{:.2f}")):
        w.loc[lab] = [f.format(dg.loc[m, col]) if m in dg.index and pd.notna(dg.loc[m, col])
                      else "" for m in w.columns]
    return w


def interpreter() -> str:
    try:
        return os.path.relpath(sys.executable, ROOT)
    except ValueError:          # interpreter on another drive
        return sys.executable


def environment() -> dict:
    from importlib.metadata import version
    pkgs = ["numpy", "pandas", "statsmodels", "scipy", "patsy", "matplotlib",
            "tabulate", "pyarrow"]
    out = dict(python=platform.python_version(), platform=platform.platform())
    for p in pkgs:
        try:
            out[p] = version(p)
        except Exception:
            out[p] = None
    return out


def input_lineage() -> dict:
    """What can be recovered about how each input was produced.

    Builders do not stamp their outputs with a commit, so the producing commit is
    not recorded at build time. This records the producing script, its last
    commit, whether it had uncommitted edits at estimation time, and the file's
    modification time -- enough to detect an input older than its builder.
    """
    out = {}
    for k, p in INPUTS.items():
        src = PRODUCERS[k]
        out[k] = dict(
            producer=src,
            producer_last_commit=git("log", "-1", "--format=%h %cI", "--", src),
            producer_uncommitted_changes=git("status", "--porcelain", "--", src) != "",
            file_modified_utc=datetime.fromtimestamp(p.stat().st_mtime, timezone.utc)
                                     .isoformat(timespec="seconds"),
            bytes=p.stat().st_size,
        )
    return out


def git(*args) -> str:
    try:
        return subprocess.run(["git", *args], cwd=ROOT, capture_output=True,
                              text=True, timeout=20).stdout.strip()
    except Exception:
        return ""


def main() -> None:
    fp = check_fingerprint()
    print(f"RQ1 specification v{P.SPEC_VERSION}, fingerprint {fp} -- verified\n")
    OUT.mkdir(parents=True, exist_ok=True)

    t = assemble()
    coef_frames, diags, curves = [], [], []
    sds, knots_by_outcome, conley_eig = {}, {}, {}

    for outcome in P.OUTCOMES:
        m1 = t[sample_mask(t, "base", outcome)]
        knots = np.percentile(m1["temp"], [10, 50, 90])
        knots_by_outcome[outcome] = knots
        # SDs fixed once on the M1 sample, applied to every model of this outcome
        sds[outcome] = {term: m1[term].std() for term in P.TERMS}
        sds[outcome]["temp_rcs_lin"] = sds[outcome]["temp_rcs_nl"] = np.nan

        for model in P.MODELS:
            if outcome not in model.get("outcomes", list(P.OUTCOMES)):
                continue
            r = fit(model, outcome, t, knots)
            info = r["info"]
            res, X = info.pop("_res", None), info.pop("_X", None)
            if "_conley_min_eig" in info:
                conley_eig[outcome] = info.pop("_conley_min_eig")
            diags.append(info)
            print(f"  {outcome:<6} {model['id']:<26} N={info['n']:>5} "
                  f"loc={info['n_localities']:>4} {info['estimator']:<15} "
                  f"{'ok' if info['converged'] else 'NOT CONVERGED'}")
            if r["coefs"].empty:
                continue
            cf = r["coefs"]
            cf["sd"] = cf["term"].map(sds[outcome])
            cf["rr_sd"] = np.exp(cf["beta"] * cf["sd"])
            cf["lo_sd"] = np.exp((cf["beta"] - Z * cf["se"]) * cf["sd"])
            cf["hi_sd"] = np.exp((cf["beta"] + Z * cf["se"]) * cf["sd"])
            cf["n"], cf["n_localities"] = info["n"], info["n_localities"]
            coef_frames.append(cf)
            if model["id"] == "R1_temp_spline" and res is not None:
                grid = np.linspace(np.percentile(m1["temp"], 2.5),
                                   np.percentile(m1["temp"], 97.5), 41)
                cv = spline_curve(res, X, knots, grid, float(np.median(m1["temp"])))
                cv["outcome"] = outcome
                curves.append(cv)

    coefs = pd.concat(coef_frames, ignore_index=True)
    diag = pd.DataFrame(diags)
    coefs.to_csv(OUT / "coefficients_long.csv", index=False)
    diag.to_csv(OUT / "model_diagnostics.csv", index=False)
    pd.concat(curves).to_csv(OUT / "spline_curve.csv", index=False)

    # ---- Holm across the ten headline hypotheses -------------------------
    fam = coefs[(coefs["model"] == "M1_primary_national")
                & coefs.apply(lambda r: (r["outcome"], r["term"])
                              in P.INFERENCE["headline_family"], axis=1)].copy()
    assert len(fam) == len(P.INFERENCE["headline_family"]), "headline family incomplete"
    rej, p_holm, *_ = multipletests(fam["p"], alpha=0.05, method="holm")
    fam["p_holm"], fam["reject_fwer_0.05"] = p_holm, rej
    fam[["outcome", "term", "beta", "se", "rr_sd", "lo_sd", "hi_sd", "p",
         "p_holm", "reject_fwer_0.05"]].to_csv(OUT / "holm.csv", index=False)

    # ---- tables -----------------------------------------------------------
    order = ["temp", "temp_rcs_lin", "temp_rcs_nl", "sal", "log1p_strat", "log_curr", "log_nn",
             "kernel", "log_depth", "design_curr15", "design_hs", "design_wind",
             "log1p_ice"]
    main_models = ["M1_primary_national", "M2_po_fe", "M3a_depth_core",
                   "M3b_depth_augmented", "M4a_nytek_core", "M4b_nytek_core_depth",
                   "M4c_nytek_enriched"]
    rob_models = ["M1_primary_national", "R1_temp_spline", "R2_stratification",
                  "R3_estimator", "R4_excl_special_purpose", "R5_exposure_ge4",
                  "R5_exposure_ge13", "R5_exposure_ge26", "R6_period_2021_2023",
                  "R6_period_2024_2025", "R7_conley50"]
    for outcome in P.OUTCOMES:
        for name, models in (("main", main_models), ("robustness", rob_models)):
            w = wide(coefs, diag, models, outcome, order)
            w.to_csv(OUT / f"{name}_{outcome}.csv")
            (OUT / f"{name}_{outcome}.md").write_text(
                f"# RQ1 {name} -- {P.OUTCOMES[outcome]['label']}\n\n"
                "Rate ratio per one-SD increase in each term as entered [95% CI]. "
                "SDs fixed on the M1 sample. Locality-clustered SEs except R7.\n\n"
                + w.to_markdown() + "\n", encoding="utf-8")

    # ---- PPML against NB2 --------------------------------------------------
    a = coefs[(coefs["outcome"] == "treat") & (coefs["model"] == "M1_primary_national")]
    b = coefs[(coefs["outcome"] == "treat") & (coefs["model"] == "R3_estimator")]
    if len(b):
        dv = a.merge(b, on="term", suffixes=("_ppml", "_nb2"))
        dv["ratio_nb2_to_ppml"] = dv["beta_nb2"] / dv["beta_ppml"]
        dv["diff_in_ppml_se"] = (dv["beta_nb2"] - dv["beta_ppml"]) / dv["se_ppml"]
        dv[["term", "beta_ppml", "beta_nb2", "ratio_nb2_to_ppml",
            "diff_in_ppml_se"]].to_csv(OUT / "estimator_divergence.csv", index=False)

    # ---- manifest ----------------------------------------------------------
    manifest = dict(
        spec_version=P.SPEC_VERSION, spec_fingerprint=fp,
        preregistration_commit=git("log", "-1", "--format=%H", "--",
                                   "src/analysis/rq1_prespec.py"),
        estimation_commit=git("rev-parse", "HEAD"),
        # False if code or docs differed from estimation_commit when this ran
        code_matches_commit=git("status", "--porcelain", "--", "src", "docs",
                                "run_all.py", "requirements.txt") == "",
        run_at_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        command=os.environ.get("PIPELINE_COMMAND") or subprocess.list2cmdline(
            [interpreter(), "-m", "src.analysis.rq1_estimate"]),
        environment=environment(),
        inputs={k: hashlib.sha256(p.read_bytes()).hexdigest() for k, p in INPUTS.items()},
        input_lineage=input_lineage(),
        conley_min_eigenvalue=conley_eig,
        sds={o: {k: (None if pd.isna(v) else float(v)) for k, v in s.items()}
             for o, s in sds.items()},
        spline_knots={o: k.tolist() for o, k in knots_by_outcome.items()},
        n_models_fitted=len(diag),
        n_not_converged=int((~diag["converged"]).sum()),
    )
    (OUT / "estimation_manifest.json").write_text(json.dumps(manifest, indent=2),
                                                  encoding="utf-8")
    print(f"\n{len(diag)} models fitted, {manifest['n_not_converged']} not converged")
    print(f"Wrote {OUT.relative_to(ROOT)}/")


if __name__ == "__main__":
    main()
