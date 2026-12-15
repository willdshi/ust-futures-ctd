---
title: "Probability-Weighted DV01 for CBOT Treasury Futures"
subtitle: "Weighting the deliverable basket by CTD probabilities"
author: William Shi
date: October 2026
geometry: margin=1in
numbersections: true
abstract: |
  The standard futures DV01 is the cheapest-to-deliver (CTD) bond's forward DV01 divided by its conversion factor, so it jumps whenever yields move far enough for another bond to become cheapest. Options on the futures already price the volatility that drives those switches. Weighting each deliverable bond by its probability of being cheapest at delivery, under a normal yield distribution scaled to the at-the-money option vol, gives a futures DV01 and key rate DV01s that change smoothly as yields move. For the December 2026 bond future (ZBZ6) on 23 October 2026, the probability-weighted DV01 is \$137.0k per bp per \$100mm, against \$126.0k from the CTD alone. After a 49bp sell-off the CTD-based figure jumps to \$174.2k; the probability-weighted figure rises smoothly to \$148.1k.
---

<!--
Figures: python scripts/writeup_figures.py (from data/results/light for 2026-10-23)
Build: pandoc docs/writeup.md -o docs/writeup.pdf --pdf-engine=xelatex --resource-path=docs
Numbers quoted are ZBZ6 on 2026-10-23 (light model) unless stated.
Reconciled with the other docs as of commit 15142a4 (2026-10-28). To reconcile again:
  1. Diff the other docs since that commit:
     git diff 15142a4..HEAD -- docs ':!docs/writeup.*' ':!docs/images'
  2. Check the write-up's claims and limitations against the diff.
  3. Where the model changed, re-run the quoted date and regenerate the figures (Figures above).
  4. Rebuild the PDF (Build above).
  5. Record the new commit here.
-->

*This is a personal research project. It is not investment advice, comes with no warranty, and its outputs should not be relied on for trading or risk management.*

# Delivery and the cheapest to deliver

CBOT Treasury futures call for delivery of \$100,000 face of any Treasury in a *basket* defined by remaining maturity on the first day of the delivery month. The model covers four contracts:

| Contract | Deliverable remaining maturity | Basket span |
|---|---|---|
| ZN (10-year) | 6.5 to 8 years (notes of original term up to 10 years) | about 1.5 years |
| TN (Ultra 10-year) | 9 years 5 months to 10 years | about 0.6 years |
| ZB (T-bond) | 15 to under 25 years | about 10 years |
| UB (Ultra bond) | 25 years and over | about 5 years |

Conversion factors put bonds of different coupon and maturity on a common footing: the **conversion factor** $\text{CF}_i$ is bond $i$'s price per \$1 face at a 6% yield. A short delivering bond $i$ receives the invoice price

$$\text{invoice}_i = F \cdot \text{CF}_i + \text{accrued}_i,$$

where $F$ is the futures price. The short buys the bond at its forward price $P_i$ and receives $F \cdot \text{CF}_i$, so it delivers the bond with the lowest **converted price** $P_i / \text{CF}_i$: the **cheapest to deliver** (CTD). The futures price converges to that minimum at delivery and trades close to it before:

$$F \approx \min_i \frac{P_i}{\text{CF}_i}.$$

The future therefore behaves like the CTD scaled by its conversion factor, and its DV01 is approximately the CTD's forward DV01 divided by its CF, for as long as the CTD stays the same bond.

# The quality option and switch points

Conversion factors price every bond at a 6% yield, so if every bond in the basket yielded exactly 6%, every converted price would be 100 and no bond would be cheapest. Away from 6% the factors stop equalising the bonds:

- **Yields above 6%:** high-duration bonds (long maturity, low coupon) lose the most value and become CTD.
- **Yields below 6%:** low-duration bonds become CTD.

