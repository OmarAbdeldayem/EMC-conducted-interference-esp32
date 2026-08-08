# EMC Validation of an Embedded System — Conducted Interference (ESP32)

A laboratory test setup for measuring **conducted electromagnetic interference (EMI)** on an
ESP32-based embedded system, with a Python analysis pipeline and a relative validation of
decoupling-capacitor effectiveness. Built as a student-scale model of the conducted-emissions
validation performed on RF/automotive transceiver front-ends.

> **Approach:** With no LISN available for absolute compliance testing, the setup was used for
> **relative validation** — holding the source, wiring, and probe constant and varying only the
> decoupling capacitor, so the measured before/after difference is meaningful even though the
> absolute levels are not calibrated to a standard.

📄 See **[report.pdf](./report.pdf)** for the full write-up with figures.

## Goal
Build and maintain a bench setup to characterise the conducted EMI a switching embedded system
puts on its supply, analyse the noise in software, and validate how effectively decoupling
capacitors mitigate it. EMC is defined as **emissions + immunity**; this project addresses the
emissions side at the board level.

## Method
- A **current-sensing element** (shunt resistor) in the supply-return path converts supply
  current to a voltage the oscilloscope reads (V = I·R) — this is where the conducted noise lives.
- The ESP32 runs a **5 kHz PWM load** to generate repeatable switching activity.
- Noise is captured in the **time domain** and via the scope's **FFT**.
- A **Python preprocessing pipeline** (`emi_analysis.py`) processes the measurement time-series:
  removes the DC offset, converts shunt voltage to supply current, extracts RMS/peak features and
  a windowed FFT spectrum, then fits a **scikit-learn regression** to identify and predict the
  noise-level trend versus operating point.
- Decoupling is validated **relatively**: baseline vs **+100 nF** vs **+10 µF**, changing only
  the capacitor between runs.

## Equipment
- **Oscilloscope:** Tektronix DPO4054 (with current-sensing shunt for supply-current pickup)
- **Power supply:** Toellner bench supply (5 V, floating output, current-limited)
- **DUT:** ESP32 (ELEGOO ESP-WROOM-32) running a PWM sketch
- **Components:** shunt resistor, decoupling capacitors (100 nF, 10 µF), breadboard
- **Software:** Arduino (ESP32 core) firmware; Python (numpy FFT, pandas, scikit-learn)

![Setup](./images/breadboard_esp32_shunt.jpg)

## Results
| Condition | Vpp | vs baseline |
|-----------|-----|-------------|
| Baseline | 38.4 mV | — |
| +100 nF | ≈ baseline | nearly no change |
| +10 µF | 34.0 mV | ≈ 3–5 mV drop |

![Baseline time + FFT](./images/baseline_time_fft.jpg)
![With decoupling](./images/with_decoupling_time_fft.jpg)

**Interpretation:** 100 nF barely helped at 5 kHz while 10 µF gave a clear reduction, because a
capacitor's impedance falls with frequency — the value must match the noise band. This is why
real boards use multiple capacitor values in parallel. The relative comparison isolates this
effect cleanly despite the absence of calibrated absolute levels.

## Why relative validation (and how to make it absolute)
Compliance-grade conducted-emissions testing needs a **LISN** to present a defined, standard RF
impedance and isolate the mains, plus a **current probe** and a **spectrum analyser with a
quasi-peak detector** measured against a limit line (e.g. **CISPR 25** for automotive). None of
that lab equipment was available, so the setup was deliberately scoped as a **relative**
measurement: because everything except the capacitor is held constant, the before/after
difference is real and meaningful. To make it a compliant absolute test, one would add a LISN,
swap the shunt for a current probe, and evaluate against a CISPR 25 limit with a quasi-peak
detector.

## Relevance to transceiver validation
The same discipline scales to RF/automotive transceiver front-ends: fast edges produce
conducted and radiated emissions that, on long unshielded harnesses, must stay within EMC
limits. This project practises the core workflow — build the setup, measure, analyse in
software, validate a mitigation, document — one abstraction level below the actual products.

## Software pipeline & noise-trend regression
`emi_analysis.py` implements the measurement-software pipeline:
1. **Preprocess each capture** — DC-offset removal (software AC-coupling), `I = V / R_shunt`,
   time-domain features (Vpp, RMS), and a windowed single-sided FFT spectrum + dominant frequency.
2. **Build a feature table** across captures taken at different operating points (`pandas`).
3. **Fit a regression** (`scikit-learn` `LinearRegression`) of RMS noise vs operating parameter to
   identify the trend, report slope / intercept / R², and **predict** noise at an unseen point.

Run it:
```bash
pip install numpy pandas scikit-learn
python emi_analysis.py        # uses ./data/*.csv, or a synthetic demo if none present
```

## Derived EMC mitigation measures (hardware level)
- **Decoupling capacitors:** 10 µF bulk cut low-frequency supply noise (~3–5 mV Vpp drop);
  100 nF targets higher frequencies. Multiple values in parallel, close to the supply pins,
  cover a wider band because capacitor impedance is frequency-dependent.
- **Ground routing:** keep the current-return path short and direct to minimise loop area; at
  high frequency the return follows the path of least impedance, so a compact loop reduces
  conducted noise and radiated coupling.
- **Layout considerations:** short probe/supply leads, decoupling placed physically close to the
  switching device, and a tight supply/return loop reduce parasitic inductance and pickup — the
  same principles applied on a PCB to contain switching noise near its source.

## What I learned
- How conducted emissions appear as noise on supply current; current-sensing with a shunt
- Building a Python pipeline for measurement time-series (FFT, feature extraction, regression)
- Decoupling is frequency-dependent — capacitor value must match the noise band
- Relative vs absolute (compliance) measurement, and exactly what turns one into the other
- Measurement hygiene: floating supply, short ground leads, AC coupling for small signals

## Files
| File | Purpose |
|------|---------|
| `esp32_pwm.ino` | ESP32 PWM switching-load firmware |
| `emi_analysis.py` | Python preprocessing pipeline + scikit-learn noise-trend regression |
| `report.pdf` | Full illustrated report |
| `images/` | Scope captures, setup photo, measurement notes |
