# F0-S3 spike: NASA C-MAPSS data and licence

**Date:** 2026-12-11 · **Backlog:** F0-S3 · **Assumption:** A-0003 · **Question:** Q-003

## Findings
- The dataset is listed as **"CMAPSS Jet Engine Simulated Data"** on data.gov / data.nasa.gov with access level **public** and a download at `https://data.nasa.gov/docs/legacy/CMAPSSData.zip`.
- **No licence is stated** on the catalogue page. Works created by US federal employees are generally not subject to US copyright, but the page does not say so and the position outside the US is not stated. This is a legal question, so it is escalated (Q-003) rather than assumed.
- Requested reference (from the catalogue page): A. Saxena, K. Goebel, D. Simon, N. Eklund, "Damage Propagation Modeling for Aircraft Engine Run-to-Failure Simulation", *Proc. 1st Int. Conf. on Prognostics and Health Management (PHM08)*, Denver, CO, 2008.
- A separate catalogue entry, "C-MAPSS Aircraft Engine Simulator Data", refers to the **simulator software**, which is currently non-public and under review. P3 needs only the dataset, not the simulator.

## Not done
- **Download.** `data.nasa.gov` is not reachable from this build environment. The data must be fetched locally or in CI, then stored through DVC (`data/raw/` is git-ignored). Record the SHA-256 of `CMAPSSData.zip` on first download.

## Draft attribution text (for the P3 README and UI footer)
> Data: NASA Prognostics Center of Excellence, "CMAPSS Jet Engine Simulated Data", via data.nasa.gov. Saxena, A., Goebel, K., Simon, D., Eklund, N. (2008), *Damage Propagation Modeling for Aircraft Engine Run-to-Failure Simulation*, PHM08. Simulated turbofan data; no claims about real engines or any sector.

## Sources
- https://catalog.data.gov/dataset/cmapss-jet-engine-simulated-data
- https://data.nasa.gov/dataset/c-mapss-aircraft-engine-simulator-data
