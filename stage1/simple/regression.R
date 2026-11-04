# Regression for Chapter 5: lice burden under conventional farming.
# Input: simple/site_year.csv (made by simple/prepare_data.py). Run from the stage1 folder:
#   Rscript simple/regression.R
# Needs the packages fixest and ggplot2:  install.packages(c("fixest", "ggplot2"))
# Writes the thesis tables and figures to simple/output/.

library(fixest)
library(ggplot2)

out <- "simple/output"
dir.create(out, showWarnings = FALSE)
set.seed(1)
setFixest_nthreads(1)  # single thread: estimates and simulated intervals identical on every run

d <- read.csv("simple/site_year.csv")

# Estimation sample: fish in the sea at least one week, all characteristics known, conventional cages only
d <- subset(d, weeks_with_fish > 0 & conventional == "True" &
               !is.na(temp) & !is.na(sal) & !is.na(current) & !is.na(nbr_density))
d$curr_log2 <- log2(d$current)              # current enters per doubling of speed
d$lice_sum  <- d$lice_mean * d$weeks_counted  # lice model: sum of weekly counts, exposure = weeks counted
cat("Site-years:", nrow(d), " Sites:", length(unique(d$site_nr)), " Clusters:", length(unique(d$cell)), "\n")

# ---------------------------------------------------------------------------
# 1. The models
# ---------------------------------------------------------------------------
# Poisson pseudo-maximum likelihood with one dummy per year, exposure as offset,
# standard errors clustered by geographic cell (0.5 deg latitude x 1 deg longitude)
treat <- fepois(treat_weeks ~ temp + sal + curr_log2 + nbr_density + factor(year),
                offset = ~log(weeks_with_fish), cluster = ~cell, data = d)
lice  <- fepois(lice_sum ~ temp + sal + curr_log2 + nbr_density + factor(year),
                offset = ~log(weeks_counted), cluster = ~cell, data = subset(d, weeks_counted > 0))

# Robustness: R1 without 'other treatment'-only weeks, R2 + latitude, R3 + cleaner-fish stocking in the
# year (conditional on management, not a causal effect of cleaner fish)
d$treat_weeks_r1 <- d$treat_weeks - d$treat_weeks_other_only
r1 <- update(treat, treat_weeks_r1 ~ .)
r2 <- update(treat, . ~ . + lat)
r3 <- update(treat, . ~ . + cleaner_fish)
lice_r2 <- update(lice, . ~ . + lat)
lice_r3 <- update(lice, . ~ . + cleaner_fish)

vars   <- c("temp", "sal", "curr_log2", "nbr_density")
labels <- c(temp = "Temperature (per 1 \\textdegree C)", sal = "Salinity (per 1 unit)",
            curr_log2 = "Current speed (per doubling)", nbr_density = "Neighbour density (per farm-equivalent)",
            lat = "Latitude (per 1\\textdegree)", cleaner_fish = "Cleaner fish stocked (yes/no)")

# Rate ratios exp(beta): the factor by which expected burden changes per unit of each characteristic
rate_ratios <- function(m) {
  ci <- confint(m)
  k <- setdiff(names(coef(m)), grep("Intercept|year", names(coef(m)), value = TRUE))
  data.frame(term = k, RR = exp(coef(m)[k]), low = exp(ci[k, 1]), high = exp(ci[k, 2]), p = pvalue(m)[k])
}
stars <- function(p) ifelse(p < .001, "***", ifelse(p < .01, "**", ifelse(p < .05, "*", "")))

# Deviance explained by the four characteristics, beyond the year dummies
dev_explained <- function(m) {
  null <- update(m, . ~ factor(year))
  1 - deviance(m) / deviance(null)
}

for (m in list(Treatment = treat, Lice = lice, R1 = r1, R2 = r2)) print(rate_ratios(m), digits = 3)
cat("Deviance explained: treatment", round(dev_explained(treat), 3), " lice", round(dev_explained(lice), 3), "\n")

