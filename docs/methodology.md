# Statistical & Index Calculation Methodology

## 1. Data Preprocessing & Cleaning
All raw observations are retained in `fare_observations` for auditability. Each cleaning run checks:
- **Missing Values:** Verifies presence of `origin_airport`, `destination_airport`, `route_code`, `travel_date`, `fare_amount`, `currency`, and `airline`.
- **Fare & Currency Validation:** Rejects non-positive, non-finite, or out-of-range fares and checks expected currency (`INR` for India domestic market).
- **Duplicate Detection:** Retains the earliest observation per `(source_type, fingerprint)` and flags subsequent copies as `duplicate`.
- **Outlier Detection:**
  - **Tukey IQR Rule:** $Q_1 - 1.5 \cdot \text{IQR}$ and $Q_3 + 1.5 \cdot \text{IQR}$ where $\text{IQR} = Q_3 - Q_1$.
  - **Median Absolute Deviation (MAD):** $\text{MAD} = \text{median}(|x_i - \tilde{x}|)$, $\hat{\sigma}_{\text{MAD}} = 1.4826 \cdot \text{MAD}$, flagging $|x_i - \tilde{x}| / \hat{\sigma}_{\text{MAD}} > 3.5$.

## 2. Price Index Formulations

### Method 1: Arithmetic Mean Index (Ratio of Means)
$$I_{\text{Mean}}(t/0) = \left(\frac{\bar{P}_t}{\bar{P}_0}\right) \times 100$$
where $\bar{P}_0$ and $\bar{P}_t$ denote the arithmetic mean fares across eligible observations in the base period ($0$) and comparison period ($t$).

### Method 2: Jevons Index (Geometric Mean of Matched-Route Price Relatives)
For the set of matched routes $M$ present in both period $0$ and period $t$:
$$R_r = \frac{\bar{P}_{r,t}}{\bar{P}_{r,0}}, \quad I_{\text{Jevons}}(t/0) = 100 \times \left(\prod_{r \in M} R_r\right)^{\frac{1}{|M|}} = 100 \times \exp\left(\frac{1}{|M|} \sum_{r \in M} \ln R_r\right)$$

### Route Contribution Analysis
When $|M| \ge 2$, each matched route's contribution in percentage points is derived from its logarithmic share of the total Jevons change:
$$\text{Contribution}_r = \frac{\ln R_r}{\sum_{k \in M} \ln R_k} \times (I_{\text{Jevons}}(t/0) - 100)$$

## 3. Limitations & Assumptions
- **Unmatched Routes:** Routes appearing in only one period are excluded from the matched-route Jevons calculation and explicitly listed in `unmatched_base_routes` / `unmatched_comparison_routes`.
- **Source Separation:** Live Ignav API observations, CSV imports, and Synthetic Benchmark datasets are strictly isolated.
- **Incomplete Carrier/Route Coverage:** Ignav API coverage depends on upstream availability and may reuse fares for up to 30 minutes.
