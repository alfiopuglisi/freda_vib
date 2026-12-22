# VIB-002 – ghost analysis

## Rev. 2 (18 Dec 2026) – supersedes the rev. 1 conclusion for ghost 1

Report: `PN0 - LOR WFS MODULE/MAIT/FREDA/Ghost analysis/20261218_FREDA_ghost_analysis_rev2.pdf` (+ `.html`).

- `noise_transfer.py <raw dir> [out.npz]`: frame-by-frame noise-transfer test on all recordings.
  Result: k(+31) = 0.001 ± 0.004 (electronic copy would give 0.028; synthetic injection recovered at 0.031)
  → ghost 1 is not a fast (≤2 frames) electronic copy of the spot; most likely optical, not confirmed.
  k(+32) = 0.023 (fluctuation-only coupling, no mean image; unexplained), k(+16) = 0.002 (ghost 2).
- `ghost_tiltpos.py [F2|F1] [f#]`: 4° tilted filter close to the detector → ghosts at 25–32 px, nearly in focus;
  offset vs chief-ray tilt (2–8 px/deg) and ghost focus shift. Not OpticStudio; real FREDA filter geometry to confirm with ESO.
- `fig_rev2.py <raw dir>` (run where `noise_transfer.npz` is) → `ghost_rev2.png`.
- Decisive lab test: decentre the iris (chief-ray tilt, spot fixed): filter ghost moves, readout effect does not.

## Rev. 1 (18 Dec 2026, after independent review)

Report: `PN0 - LOR WFS MODULE/MAIT/FREDA/Ghost analysis/20261218_FREDA_ghost_analysis_rev1b.pdf`.

Data: `20261217_spot/raw/` (10 recordings, spot always at x 160.87, y 116.48 px), mean frame, column background removed.
Nominal: FREDA stack of `E-MAO-PN0-01-00-00-00-DWG_02D13_Optical_Design.zmx` (surf. 115–132: sapphire window,
4 Infrasil filters, 3rd filter tilted 4° about Zemax X, detector), all double reflections, normal incidence,
own ray trace (`ghost_model.py <f#>`, default f/36 geometric; Airy fit suggests ~f/59), not OpticStudio.
Rev. 1 fixes a cone bug (beam was traced at ~f/260). Plot: `fig.py` → `ghost_vs_nominal.png`
(run from a folder with `b.npy` from `ghosts_meas.py`).

| | position | flux / spot | shape |
|---|---|---|---|
| Measured ghost 1 | dx +30.97, dy −0.00 px | ~3 % (2.8 % r=4 px; 3.0–3.5 % vs spot aperture) | exact integer +31 px copy (none at +32) |
| Measured ghost 2 | cols 176–177 (+15.4) | ~0.3 % | 2 px wide, narrower than PSF: not an image |
| Negative trail | x 197–223 | −15 ADU/px | stops at block boundary x=224 |
| Nominal: untilted pairs | 0 | – | halos 2–13 px (close pairs), 77–98 px (across 27.7 mm gap) at f/36 |
| Nominal: 3rd filter S1–S2 | 6.4 px along Zemax Y | – | 2.6 px |
| Nominal: 3rd filter + other surface | ≥212 px | – | off detector |

Conclusion: not optical (3 % needs R1·R2 = 3 %; exact integer-pixel copy; feature narrower than PSF; negative
signal). Likely inter-channel crosstalk in the 32-output readout: ghost 2 = same-sample coupling channels 0/1 → 16/17;
ghost 1 at +31 (not +32) crosses the block boundary at x=192, path unknown. Not confirmed: spot never moved.
Tests: cross a 32-col block boundary, crop readout window, vary flux/gain, tilt source lens; ask ESO/FLI.
FITS headers: `ESO DET EXPO TIME` 0.001 s vs setup 0.575 ms; `FREDA NOTE` says VIB-001.