# ---------------------------------------------------------------------------
# 2. Table: rate ratios with 95% intervals (main text)
# ---------------------------------------------------------------------------
cell <- function(r) sprintf("%.3f%s [%.3f, %.3f]", r$RR, stars(r$p), r$low, r$high)
rt <- rate_ratios(treat); rl <- rate_ratios(lice)
tex <- c("\\begin{tabular}{lcc}", "\\toprule",
         "& Treatment weeks & Adult female lice \\\\", "\\midrule",
         sprintf("%s & %s & %s \\\\", labels[vars], cell(rt), cell(rl)),
         "\\midrule",
         sprintf("Site-years / sites / clusters & %d / %d / %d & %d / %d / %d \\\\",
                 nobs(treat), length(unique(d$site_nr)), length(unique(d$cell)),
                 nobs(lice), length(unique(subset(d, weeks_counted > 0)$site_nr)),
                 length(unique(subset(d, weeks_counted > 0)$cell))),
         sprintf("Deviance explained beyond year effects & %.1f\\%% & %.1f\\%% \\\\",
                 100 * dev_explained(treat), 100 * dev_explained(lice)),
         "Year effects & Yes & Yes \\\\", "\\bottomrule", "\\end{tabular}")
writeLines(tex, file.path(out, "rate_ratios.tex"))

# Robustness table (appendix): rate ratios with significance stars, Main and R1-R3
rr_cell <- function(m, v) {
  if (is.null(m)) return("")
  r <- rate_ratios(m)
  if (!v %in% r$term) return("")
  sprintf("%.3f%s", r$RR[r$term == v], stars(r$p[r$term == v]))
}
rob_vars <- c(vars, "lat", "cleaner_fish")
rob_rows <- function(models) sapply(rob_vars, function(v)
  paste0(paste(c(labels[[v]], sapply(models, rr_cell, v = v)), collapse = " & "), " \\\\"))
writeLines(c("\\begin{tabular}{lcccc}", "\\toprule", "Variable & Main & R1 & R2 & R3 \\\\", "\\midrule",
             "\\multicolumn{5}{l}{\\emph{Treatment weeks}} \\\\", rob_rows(list(treat, r1, r2, r3)),
             "\\multicolumn{5}{l}{\\emph{Adult female lice}} \\\\", rob_rows(list(lice, NULL, lice_r2, lice_r3)),
             "\\bottomrule", "\\end{tabular}"), file.path(out, "robustness.tex"))

# Descriptives of the estimation sample (main text)
desc_vars <- c(treat_rate = "Treatment weeks per fish week", lice_mean = "Adult female lice per fish",
               weeks_with_fish = "Weeks with fish", temp = "Temperature (C)", sal = "Salinity",
               current = "Current speed (m/s)", nbr_density = "Neighbour density", lat = "Latitude (N)",
               cleaner_fish = "Cleaner fish stocked (share)")
dd <- transform(d, treat_rate = treat_weeks / weeks_with_fish)
desc <- do.call(rbind, lapply(names(desc_vars), function(v) {
  x <- dd[[v]]
  data.frame(variable = desc_vars[[v]], mean = mean(x, na.rm = TRUE), std = sd(x, na.rm = TRUE),
             min = min(x, na.rm = TRUE), median = median(x, na.rm = TRUE), max = max(x, na.rm = TRUE))
}))
desc[-1] <- round(desc[-1], 3)
write.csv(desc, file.path(out, "descriptives.csv"), row.names = FALSE)

# ---------------------------------------------------------------------------
# 3. Predictions in outcome units: treatment weeks per year, adult female lice per fish
# ---------------------------------------------------------------------------
# Expected burden for characteristics x, averaged over the five years. Treatment weeks are scaled to
# 52 weeks with fish; lice to one count (the average count per fish).
# b is a matrix of coefficients, one row per draw, so the same function gives point estimates and intervals.
predict_burden <- function(b, x, scale) {
  b <- matrix(b, ncol = length(coef(treat)), dimnames = list(NULL, names(coef(treat))))
  years <- grep("year", colnames(b), value = TRUE)
  level <- (1 + rowSums(exp(b[, years, drop = FALSE]))) / (length(years) + 1)  # average year effect
  exp(b[, "(Intercept)"] + b[, vars, drop = FALSE] %*% unlist(x[vars])) * level * scale
}
draws <- function(m, n = 2000) MASS::mvrnorm(n, coef(m), vcov(m))  # coefficients drawn from their distribution

