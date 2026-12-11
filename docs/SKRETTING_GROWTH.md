# Growth model: Skretting SGR formula

Potential growth is Skretting's own growth model, received as Python code from Marat Kashafutdinov, Skretting, after the meeting of 7 December 2026 ("SGR per day. Weight in grams and temperature in celcius."). The code is archived unchanged in `docs/sources/skretting_sgr_model.txt` (sha256 in the JSON below); its coefficients are in `data/growth/skretting_sgr_formula.json`. It replaces the Skretting (2012) table reproduced by Havbrukslare (NMBU), used from 5 October 2026 to 8 December 2026 (user decision 2026-12-08); the table files remain in `data/growth/` and `docs/sources/` for provenance and are no longer read by the model.

## Equations

With x = ln W (W in g) and u = T - 13 (T in C), the specific growth rate in percent per day is

`SGR(W, T) = (sum_k c_k x^i_k u^j_k)^2 - 0.1`

with the 17 terms of the JSON file (a polynomial of degree 3 in x and 4 in u). SGR is read by its standard definition (modelling assumption): over seven daily steps at the weekly mean temperature T of the strategy's depth band,

`U[0] = W; U[d+1] = U[d] * (1 + SGR(U[d], T)/100)` (SGR is a daily compound rate, Skretting's definition); potential weekly gain `G0 = U[7] - W`.

Reading the rate as a simple daily percentage instead changes the days from 200 g to 5 kg by about two.

Temperature limits (modelling assumption, `growth_temperature_min_c` = 1, `growth_temperature_max_c` = 20 in ModelConfig, the range of the former table): the polynomial falls to zero or below under about 1 C and at about 22 C and rises again above 22 C, which is a property of the fit, not of the fish. Outside 1-20 C the rate at the nearest limit is used and the week is flagged (`growth_temperature_outside_range`). No weight range was given; the rate falls with weight at every temperature from 2 to 20 C up to at least 7 kg (at 1 C it rises slightly above 4 kg, by less than 0.01 % per day).

Compared with the 2012 table the formula grows fish faster in cold water and much slower above about 16 C: at 200 g, 1.13 against 0.98 % per day at 6 C, 1.82 against 2.07 at 14 C and 1.28 against 2.05 at 18 C. At constant temperature 200 g to 5 kg takes 553 days at 6 C (table 650), 374 at 10 C (390) and 347 at 14 C (320).

Growth after treatment: the treated share q of the previous week loses the share `-delta/2.8` of this week's growth, where delta is the TGC change in the seven days after treatment and 2.8 the baseline TGC of Walde et al. (2023, Table 2):

`rho = 1 - q_prev * min(1, max(0, -delta_prev / 2.8))`

Fasting: treatment fasting d applies to the treated share q, operation fasting h (split, transfer, harvest) to all fish, with maximal overlap:

`R = (1-q) * max(0, 1-h/7) + q * max(0, 1-max(d,h)/7)`; actual gain `G0 * rho * R`.

Code: `src/aquaculture_model/growth.py` (`daily_growth_percent`, `potential_gain`, `growth_retention`); full specification in `docs/Naveide_mathematical_model.docx`, Section 3.

## Feed decision

**FCR = 1.25** for every strategy, a provisional shared assumption. The feed columns (FFbio) of the retired 2012 table were never used.

Feed equals FCR times biomass gain on the fish alive at the start of the week. It does not affect growth, survival or harvest timing.
