# UST Futures CTD

This project models the interest-rate risk of CBOT Treasury futures, accounting for the possibility that the cheapest-to-deliver (CTD) bond changes before delivery. At the end of each day it estimates the probability that each deliverable bond will be CTD, and from those probabilities computes futures DV01s and key rate DV01s. It covers the 10-year (ZN), Ultra 10-year (TN), T-bond (ZB) and Ultra bond (UB) contracts.

A Treasury futures contract can be settled with any bond in a defined maturity range, and the short chooses which one to deliver. The futures price therefore tracks the bond that is cheapest to deliver, and the contract takes on that bond's duration. The standard futures DV01 is the forward DV01 of today's CTD divided by its conversion factor. It is accurate while the CTD stays the same, but jumps when yields move far enough for another bond to become cheapest, and gives no indication beforehand that a change is close.

This model instead weights the deliverable bonds by their probability of being CTD at delivery, using the volatility implied by options on the futures. The resulting DV01s change smoothly as yields move, and show how much duration a position would gain or lose, and at which maturities, in a rally or sell-off.

**[Sample report](https://willdshi.github.io/ust-futures-ctd/)** · **[Model write-up (PDF)](docs/writeup.pdf)** · **[Design specification](docs/design.md)**

## Outputs

For each contract and date:

- **CTD probabilities** for the bonds in the delivery basket.
- **Futures DV01 and key rate DV01s**, probability-weighted and CTD-based, per $100mm notional.
- **Duration profile**: both measures recomputed across parallel yield shifts of at least ±100bp, with ±1σ and ±2σ marked.
- **Switch points**: the yield shift and futures price at which the CTD changes, and the distance to the nearest in bp and in standard deviations.

### Example: ZBZ6 on 2026-10-23

![ZBZ6 DV01 profile on 2026-10-23: the probability-weighted futures DV01 changes smoothly across yield shifts while the CTD-based DV01 jumps at each switch, with the key rate split below](docs/images/zbz6-dv01-profile-2026-10-23.png)

*Top: futures DV01 across parallel yield shifts, probability-weighted (blue) and CTD-based (grey). Bottom: share of DV01 at each key rate.*

| Parallel yield shift | Probability-weighted DV01 | CTD-based DV01 |
|---|---:|---:|
| −2σ | $139.7k | $139.0k |
| Unchanged | $137.0k | $126.0k |
| +49bp (just past +1σ) | $148.1k | $174.2k |
| +2σ | $152.1k | $158.9k |

DV01s are per bp per $100mm notional; 1σ to delivery is about 46bp. The nearest switch is 4bp of sell-off away, to a longer bond. The probability-weighted DV01 already reflects the duration that switch would add, while the CTD-based figure changes only once it happens.

The effect is largest for contracts with a wide basket, such as ZB (15 to 25 years of remaining maturity), and when yields are near the 6% conversion factor yield, where small moves change which bond is cheapest. It is small for TN, whose basket spans less than a year.

## Method

1. **Forward prices.** Each deliverable bond is priced forward to the implied delivery date at term repo built from one-month SOFR futures, then divided by its conversion factor. The lowest converted price identifies the CTD.
2. **Switch points.** All forward yields are shifted in parallel, and the shifts at which the CTD changes are found by root-finding.
3. **Probabilities.** Two estimates are made from CME option settlements:
   - *Normal model:* yields at delivery are normally distributed around the forwards, with the width set by at-the-money implied vol. This drives every risk figure.
   - *Digitals:* put and call spreads around each switch point give the probability of passing it by option expiry, including skew. These serve as a cross-check and set the weights for choosing the implied delivery date.
4. **Risk.** The futures DV01 is the expected DV01 of the bond that is CTD at each yield level, divided by its conversion factor. Key rate DV01s are weighted the same way, using tent-shaped bumps to the Treasury par curve at 2, 5, 7, 10, 15, 20, 25 and 30 years. The profile repeats the calculation at each shifted yield level.

Bond pricing, yields, accrued interest, conversion factors and forwards are implemented directly in this repository. Tests check them against QuantLib and CME's published conversion factor tables.

## Scope and limitations

The model is intended for monitoring duration exposure, not relative value trading. It does not produce a futures fair value or implied repo, and does not value the end-of-month or wildcard delivery options.

- **One factor.** Forward yields move in parallel, so switches caused by changes in curve slope are not captured.
- **No skew in the risk figures.** The normal model uses a single at-the-money vol.
- **Option-implied, not traded.** CME sets a settlement price for every strike, traded or not. The report shows which strikes traded; for TN and UB, most of those used usually did not.
- **General collateral repo for every bond.** Specialness is not modelled.
- **No historical backtest yet.** The probabilities have not been scored against realised CTDs.

The [write-up](docs/writeup.pdf) and [design §9](docs/design.md#9-known-limitations) cover these in more detail. Planned work is in the [roadmap](docs/roadmap.md).

## Data

All inputs are free and public except CME futures and option settlements, which come from a small paid Databento feed.

| Data | Source |
|---|---|
| Bond prices and security terms | TreasuryDirect, Fiscal Data |
| Treasury par yield curve | U.S. Treasury |
| SOFR | New York Fed |
| Futures and option settlements | Databento |
| Conversion factors and delivery baskets | CME Group public FTP server |

Files are stored exactly as downloaded, keyed by as-of date, and the model reads only from this local store, so past dates can be rerun reproducibly. Sources, coverage and store layout are documented in [docs/data.md](docs/data.md).

**Market data is not included in this repository.** Data from CME, Databento and other providers is licensed and cannot be redistributed. Running the model requires collecting your own store.

## Installation

Requires conda; the environment uses Python 3.13.

```
conda env create -f environment.yml
conda activate ctd
pip install -e . --no-deps
```

Collecting CME settlements also requires a Databento account, with its API key in the `DATABENTO_API_KEY` environment variable. Downloads are billed to that account.

## Usage

To collect data, run the model and build the report for one date:

```
ctd fetch --asof 2026-10-28                         # download the date's source files to ./data
ctd fetch --asof 2026-10-29 --source nyfed_rates    # SOFR for the 28th, published the next day
ctd derive                                          # build the derived tables
ctd run --asof 2026-10-28                           # run the model; results saved to ./results
ctd report --asof 2026-10-28                        # build the HTML report in ./output
```

The daily Databento source starts on 2026-10-26; earlier dates need a separate backfill. `ctd history --from <date> --to <date>` runs the model over a range of stored dates, and `ctd <command> --help` lists each command's options.

To run the tests that need no downloads:

```
pytest -m "not network and not slow"
```

## Documentation

| Document | Contents |
|---|---|
| [Write-up (PDF)](docs/writeup.pdf) | Method, results for one date, and limitations |
| [Design](docs/design.md) | Model specification and the reasons for each design choice |
| [Outputs](docs/outputs.md) | Published charts, tables and conventions |
| [Data](docs/data.md) | Sources, storage, derived tables and known data issues |
| [Operations](docs/operations.md) | Scheduled daily run and publishing |
| [Roadmap](docs/roadmap.md) | Completed and planned work |
| [Open questions](docs/open-questions.md) | Unresolved modelling choices |

## Disclaimer

This is a personal research project. It is not investment advice, comes with no warranty, and its outputs should not be relied on for trading or risk management.

## License

MIT; see [LICENSE](LICENSE). The license covers the code and documentation in this repository, not the market data the model reads.