fits <- list(list(name = "Treatment weeks per year", m = treat, data = d, scale = 52, dec = 1),
             list(name = "Adult female lice per fish", m = lice, data = subset(d, weeks_counted > 0), scale = 1, dec = 3))
set.seed(1)  # draws are reproducible whatever is estimated before them
for (i in seq_along(fits)) {
  fits[[i]]$typical <- sapply(fits[[i]]$data[vars], median)
  fits[[i]]$draws   <- draws(fits[[i]]$m)
}

# Low (10th percentile) vs high (90th percentile) on one characteristic, typical (median) on the others
lh <- do.call(rbind, lapply(fits, function(f) do.call(rbind, lapply(vars, function(v) {
  lo <- hi <- f$typical
  lo[v] <- quantile(f$data[[v]], .1); hi[v] <- quantile(f$data[[v]], .9)
  diff <- predict_burden(f$draws, hi, f$scale) - predict_burden(f$draws, lo, f$scale)
  data.frame(outcome = f$name, term = v, low_value = lo[v], high_value = hi[v],
             low = predict_burden(coef(f$m), lo, f$scale), high = predict_burden(coef(f$m), hi, f$scale),
             typical = predict_burden(coef(f$m), f$typical, f$scale),
             diff_low = quantile(diff, .025), diff_high = quantile(diff, .975), dec = f$dec)
}))))
lh$outcome <- factor(lh$outcome, levels = sapply(fits, `[[`, "name"))
print(lh[, c("outcome", "term", "low", "high", "diff_low", "diff_high")], digits = 3, row.names = FALSE)

value_label <- function(term, v) switch(term, temp = sprintf("%.1f °C", v), sal = sprintf("%.1f", v),
                                        curr_log2 = sprintf("%.0f cm/s", 100 * 2^v), sprintf("%.1f", v))
value_tex <- function(term, v) sub("°C", "\\\\textdegree C", value_label(term, v))
short <- c(temp = "Temperature", sal = "Salinity", curr_log2 = "Current speed", nbr_density = "Neighbour density")

# Table: low vs high with intervals for the difference (appendix)
rows <- unlist(lapply(levels(lh$outcome), function(o) {
  g <- lh[lh$outcome == o, ]
  c(sprintf("\\multicolumn{5}{l}{\\emph{%s}} \\\\", o),
    sprintf("%s & %s $\\rightarrow$ %s & %.*f & %.*f & %+.*f [%+.*f, %+.*f] \\\\", short[g$term],
            mapply(value_tex, g$term, g$low_value), mapply(value_tex, g$term, g$high_value),
            g$dec, g$low, g$dec, g$high, g$dec, g$high - g$low, g$dec, g$diff_low, g$dec, g$diff_high))
}))
writeLines(c("\\begin{tabular}{llccc}", "\\toprule",
             "Characteristic & Low $\\rightarrow$ high & Low & High & Difference [95\\% CI] \\\\", "\\midrule",
             rows, "\\bottomrule", "\\end{tabular}"), file.path(out, "low_high.tex"))

# ---------------------------------------------------------------------------
# 4. Figures
# ---------------------------------------------------------------------------
INK <- "#1f1f1d"; MUTED <- "#6b6a64"; LINE <- "#c9c7c0"; ACCENT <- "#2a78d6"
theme_thesis <- theme_minimal(base_size = 9) +
  theme(panel.grid.minor = element_blank(), panel.grid.major.y = element_blank(),
        panel.grid.major.x = element_line(colour = "#ecebe6", linewidth = .3),
        strip.text = element_text(colour = INK, hjust = 0, face = "bold"),
        axis.text = element_text(colour = MUTED), axis.title = element_text(colour = MUTED),
        legend.position = "bottom", legend.title = element_blank(), panel.spacing = unit(1.2, "lines"), plot.background = element_rect(fill = "white", colour = NA))