Coupons and curve shape shift these boundaries, but the rule of thumb holds. Which bond is cheapest therefore depends on the level of yields, and the short's right to choose is an option: the **quality option**. Converted forward prices fall as yields rise, at rates set by duration, so their lines cross. The futures price follows the lowest of them (the envelope), and each point where the lowest line changes bond is a **switch point**. Figure 1 shows ZBZ6. In price (top), the envelope steepens at each switch in a sell-off as longer bonds take over, but the converted prices are so close that the switches are hard to see. Measured against the cheapest bond (bottom), the envelope is the zero line and a switch point is where another bond's line comes down to meet it.

![ZBZ6, 2026-10-23: converted forward price of each bond that is cheapest somewhere within ±100bp, against a parallel shift in forward yields. Top: in points, with the envelope (the futures price) in blue. Bottom: in 32nds above the cheapest bond. Labels name the CTD in each region; the 2.25% of August 2049, CTD for under 2bp around +47bp, is unlabelled. Dotted lines: switch points. Shaded band: $\pm 1\sigma$ of the move to delivery.](images/zbz6-envelope-2026-10-23.png){width=90%}

The quality option matters most when:

- **The basket is wide.** Durations then differ widely, so a switch moves the futures DV01 a lot. ZB's basket spans 15 to 25 years of maturity. TN's is under a year wide, and UB's switches are between 30-year bonds of similar duration, so both stay stable. ZN is in between; its basket narrowed from 6.5–10 years to 6.5–8 years from the September 2023 contract.
- **Yields are near 6%.** Converted prices bunch together, so small moves reorder them and switch points sit close to the current yield level.

ZBZ6 at the end of October 2026 shows both effects. Its basket has 59 bonds maturing between 2042 and 2051. With forward yields around 5.4%, the CTD is mid-basket: the 4.625% of November 2044. Table 1 lists the switch points, the CTD beyond each, and two estimates of the probability of reaching it by option expiry (Section 4).

- The next switch, to a longer bond, is 4bp of sell-off away. Both estimates put the probability of crossing it by option expiry at about 45%.
- Five switches lie within 50bp on the sell-off side, each to a longer, lower-coupon bond. Two lie within 40bp on the rally side.
- The option-implied standard deviation of the yield move to delivery is about 46bp.
- Today's CTD has a 25% chance of still being cheapest at option expiry in late November (digitals), and about 15% at delivery at the end of December (normal model).

| Switch (bp) | Futures price $K_k$ | CTD beyond the switch | Digital | Normal | Gap |
|-------:|----------:|------------------:|------:|------:|-----:|
| $-39.6$ | 112.34 | 4.75% Nov 2043 | 7.3% | 8.9% | $-1.6$ |
| $-14.2$ | 109.06 | 4.625% May 2044 | 29.2% | 31.4% | $-2.2$ |
| $+3.8$ | 106.78 | 4.875% Aug 2045 | 45.8% | 44.9% | $+0.9$ |
| $+16.8$ | 105.14 | 2.875% Aug 2045 | 27.4% | 28.4% | $-1.0$ |
| $+34.0$ | 102.80 | 2.25% Aug 2046 | 10.8% | 12.3% | $-1.5$ |
| $+46.6$ | 100.98 | 2.25% Aug 2049 | 4.7% | 5.6% | $-0.9$ |
| $+48.3$ | 100.71 | 1.375% Aug 2050 | 4.7% | 5.0% | $-0.3$ |
| $+126.1$ | 88.21 | 1.25% May 2050 | 1.6% | 0.0% | $+1.6$ |

: ZBZ6 switch points, 2026-10-23. Probability of the futures price passing each switch point by option expiry (20 November): from put and call spreads (digital), and from the normal model at the at-the-money vol with the width to option expiry (29bp). Gap in percentage points. Futures settlement: 107.25.

Each switch changes the bond the future tracks, and with it the futures DV01 and its split across maturities. A risk number based on today's CTD alone jumps at every switch point.

# The CTD-based measure

The standard approach treats the future as its CTD: the futures DV01 and key rate DV01s are the CTD's forward DV01 and key rate DV01s divided by its conversion factor. Many vendor risk systems and dealer risk runs report futures risk this way by default. It is simple and transparent, and right while the CTD is stable: for TN, usually for UB, and for ZB when yields are far from 6%. Near a switch it fails in three ways:

