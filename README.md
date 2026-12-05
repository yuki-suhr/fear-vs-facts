# ✈️ Fear vs. Facts: Is US flying getting more dangerous?

**Live site:** https://yuki-suhr.github.io/fear-vs-facts/ (updates every Monday)

After the January 2025 DCA midair collision, air-safety news and public attention exploded. As a former flight attendant at O'Hare, I watched passengers get scared by every tire blowout on the news. This project asks: **did the real risk go up, or just the attention?**

## Key findings (1996–2025, NTSB data)
| Finding | Number |
|---|---|
| All US aviation accidents | **−43%** (2,013 → 1,156 a year) |
| Fatal accidents | **−56%** (374 → 166) |
| Years with zero US airline deaths | **13 of 30** |
| 2025 US airline deaths | **81**, the most since 2001 (DCA midair + UPS 2976) |
| Public attention, Feb 2025 | **~4x** normal (Wikipedia views) |

**Bottom line:** flying keeps getting safer over decades. 2025 was a real but rare spike, and attention jumped far more than the number of events.

## Fact check: "DEI pilots" caused the DCA crash?
No. The NTSB (Jan 2026) found the crew qualified and rested. Probable cause included an FAA helicopter route too close to the runway approach and air traffic control failures.

## Global mysteries (outside NTSB's US data)
| Year | Flight | Deaths | Status |
|---|---|---|---|
| 2014 | Malaysia MH370 | 239 | Never found (latest search ended Mar 2026) |
| 2014 | Malaysia MH17 | 298 | Shot down (Russian Buk missile) |
| 2016 | EgyptAir 804 | 66 | Cause disputed: fire vs bomb |
| 2022 | China Eastern 5735 | 132 | No final report; fuel cut off in cruise |
| 2025 | Air India 171 | 260 | Fuel switches cut off after takeoff; final report pending |

## How it works
| Step | Tool |
|---|---|
| Download official NTSB accident database | Python, mdbtools |
| Clean + aggregate by year/month | pandas |
| Public attention (Wikipedia page views) | Wikimedia API |
| Latest airline-incident headlines | GDELT news API |
| Auto-update weekly | GitHub Actions |
| Website + charts | GitHub Pages, Chart.js |

## Limits
- Counts, not rates per flight (flight volume grew over 30 years, so true risk fell even more).
- NTSB adds recent reports with a delay, so the latest months undercount.
- 2001 includes the four 9/11 hijacked flights.

## Run it yourself
```
pip install pandas && sudo apt-get install mdbtools
python scripts/build_data.py
python -m http.server   # open http://localhost:8000
```