# Figure (main text): low vs high, one row per characteristic
lh$y <- factor(short[lh$term], levels = rev(short))
lh$low_lab <- paste0(mapply(value_label, lh$term, lh$low_value), "   ")
lh$high_lab <- paste0("   ", mapply(value_label, lh$term, lh$high_value))
p <- ggplot(lh, aes(y = y)) +
  geom_vline(aes(xintercept = typical), colour = MUTED, linetype = "dotted", linewidth = .4) +
  geom_segment(aes(x = low, xend = high, yend = y), colour = LINE, linewidth = 1.6, lineend = "round") +
  geom_point(aes(x = low, shape = "Low (10th percentile)"), size = 2.4, fill = "white", colour = ACCENT, stroke = .9) +
  geom_point(aes(x = high, shape = "High (90th percentile)"), size = 2.4, fill = ACCENT, colour = ACCENT) +
  geom_text(aes(x = low, label = low_lab), hjust = 1, size = 2.4, colour = MUTED) +
  geom_text(aes(x = high, label = high_lab), hjust = 0, size = 2.4, colour = MUTED) +
  scale_shape_manual(values = c("Low (10th percentile)" = 21, "High (90th percentile)" = 21),
                     breaks = c("Low (10th percentile)", "High (90th percentile)")) +
  guides(shape = guide_legend(override.aes = list(fill = c("white", ACCENT)))) +
  scale_x_continuous(expand = expansion(mult = .28)) +
  facet_wrap(~outcome, scales = "free_x") + labs(x = NULL, y = NULL) + theme_thesis
ggsave(file.path(out, "effects_low_high.pdf"), p, width = 7.4, height = 2.9, device = cairo_pdf)

# Figure (appendix): predicted burden across the range of each characteristic, others at the median
curves <- do.call(rbind, lapply(fits, function(f) do.call(rbind, lapply(vars, function(v) {
  grid <- seq(quantile(f$data[[v]], .01), quantile(f$data[[v]], .99), length.out = 60)
  do.call(rbind, lapply(grid, function(g) {
    x <- f$typical; x[v] <- g
    sims <- predict_burden(f$draws, x, f$scale)
    data.frame(outcome = f$name, term = short[v], x = if (v == "curr_log2") 100 * 2^g else g,
               fit = predict_burden(coef(f$m), x, f$scale), lo = quantile(sims, .025), hi = quantile(sims, .975),
               p10 = quantile(f$data[[v]], .1), p90 = quantile(f$data[[v]], .9))
  }))
}))))
curves$p10[curves$term == "Current speed"] <- 100 * 2^curves$p10[curves$term == "Current speed"]
curves$p90[curves$term == "Current speed"] <- 100 * 2^curves$p90[curves$term == "Current speed"]
curves$term <- factor(curves$term, levels = short)
curves$outcome <- factor(curves$outcome, levels = sapply(fits, `[[`, "name"))
p <- ggplot(curves, aes(x = x)) +
  geom_rect(data = unique(curves[, c("outcome", "term", "p10", "p90")]),
            aes(xmin = p10, xmax = p90, ymin = -Inf, ymax = Inf), inherit.aes = FALSE, fill = "#f1f0ec") +
  geom_ribbon(aes(ymin = lo, ymax = hi), fill = ACCENT, alpha = .18) +
  geom_line(aes(y = fit), colour = ACCENT, linewidth = .7) +
  facet_grid(outcome ~ term, scales = "free", switch = "both") +
  labs(x = "°C  |  salinity  |  cm/s  |  farm-equivalents", y = NULL) + theme_thesis +
  theme(strip.placement = "outside", strip.text.y.left = element_text(angle = 90, hjust = .5), axis.title.x = element_blank(),
        panel.grid.major.y = element_line(colour = "#ecebe6", linewidth = .3))
ggsave(file.path(out, "effect_curves.pdf"), p, width = 7.6, height = 4.2, device = cairo_pdf)

# Figure (appendix): where sites treat more or less than their characteristics predict.
# Per site: observed treatment weeks / predicted treatment weeks, summed over its years.
d$predicted <- fitted(treat)
res <- aggregate(cbind(treat_weeks, predicted, lat, lon) ~ site_nr, data = d,
                 FUN = function(x) c(sum = sum(x), mean = mean(x)))