- **The DV01 jumps.** ZBZ6's CTD-based DV01 on 23 October 2026 is \$126.0k per bp per \$100mm. A 47bp sell-off moves the CTD to a longer bond and the DV01 to \$154.4k; 2bp further, it is \$174.2k.
- **Key rate exposure jumps between tenors.** At each switch, risk moves from one key rate to another; for ZB, from 15 years to 20 and 25 years. A curve hedge built on today's CTD is wrong on both sides of a switch.
- **It ignores what the market prices.** Options on the future put a 75% chance on today's ZBZ6 CTD being replaced by option expiry (digitals), and about 85% by delivery (normal model). The CTD-based measure gives that a weight of zero until the switch happens.

<!-- TODO: option-adjusted vendor measures: mention only with a citation. -->

The method below replaces "the CTD" with every deliverable bond, each weighted by its probability of being cheapest at delivery.

# Method

The model runs at the end of each day on public data (Treasury prices, conversion factors, SOFR and the Treasury par curve) and CME's futures and option settlements, bought daily from a commercial data vendor for a few dollars a year. It has four steps.

**1. Forward prices.** Each deliverable bond is priced forward to delivery at term repo built from the SOFR futures strip, and divided by its conversion factor. Delivery is assumed on the last day of the month when carry is positive (for ZBZ6, 31 December 2026) and on the first day when it is negative.[^carry]

[^carry]: The sign is that of the basket's probability-weighted carry, $\sum_i p_i\,(C_{i,\text{first}} - C_{i,\text{last}})$, where $C_{i,\text{first}}$ and $C_{i,\text{last}}$ are bond $i$'s converted forward prices on the first and last delivery days and $p_i$ is its probability of being CTD from the digitals, at option expiry. The normal model can't supply these weights: its width runs to the delivery date being chosen, which would make the rule circular. Following today's CTD alone would flip the date each time two bonds of opposite carry trade places, as ZN's did 13 times between September and October 2026.

**2. Switch points.** Every bond's forward yield is shifted in parallel by $z$ basis points and each bond is repriced. The envelope $E(z) = \min_i P_i(z)/\text{CF}_i$ is the model's futures price at delivery; the switch points $z_k$, where the minimising bond changes, are found exactly by root-finding. Each switch point is also expressed as a futures price, recentred on the market settlement:

$$K_k = F_\text{market} + E(z_k) - E(0).$$

**3. Switch probabilities.** The probability of reaching each switch point is estimated two ways, both from CME's option settlements. The normal model drives every risk number; the digitals are a check on it that keeps the skew.

- *Normal model.* The at-the-money price vol is converted to a yield vol with the CTD's DV01, $\sigma_y = \sigma_\text{price} / (\text{DV01}_\text{CTD}/\text{CF}_\text{CTD})$. Scaled to delivery, it gives the width of the yield distribution, $S = \sigma_y\sqrt{T}$ (46bp for ZBZ6), and the probability of passing switch point $k$ is
  $$Q_k = \Phi\!\left(-\frac{|z_k|}{S}\right).$$
  This ignores skew, but it is smooth and gives the full distribution of yields at delivery that the risk step needs. Scaling to delivery assumes the vol to option expiry holds for the weeks after it, which no option on the contract covers.
- *Digitals from option settlements.* The slope of put prices across strikes, divided by the discount factor, is the risk-neutral probability that the futures price finishes below the strike (Breeden and Litzenberger, 1978); a spread between neighbouring strikes is its finite-difference estimate. With the listed strikes either side of $K_k$,
  $$P(F < K_k) \approx \frac{\text{Put}(K_\text{hi}) - \text{Put}(K_\text{lo})}{K_\text{hi} - K_\text{lo}} \cdot \frac{1}{\text{DF}},$$
  where $\text{DF}$ is the discount factor to expiry; calls are used on the rally side. This needs no option pricing model of its own and keeps the skew in the settlements. It is noisy: premiums settle in 64ths, so a single put spread is uncertain by up to about 3 percentage points. It also gives the probability at option expiry (20 November for ZBZ6), not at delivery, and can't be moved to a shifted yield level, so it doesn't feed the DV01, key rate DV01s or profile. Differences of successive digitals give each bond's probability of being CTD at expiry, which the report publishes and the delivery-date rule uses (footnote 1).

