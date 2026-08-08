"""
EMI measurement preprocessing pipeline and noise-trend regression.

This script processes conducted-EMI measurement time-series captured from the
oscilloscope (exported as CSV: time, voltage across the shunt), and:

  1. Preprocesses each capture: removes DC offset, computes RMS and peak-to-peak,
     and produces a single-sided FFT amplitude spectrum.
  2. Aggregates a feature (noise RMS) across a swept operating parameter
     (here: PWM duty cycle / load level) for several runs.
  3. Fits a scikit-learn regression model to identify and predict the trend of
     noise level vs. the operating parameter, and reports the fit quality.

The measured supply current is recovered from the shunt voltage as I = V / R_shunt.

Expected input (one CSV per capture) with columns:
    time_s, v_shunt      # seconds, volts across the shunt resistor

Usage:
    python emi_analysis.py            # runs on ./data/*.csv if present,
                                      # otherwise generates a small synthetic demo
"""

import os
import glob
import numpy as np
import pandas as pd

try:
    from sklearn.linear_model import LinearRegression
    from sklearn.metrics import r2_score
    HAVE_SKLEARN = True
except Exception:
    HAVE_SKLEARN = False

R_SHUNT = 10.0  # ohms, current-sensing shunt


# ----------------------------------------------------------------------
# 1. Per-capture preprocessing
# ----------------------------------------------------------------------
def preprocess_capture(time_s, v_shunt):
    """Preprocess one measurement time-series.

    Returns a dict of scalar features plus the FFT spectrum.
    """
    v = np.asarray(v_shunt, dtype=float)
    t = np.asarray(time_s, dtype=float)

    # Remove DC offset (AC-couple in software) so we analyse the noise only.
    v_ac = v - np.mean(v)

    # Convert shunt voltage to supply current (I = V / R).
    i_ac = v_ac / R_SHUNT

    # Time-domain features.
    vpp = float(np.max(v_ac) - np.min(v_ac))
    vrms = float(np.sqrt(np.mean(v_ac ** 2)))
    irms = float(np.sqrt(np.mean(i_ac ** 2)))

    # Sample rate from the time vector.
    dt = float(np.mean(np.diff(t))) if len(t) > 1 else 1.0
    fs = 1.0 / dt if dt > 0 else 1.0

    # Single-sided FFT amplitude spectrum of the noise voltage.
    n = len(v_ac)
    window = np.hanning(n)
    spectrum = np.abs(np.fft.rfft(v_ac * window)) * (2.0 / np.sum(window))
    freqs = np.fft.rfftfreq(n, d=dt)

    # Dominant noise frequency (ignoring the DC bin).
    if len(spectrum) > 1:
        k = 1 + int(np.argmax(spectrum[1:]))
        f_dom = float(freqs[k])
    else:
        f_dom = 0.0

    return {
        "vpp_mV": vpp * 1e3,
        "vrms_mV": vrms * 1e3,
        "irms_mA": irms * 1e3,
        "f_dominant_Hz": f_dom,
        "fs_Hz": fs,
        "freqs": freqs,
        "spectrum": spectrum,
    }


# ----------------------------------------------------------------------
# 2. Load a set of captures and build a feature table
# ----------------------------------------------------------------------
def build_feature_table(files):
    """Each file name encodes its operating parameter, e.g. duty_30.csv -> 30.

    Returns a DataFrame: one row per capture with the extracted features.
    """
    rows = []
    for path in sorted(files):
        name = os.path.splitext(os.path.basename(path))[0]
        # parse a trailing number as the operating parameter (e.g. PWM duty %)
        param = None
        for token in name.replace("-", "_").split("_"):
            try:
                param = float(token)
            except ValueError:
                continue
        df = pd.read_csv(path)
        feats = preprocess_capture(df["time_s"], df["v_shunt"])
        rows.append({
            "capture": name,
            "param": param,
            "vpp_mV": feats["vpp_mV"],
            "vrms_mV": feats["vrms_mV"],
            "f_dominant_Hz": feats["f_dominant_Hz"],
        })
    return pd.DataFrame(rows)


# ----------------------------------------------------------------------
# 3. Regression: identify & predict the noise-level trend
# ----------------------------------------------------------------------
def fit_noise_trend(table, x_col="param", y_col="vrms_mV"):
    """Fit noise level vs operating parameter and report the trend.

    Returns (model, slope, intercept, r2, predict_fn).
    """
    data = table.dropna(subset=[x_col, y_col]).sort_values(x_col)
    x = data[x_col].to_numpy().reshape(-1, 1)
    y = data[y_col].to_numpy()

    if HAVE_SKLEARN and len(x) >= 2:
        model = LinearRegression().fit(x, y)
        y_hat = model.predict(x)
        slope = float(model.coef_[0])
        intercept = float(model.intercept_)
        r2 = float(r2_score(y, y_hat))
        predict = lambda xv: float(model.predict(np.array([[xv]]))[0])
    else:
        # numpy fallback if scikit-learn is unavailable
        A = np.polyfit(x.ravel(), y, 1)
        slope, intercept = float(A[0]), float(A[1])
        y_hat = slope * x.ravel() + intercept
        ss_res = np.sum((y - y_hat) ** 2)
        ss_tot = np.sum((y - np.mean(y)) ** 2)
        r2 = float(1 - ss_res / ss_tot) if ss_tot > 0 else 0.0
        predict = lambda xv: slope * xv + intercept
        model = None

    return model, slope, intercept, r2, predict


# ----------------------------------------------------------------------
# Demo / entry point
# ----------------------------------------------------------------------
def _synthetic_demo():
    """Generate a small synthetic dataset if no real captures are present,
    so the pipeline can be demonstrated end-to-end."""
    print("No ./data/*.csv found - running a synthetic demonstration.\n")
    rng = np.random.default_rng(0)
    fs = 2.5e6
    t = np.arange(0, 4e-3, 1 / fs)          # 4 ms capture
    rows = []
    for duty in [20, 40, 60, 80]:
        # noise amplitude rises with load (duty) - the trend we want to recover
        amp = 5e-3 + 0.05e-3 * duty
        sig = amp * np.sign(np.sin(2 * np.pi * 5000 * t))    # 5 kHz switching
        sig += 0.3 * amp * rng.standard_normal(len(t))       # broadband noise
        feats = preprocess_capture(t, sig)
        rows.append({"capture": f"duty_{duty}", "param": duty,
                     "vpp_mV": feats["vpp_mV"], "vrms_mV": feats["vrms_mV"],
                     "f_dominant_Hz": feats["f_dominant_Hz"]})
    return pd.DataFrame(rows)


def main():
    files = glob.glob(os.path.join("data", "*.csv"))
    table = build_feature_table(files) if files else _synthetic_demo()

    print("Per-capture features:")
    print(table.to_string(index=False))

    model, slope, intercept, r2, predict = fit_noise_trend(table)
    print("\nNoise-trend regression (RMS noise vs operating parameter):")
    print(f"  slope     = {slope:.4f} mV per unit")
    print(f"  intercept = {intercept:.4f} mV")
    print(f"  R^2       = {r2:.3f}")
    # Example prediction at an unseen operating point:
    x_new = float(table["param"].dropna().max()) + 10
    print(f"  predicted RMS noise at param={x_new:.0f}: {predict(x_new):.3f} mV")


if __name__ == "__main__":
    main()
