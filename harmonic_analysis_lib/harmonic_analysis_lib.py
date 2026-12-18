"""
Auxiliary functions for harmonics analysys based of the LSQM method. 
"""

import numpy as np
import time

def wrap_to_180(angles_deg: np.ndarray) -> np.ndarray:
    """Wrap angles in degrees to (-180, 180]."""
    wrapped = (angles_deg + 180.0) % 360.0 - 180.0
    wrapped = np.where(np.isclose(wrapped, -180.0), 180.0, wrapped)
    return wrapped

def two_harmonics_analysis(x_deg_arr, y_arr):
    """
    Fits a 2-harmonic cosine model with a baseline to 360-deg periodic data
    and finds exact extrema and zero-derivative points.
    Final parameters for the function:
    c0 + A1*cos(x - phi1) + A2*cos(2*(x - phi2))
    """
    x_deg = np.asarray(x_deg_arr, dtype=float)
    y = np.asarray(y_arr, dtype=float)
    theta = np.deg2rad(x_deg)
  
    # 1. Fit using linear least squares:
    # y = c0 + a1*cos(t) + b1*sin(t) + a2*cos(2t) + b2*sin(2t)
    X = np.column_stack([
        np.ones_like(theta),
        np.cos(theta),
        np.sin(theta),
        np.cos(2 * theta),
        np.sin(2 * theta),
    ])
    coeffs, _, _, _ = np.linalg.lstsq(X, y, rcond=None)
    c0, a1, b1, a2, b2 = coeffs
  
    # Convert to amplitude-phase form: c0 + A1*cos(x - phi1) + A2*cos(2*(x - phi2))
    A1 = np.hypot(a1, b1)
    phi1_deg = np.rad2deg(np.arctan2(b1, a1))
  
    A2 = np.hypot(a2, b2)
    # Divide angle by 2 so phi2 represents the phase shift in degrees of x
    phi2_deg = np.rad2deg(np.arctan2(b2, a2)) / 2.0
  
    # Helper to evaluate the fitted function at any angle in degrees
    def eval_fit(deg):
      rad = np.deg2rad(deg)
      return (
          c0
          + a1 * np.cos(rad)
          + b1 * np.sin(rad)
          + a2 * np.cos(2 * rad)
          + b2 * np.sin(2 * rad)
      )
  
    # 2. Find all zero-derivative positions analytically via Weierstrass substitution
    # dy/d(theta) = -a1*sin(t) + b1*cos(t) - 2*a2*sin(2t) + 2*b2*cos(2t) = 0
    # Substituting u = tan(theta / 2) turns this into a degree-4 polynomial:
    # p4*u^4 + p3*u^3 + p2*u^2 + p1*u + p0 = 0
    p4 = -b1 + 2 * b2
    p3 = -2 * a1 + 8 * a2
    p2 = -12 * b2
    p1 = -2 * a1 - 8 * a2
    p0 = b1 + 2 * b2
  
    roots = np.roots([p4, p3, p2, p1, p0])
  
    # Keep only real roots (ignoring tiny numerical imaginary noise)
    real_u = roots[np.isclose(roots.imag, 0, atol=1e-9)].real
    zero_deriv_deg = np.rad2deg(2 * np.arctan(real_u))
  
    # Edge case: check if +/- 180 deg (where tan(theta/2) -> infinity) is a root
    if np.isclose(p4, 0, atol=1e-9):
      zero_deriv_deg = np.append(zero_deriv_deg, 180.0)
  
    # Wrap angles cleanly into [-180, 180) and sort
    zero_deriv_deg = np.sort(((zero_deriv_deg + 180) % 360) - 180)
    zero_deriv_y = eval_fit(zero_deriv_deg)
  
    # 3. Identify global maximum and minimum from the critical points
    max_idx = np.argmax(zero_deriv_y)
    min_idx = np.argmin(zero_deriv_y)
  
    return {
        "params": {
            "baseline": c0,
            "A1": A1,
            "phi1_deg": phi1_deg,
            "A2": A2,
            "phi2_deg": phi2_deg,
        },
        "zero_derivatives": list(zip(zero_deriv_deg, zero_deriv_y)),
        "global_max": (zero_deriv_deg[max_idx], zero_deriv_y[max_idx]),
        "global_min": (zero_deriv_deg[min_idx], zero_deriv_y[min_idx]),
        "predict_fn": eval_fit,
    }