Where the two agree at the same horizon, skew matters little; the gap between them measures what the option smile adds.

All option inputs are CME settlement prices, which CME sets from its implied-vol skew whether or not a strike traded: they are option-implied, not traded prices. The report shows which strikes behind each estimate traded that day: for ZB and ZN nearly all did, for UB and TN most did not (Section 8).

**4. Risk.** Yields at delivery are taken as normal around today's forwards, $z \sim N(0, S^2)$, with the width $S$ from the normal model. At each $z$, the futures DV01 is the DV01 of the bond cheapest there, divided by its conversion factor and evaluated at the shifted yields. The model's futures DV01 is its expectation over the distribution:

$$\text{DV01}_F = \mathbb{E}\left[\frac{\text{DV01}_{\text{CTD}(z)}(z)}{\text{CF}_{\text{CTD}(z)}}\right].$$

Each bond therefore counts in proportion to its probability of being CTD, at the yields where it would be. This equals the sensitivity of the expected futures price at delivery to a parallel shift in yields. Key rate DV01s are averaged the same way, from tent-shaped bumps to the Treasury par curve at 2, 5, 7, 10, 15, 20, 25 and 30 years. For the duration profile, the centre of the distribution is moved from $-100$ to $+100$bp and everything is recomputed, including the switch probabilities, with $\pm1\sigma$ and $\pm2\sigma$ marked.

**Scope.** The model deliberately has no futures fair value and no implied repo, and does not value the end-of-month or wildcard delivery options. Every bond is funded at general collateral repo.

# Results, 23 October 2026

## ZBZ6

Figure 2 is the main output: the futures DV01 across parallel shifts in yields, probability-weighted (blue) and CTD-based (grey). DV01s are per bp per \$100mm.

- **Today:** \$137.0k probability-weighted, against \$126.0k CTD-based. The model is higher because the next switch, to a longer bond, is only 4bp of sell-off away and about 45% likely to be crossed by option expiry; it already counts the duration the future would gain there.
- **Within $\pm1\sigma$ (46bp):** the probability-weighted DV01 moves smoothly between \$134.2k and \$147.5k. The CTD-based figure steps through six bonds over the same range, and within 3bp past $+1\sigma$ jumps from \$142.6k to \$174.2k.
- **At $\pm2\sigma$:** the gap narrows. At $-2\sigma$ almost all the probability is on one bond and the two agree (\$139.7k against \$139.0k). At $+2\sigma$ the CTD-based figure is the higher one (\$158.9k against \$152.1k), because the model still weights the shorter bonds a rally back would restore.
- **Minimum:** the probability-weighted DV01 is lowest about 35bp below today's yields. In a rally, each bond's own DV01 rises, but the CTD moves to shorter bonds; near today's level the second effect wins.

![ZBZ6 DV01 profile, 2026-10-23. Top: futures DV01 across parallel shifts in basket forward yields, probability-weighted (blue, with the band for vol ±10%) and CTD-based (grey). Bottom: share of DV01 at each key rate.](images/zbz6-dv01-profile-2026-10-23.png){width=90%}

![ZBZ6 key rate DV01 change from today at $\pm 1\sigma$ and $\pm 2\sigma$, 2026-10-23: probability-weighted (bars) and CTD-based (dashes).](images/zbz6-krd-change-2026-10-23.png){width=90%}

**Key rates.** The key rate split matters as much as the total (Figure 2, bottom; Figure 3).