res <- data.frame(site_nr = res$site_nr, observed = res$treat_weeks[, "sum"], predicted = res$predicted[, "sum"],
                  lat = res$lat[, "mean"], lon = res$lon[, "mean"])
res$ratio <- pmin(pmax(res$observed / res$predicted, 1 / 4), 4)  # capped at a quarter and four times
res <- res[order(abs(log(res$ratio))), ]                        # strongest deviations drawn on top
cat("\nSites treating more than twice / less than half the predicted:",
    sum(res$ratio >= 2), "/", sum(res$ratio <= .5), "of", nrow(res), "\n")
write.csv(res, file.path(out, "site_residuals.csv"), row.names = FALSE)
p <- ggplot(res, aes(lon, lat, colour = ratio)) +
  geom_point(size = 1.1) +
  scale_colour_gradient2(low = ACCENT, mid = "#d9d7d0", high = "#c8553d", midpoint = 0, trans = "log2",
                         breaks = c(.25, .5, 1, 2, 4), labels = c("≤ ¼", "½", "1", "2", "≥ 4"),
                         name = "Observed / predicted treatment weeks") +
  coord_quickmap() + labs(x = "Longitude (°E)", y = "Latitude (°N)") + theme_thesis +
  theme(legend.title = element_text(colour = MUTED, size = 8), legend.key.width = unit(1.2, "cm"),
        panel.grid.major.y = element_line(colour = "#ecebe6", linewidth = .3)) +
  guides(colour = guide_colourbar(title.position = "top"))
ggsave(file.path(out, "residual_map.pdf"), p, width = 5.2, height = 6.4, device = cairo_pdf)

# ---------------------------------------------------------------------------
# 5. Link to the cost model: where is the break-even burden exceeded?
# ---------------------------------------------------------------------------
# The cost model (run_breakeven.py, ../outputs/breakeven) gives, per simulated cycle (stockings from 2021
# at conventional sites) and strategy, the break-even burden: treatment weeks per year at which the
# strategy costs the same as a conventional cage. A treatment week there is a week with any reported
# treatment, as here. For each cycle, the regression gives the expected burden at that site
# (its characteristics in the years it is observed, average year effect).
be <- read.csv("../outputs/breakeven/breakeven_summary.csv")
pred_x <- function(row) predict_burden(coef(treat), row, 52)
site_pred <- sapply(split(d[vars], d$site_nr), function(x) mean(apply(x, 1, pred_x)))
be$predicted <- site_pred[as.character(be$locality_id)]
full <- subset(d, weeks_with_fish >= 26 & year >= 2024)
observed <- full$treat_weeks / full$weeks_with_fish * 52                # site-years with fish at least half the year
typical <- sapply(d[vars], median)
mu_typical <- pred_x(typical)
temp_at <- function(n) typical[["temp"]] + log(n / mu_typical) / coef(treat)[["temp"]]

# Censored cycles (conventional or the strategy stops reaching harvest before a break-even) are left
# out; a cycle without break-even within 30 treatment weeks counts as Inf, as in the break-even figure.
link <- do.call(rbind, lapply(split(be, be$scenario_id), function(g) {
  g <- g[is.na(g$censored_from), ]
  n <- ifelse(is.na(g$breakeven_weeks_per_year), Inf, g$breakeven_weeks_per_year)
  m <- quantile(n, 0.5, type = 1, names = FALSE)
  data.frame(scenario_id = g$scenario_id[1], cycles = nrow(g), breakeven_found = sum(is.finite(n)),
             median_breakeven = m, temp_threshold_at_median = if (is.finite(m)) temp_at(m) else NA,
             share_cycles_predicted_above = mean(g$predicted > n, na.rm = TRUE),
             share_siteyears_above_median = mean(observed > m))
}))
cat("\nTypical site:", round(mu_typical, 1), "treatment weeks per year at", round(typical[["temp"]], 1), "C\n")
print(link, digits = 3, row.names = FALSE)
write.csv(link, file.path(out, "breakeven_link.csv"), row.names = FALSE)
write.csv(be, file.path(out, "breakeven_cycles.csv"), row.names = FALSE)