def one_harmonic_analysis(x_deg_arr , y_arr):
    """
    Fits a 1st harmonic cosine model with a baseline to 360-deg periodic data
    and finds exact extrema and zero-derivative points.
    Final parameters for the function:
    b + A*cos(x - phase)
    """
    x_deg = np.asarray(x_deg_arr, dtype=float)
    y = np.asarray(y_arr, dtype=float)

    # Linear least squares: y = C + a*cos(x) + b*sin(x)
    x_rad = np.deg2rad(x_deg)
    design = np.column_stack([np.ones_like(x_rad), np.cos(x_rad), np.sin(x_rad)])
    baseline, a, b = np.linalg.lstsq(design, y, rcond=None)[0]

    amplitude = float(np.hypot(a, b))
    phase_deg = float(wrap_to_180(np.rad2deg(np.arctan2(b, a))))

    def y_fit(x_query_deg):
        q_rad = np.deg2rad(np.asarray(x_query_deg, dtype=float))
        return baseline + a * np.cos(q_rad) + b * np.sin(q_rad)

    y_max = float(baseline + amplitude)
    y_min = float(baseline - amplitude)

    if np.isclose(amplitude, 0.0):
        # Flat fit: derivative is 0 everywhere; min == max == baseline
        max_positions = np.array([])
        min_positions = np.array([])
        zero_deriv_positions = np.array([])
    else:
        max_positions = np.unique(np.round(wrap_to_180(np.array([phase_deg])), 9))
        min_positions = np.unique(np.round(wrap_to_180(np.array([phase_deg + 180.0])), 9))
        zero_deriv_positions = np.sort(
            np.unique(np.concatenate([max_positions, min_positions]))
        )

    return {
        "baseline": float(baseline),
        "amplitude": amplitude,
        "phase_deg": phase_deg,
        "y_max": y_max,
        "max_x_deg": max_positions,
        "y_min": y_min,
        "min_x_deg": min_positions,
        "zero_deriv_x_deg": zero_deriv_positions,
        "predict": y_fit,
    }

# --- Example Usage ---
if __name__ == "__main__":
    
    print ("-------------------------------------------")
    print ("-------- Two harmonics analysis -----------")
    print ("-------------------------------------------")    
    
    # Generate noisy synthetic data from -180 to 180 deg
    np.random.seed(42)
    x_sample = np.linspace(-180, 180, 50)
    y_true = (
        10.0
        + 5.0 * np.cos(np.deg2rad(x_sample - 30))
        + 0.01 * np.cos(np.deg2rad(2 * (x_sample + 45)))
    )
    y_sample = y_true + np.random.normal(0, 0.03, size=len(x_sample))
  
    """
    time_start = time.time()
    count = 0
    while(1 < 2):
        results = two_harmonics_analysis(x_sample, y_sample)
        count += 1
        if(count%100 == 0):
            period = (time.time() - time_start)/count
            print ("count = %6d "%count," T=",period)
    """
    
    results = two_harmonics_analysis(x_sample, y_sample)
    
    p = results["params"]
    print(
        f"Fitted Model: y = {p['baseline']:.3f} + {p['A1']:.3f}*cos(x -"
        f" {p['phi1_deg']:.2f}°) + {p['A2']:.3f}*cos(2*(x - {p['phi2_deg']:.2f}°))"
    )
    print(
        f"Global Max: y = {results['global_max'][1]:.3f} at x ="
        f" {results['global_max'][0]:.2f}°"
    )
    print(
        f"Global Min: y = {results['global_min'][1]:.3f} at x ="
        f" {results['global_min'][0]:.2f}°"
    )
    print("\nAll Zero-Derivative Points (x_deg_arr, y_arr):")
    for x_pos, y_val in results["zero_derivatives"]:
      print(f"  x = {x_pos:7.2f}°, y = {y_val:7.3f}")
      

    print ("-------------------------------------------")
    print ("-------- One harmonic analysis ------------")
    print ("-------------------------------------------")
    # Example data on [-180, 180] deg
    x_data = np.linspace(-180, 180, 37)
    rng = np.random.default_rng(42)
    y_data = 10.0 + 4.5 * np.cos(np.deg2rad(x_data - 35.0)) + rng.normal(0, 0.000002, size=x_data.size)

    res = one_harmonic_analysis(x_data, y_data)

    print(f"Baseline (C):     {res['baseline']:.4f}")
    print(f"Amplitude (A):    {res['amplitude']:.4f}")
    print(f"Phase shift (phi):{res['phase_deg']:.4f} deg")
    print(f"Max value:        {res['y_max']:.4f} at x = {res['max_x_deg']} deg")
    print(f"Min value:        {res['y_min']:.4f} at x = {res['min_x_deg']} deg")
    print(f"dy/dx = 0 at x:   {res['zero_deriv_x_deg']} deg")
      
      
  