- Today the CTD, the 4.625% of November 2044, has no 25-year exposure: \$53.3k at 15 years and \$75.7k at 20 years. The model puts \$29.4k at 25 years, because the bonds a sell-off would make cheapest mature in 2045 to 2050.
- After a $+1\sigma$ sell-off, the CTD-based split has \$171.1k at 20 years and still nothing at 25 years; the model has \$93.1k at 25 years and \$70.9k at 20 years.

A curve hedge sized on the CTD alone would miss the long end in a sell-off, then overcorrect when the CTD finally switches.

**Probability estimates.** Table 1 compares the two estimates at each switch point. For a like-for-like comparison, its normal model uses the width to option expiry (29bp), not to delivery. Within $\pm1.5\sigma$ the two agree to about 2 percentage points, inside the noise of a single put spread. The only real gap is in the far wing: the switch at $+126$bp is more than $4\sigma$ away at the width to option expiry, where the normal model gives nothing and the option settlements still price 1.6%. That is skew, but at that distance it rests on how CME extrapolates its settlement curve, so it is only indicative.

## TN and ZN

**TN** is the contract least prone to switching. Its December basket has two notes, three months apart in maturity: the 4.375% of May 2036 (the CTD) and the 4.625% of August 2036. The one switch point is 78bp of sell-off away ($1.7\sigma$), and the two notes' durations barely differ, so the probability-weighted and CTD-based DV01s nearly coincide (Figure 4). The DV01 falls steadily, from \$88.5k at $-2\sigma$ to \$75.3k at $+2\sigma$, through the notes' own convexity alone. For TN the CTD-based figure is the right answer.

![TNZ6 DV01 profile, 2026-10-23: a two-note basket with one distant switch point; the probability-weighted and CTD-based DV01s nearly coincide.](images/tnz6-dv01-profile-2026-10-23.png){width=75%}

**ZN** sits in between, and shows the shape the quality option gives a duration profile. Its December basket has 10 notes maturing between June 2033 and November 2034. With forward yields near 4.9%, well below 6%, the CTD is one of the shortest notes, the 3.875% of August 2033. It is nearly tied with the 4.5% of August 2033, which matures two weeks later and takes over after only 4.5bp of rally, so the digitals give the CTD only about a 55% chance of remaining CTD at option expiry. That switch hardly matters for risk, since the two notes have almost the same duration. The one that matters is 72bp of sell-off away ($1.4\sigma$), to the 3.875% of August 2034, a year longer. In a sell-off the notes' convexity lowers the DV01 and the growing chance of a switch to the longer note raises it, so the probability-weighted DV01 is U-shaped (Figure 5): lowest at \$61.1k about 15bp above today's yields, rising to \$64.0k at $-2\sigma$ and \$62.5k at $+2\sigma$. The CTD-based figure instead keeps falling, to about \$58.1k, then jumps by about \$7k (13%) at the switch.

![ZNZ6 DV01 profile, 2026-10-23: the probability-weighted DV01 is U-shaped, as convexity lowers it in a sell-off and the chance of a switch to a longer note raises it.](images/znz6-dv01-profile-2026-10-23.png){width=75%}

# Validation

- **Bond math.** Every price, yield, accrued interest and DV01 comes from one hand-written street-convention pricing function. Price–yield round trips agree to $10^{-10}$, and prices match QuantLib, used only as an independent test.
- **Conversion factors and baskets.** Conversion factors from CME's formula match every row of CME's published tables collected so far. Baskets are rebuilt from the eligibility rules and checked against the same tables, which start in December 2023. Unit tests cover a note crossing the 2023 ZN grade change and a bond crossing the 25-year boundary between ZB and UB.
- **Mechanics.** Switch points are tested on a two-bond basket with a known answer. On a flat 6% curve every converted price is close to 100. The probability-weighted DV01 matches the slope of the expected envelope computed by finite differences.
- **Probabilities.** The two independent estimates agree within the noise of the option settlements (Table\ 1). Where the same day's options are available from two sources, CME's daily bulletin and a commercial data history, they give the same vol and DV01; only far-wing probabilities differ, by up to a percentage point.

**Not yet done: a historical backtest.** The real test of the probabilities is calibration: bonds given a 30% chance of being CTD should turn out to be CTD about 30% of the time. The plan is to run the model over past delivery cycles with large moves, such as the 2022–23 sell-off, and score its probabilities against the bond actually cheapest at delivery with a Brier score and a reliability plot, contract by contract.

# Further work

**Yield betas.** The model shifts every forward yield by the same amount. In practice yields across a 10-year basket don't move one-for-one: the curve tends to steepen or flatten as its level changes. One option is to regress yield changes at each published tenor on one reference yield per contract (the 20-year for ZB), and move each bond by its own beta, interpolated at its maturity. Betas would be re-estimated daily, so the DV01 series doesn't jump when they are refitted; shrunk slightly towards 1; and also estimated on sell-off days alone, in case those differ. Switch points depend on differences in beta between bonds: for ZB, a beta error of 0.03 moves a switch 30bp away by about 1bp. Residual curve noise the betas don't explain also widens the probabilities around closely spaced switch points.

**The option smile.** The normal model uses one at-the-money vol and ignores skew. A replacement would fit a normal SABR smile to each option expiry and take the probabilities from the fitted curve's slope across strikes. This gives one consistent distribution for every switch point, with skew and non-negative tail probabilities. Unlike the digitals, it also gives a density, so the DV01 profile and key rate DV01s would reflect the skew too. The distribution would be extended from option expiry to delivery by adding normal yield moves over the remaining time, and the raw put-spread digitals would become the check on the fit. Far wings need care: when far out-of-the-money options are priced rich or at their minimum tick, the fitted tails come out too fat.

**An interest rate model.** One factor can't represent slope moves independent of the level, yet for a basket spanning 15 to 25 years, slope moves alone can cause a switch. A two-factor model of the curve (or a full term structure model), calibrated to the options, would price those switches directly. It would give probabilities at delivery rather than at option expiry, and is the route to valuing the end-of-month and wildcard options and a futures fair value, all out of scope today.

The futures themselves could help calibrate such a model. A futures price sits below the cheapest converted forward price by the value of the short's delivery options, and the quality option's share of that value depends on how likely the curve is to steepen or flatten enough to cause a switch. Across contracts and over time, futures prices therefore carry information about slope volatility, and about how slope moves with the level of yields, that options on the level alone don't reveal. The obstacle is special repo. A futures price also depends on the repo rate of the likely CTD, which is lower when that bond is special. Repo on a specific bond trades bilaterally between dealers, so the special repo rates the market expects for the CTD are not generally available, and there is no free daily history by bond; the model therefore funds every bond at general collateral. With the CTD repo rate as an extra degree of freedom, a slope signal can't be cleanly determined from a futures settlement price.

**Bond-specific spreads.** Individual bonds trade rich or cheap to the curve. The model prices each bond from its own price and funds all of them at general collateral repo. A few basis points of richness, or special repo on one bond, can move a switch point. Modelling spreads as mean-reverting, and adding bond-specific repo where a data source exists, would address this.

# Other limitations

- **The probabilities are risk-neutral.** They come from option prices, which include a risk premium, so they are the market's pricing of a switch, not a forecast of one.
- **Free prices are imperfect.** Treasury's published end-of-day prices are rounded and aren't struck at the same moment as the futures settlement. A few ticks of noise can move a switch point by a basis point or two.
- **The digitals stop at option expiry.** For ZBZ6 that is 20 November, six weeks before delivery on 31 December. With less time for yields to move, their probabilities are less spread out than at delivery and lean toward today's CTD; this matters most for the delivery-date choice they feed. A smile fitted and extended to delivery (Further work) would remove the mismatch.
- **UB and TN options are thin.** Few of their strikes trade on a given day, so their probabilities, and often their at-the-money vol, rest on CME's settlement curve rather than that day's trades.

# References {-}

Breeden, D. T. and Litzenberger, R. H. (1978). Prices of state-contingent claims implicit in option prices. *Journal of Business*, 51(4), 621–651.
