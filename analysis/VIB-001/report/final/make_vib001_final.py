"""VIB-001 final report (single PDF): triaxial on the FREDA #1 camera case, PT 42-52 Hz, AVR off / restarted / kept on.
Merges VIB-001_triax_report_20261216.pdf (42-47 Hz) and VIB-001_triax_high_report_20261217.pdf (48-52 Hz) with their
independent reviews applied; same content as the dashboard https://claude.ai/artifact/UDau43mhktBupKT9z5xdeP.
Inputs: ../../20261216_triax_high/analysis/triax_all_states.csv and figures. python make_vib001_final.py"""
import os, pandas as pd, fitz
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__)); V = os.path.join(HERE, '..', '..')
S = pd.read_csv(os.path.join(V, '20261216_triax_high', 'analysis', 'triax_all_states.csv'))
for src, dst in ((os.path.join(V, '20261216_triax_high', 'analysis', 'triax_all_by_frequency.png'), 'all.jpg'),
                 (os.path.join(V, '20261216_triax', 'report', 'triax_spectra.png'), 'spectra.jpg'),
                 (os.path.join(V, 'report', 'figures', 'photos_strip.jpg'), 'photos.jpg')):
    Image.open(src).convert('RGB').save(os.path.join(HERE, dst), quality=86)
LAB = {'off': 'AVR off', 'restarted, locked': 'AVR restarted, locked', 'restarted, not locked': 'AVR restarted, not locked',
       'kept on, locked': 'AVR kept on, locked', 'kept on, not locked': 'AVR kept on, not locked'}
S = S.sort_values(['run', 'start_utc'])
S['prev_Hz'] = S.groupby('run').pt_Hz.shift(1).fillna(47.0)
S = S.sort_values(['pt_Hz', 'run', 'start_utc'])
def row(r):
    step = ''
    if r.how == 'carried':
        d = 'up-ramp' if r.pt_Hz > r.prev_Hz else 'down-ramp'
        step = f' ({d} from {r.prev_Hz:.0f} Hz)' if (r.used_min < 4.9 or r.state == 'kept on, locked' or r.pt_Hz != 42) else f' (kept on from 47 Hz, down-ramp)'
    return (f'<tr><td>{r.pt_Hz:.0f} Hz, {LAB[r.state]}{step}</td><td>{r.start_utc[:5]}</td><td>{r.disp_um_X_F_ms2:.2f}</td>'
            f'<td>{r.disp_um_Y_F_ms2:.2f}</td><td>{r.disp_um_Z_F_ms2:.2f}</td><td><b>{r.disp_um_case_3axis:.2f}</b></td>'
            f'<td>{r.disp_um_case_XY:.2f}</td><td>{r.pt_vibration_rms:.3f}</td><td>{r.f2_offset_Hz:+.3f}</td><td>{r.pt_power:.1f}</td></tr>')
rows = ''.join(row(r) for r in S.itertuples())
img = lambda n, w=100: f'<p><img src="{n}" width="{w}%"/></p>'
HTML = f'''
<h1>FREDA #1 vibration test VIB-001: pulse tube frequency and AVR</h1>
<p class="sub">FREDA #1 (CRED1-012) at 80 K, INAF Arcetri lab. Triaxial accelerometer on the camera case, pulse tube (PT) at 42-52 Hz,
active vibration reduction (AVR) off, restarted or kept on. Runs 20261216_triax (16 Dec, 13:06-16:27 CET) and 20261216_triax_high
(16 Dec, 19:16-22:32 CET), both unattended. Numbers checked by independent reviewers (review_triax_20261216.md,
review_triax_high_20261217.md). Earlier single-axis runs (14-16 Dec) in VIB-001_log.md. Report version 17 Dec 2026.</p>

<h2>Summary</h2>
<ul>
<li><b>Best state: PT at 42 Hz with the AVR restarted after the frequency change.</b> The camera case moves 0.47 um rms on the three
axes (PT lines; 0.473 and 0.471 in two restarts; X_F 0.29, Y_F 0.32, Z_F 0.19 um), against 1.25-1.33 um at the default 47 Hz with the
AVR on and 1.43-1.48 um with the AVR off: 2.7x lower on the PT lines, 2.2x on the total motion 20-1280 Hz. It costs 5.6 W of PT power.
44 Hz restarted gives 0.58 um at +0.9 W.</li>
<li><b>Between 47 and 52 Hz nothing comes close.</b> With the AVR off the case moves 1.35-1.48 um; with the AVR locked at 51-52 Hz
1.32-1.39 um; at 48-49 Hz the AVR on, locked or not, makes the case move more (1.9-2.4 um). 52 Hz needs 72.8 W.</li>
<li><b>At 42-45 Hz what matters is whether the AVR settles ("locks")</b>, and that depends on how it got there: restarted at
42-44 Hz, or kept on while stepping up from a locked state, it locks; kept on while stepping down from 47 Hz it does not (2.54 um at
42 Hz, the worst state measured). Above 47 Hz a lock does not reduce the case motion.</li>
<li><b>At the default 47 Hz the AVR helps little:</b> it halves the motion along the optical axis (Z_F 1.0 -> 0.5 um) but triples it
along the vertical (Y_F 0.22 -> 0.75 um); on the axes of REQ-FRE-033 (X_F + Y_F) it is slightly worse than AVR off
(1.14-1.22 vs 1.02-1.09 um).</li>
<li>The AVR state does not change the PT power (within 0.3 W at the same frequency, 15-min states) nor the PT and detector temperatures.</li>
<li>These are camera-case accelerations, not the detector motion relative to the front flange: REQ-FRE-033 is not tested here.</li>
</ul>

<h2>1. Setup and method</h2>
<p>PCB triaxial IEPE accelerometer (nominal 100 mV/g) on the top of the camera case, front position: x -> +Z_F, y -> +X_F, z -> +Y_F
(FREDA frame, ESO CAD-146118: Z_F optical and PT piston axis, positive with the light; Y_F vertical up; X_F horizontal, right-handed).
A single-axis sensor rested on 1 cm of soft foam on the bench (+Y_F); it sees bench motion attenuated by an unknown factor, so it is
neither the sensor noise floor nor the bench motion. WebDAQ-504 at 2560 Hz; camera telemetry about every 6 s.</p>
{img("photos.jpg", 100)}
<p class="sub">Sensor positions during the earlier single-axis runs (window side; top view; Z_F run). On 16 Dec the triaxial was moved
from the bench to the front of the case top, with the same orientation.</p>
<p>Sequences run unattended by pt_seq.py: PT frequency with "set ptfrequ" on the camera CLI, never "save" (ESO OK, 11 Dec), 42-52 Hz;
AVR with CCF "exec ptvib start|stop"; 1 Hz steps, each held until the PT controller was within 80 +- 0.03 K for 3 min. Run 1:
47 Hz off/on; step to 42 Hz with the AVR kept on; 42 Hz kept on; 42 Hz off/on twice; 44 Hz off/on; 47 Hz off/on. Run 2: 48, 49, 51,
52 Hz off/on (50 Hz only crossed); 47 Hz off/on. States of 15 min.</p>
<p>Per state: last 5 min ending 20 s before the next command (4-5 min for ramp steps); case displacement from the PT lines k f
(k = 1-6, +-0.75 Hz), each line divided by (2 pi k f)^2, quadrature sum over lines and axes. "Locked" = AVR on with ptvibrms below
0.02. 2f offset = frequency of the strongest line near 2 f minus twice the measured fundamental (case Y_F).</p>

<h2>2. What "locked" (settled) and "not locked" mean</h2>
<p>The AVR drives a counter-force at the PT harmonics, adapted from its own vibration sensor (ptvibrms in the telemetry).
<b>Locked:</b> its line sits exactly on the PT harmonic (2f line at 2 x f_PT within 0.002 Hz) and ptvibrms is about 0.01; at
42-45 Hz it then cancels the vibration on all three case axes, while at 48-52 Hz it does not reduce the case motion (at 51-52 Hz it
raises Y_F from 0.22-0.25 to 0.58-0.72 um). <b>Not locked:</b> it settles on a line 0.06-0.23 Hz below 2 x f_PT, with sidebands about
0.9 Hz apart, and ptvibrms is 0.04-0.2: it does not cancel the PT's own 2f line and adds a second line next to it.</p>
<ul>
<li>Restarted at the new frequency: locks at 42, 44, 51, 52 Hz; does not lock at 47, 48, 49 Hz (47 Hz: three restarts plus 1 h 53 min
afterwards; minute-to-minute the 47 Hz AVR-on state ranges 1.09-1.53 um).</li>
<li>Kept on while the frequency is stepped (1 Hz steps), the lock depends on the direction, seen once in each direction:
<b>stepping up kept or gained the lock</b>: from a locked 42 Hz it stayed locked up to 46 Hz (46 Hz 0.76 um) and held about 2 min at
47 Hz (0.97-0.99 um) before starting to unlock; from an unlocked 47 Hz it locked within about 1 min at 48 Hz and stayed locked at
49, 50, 51, 52 Hz (48 / 49 / 50 Hz: 2.43 / 1.94 / 1.60 um). <b>Stepping down lost it</b>: from 47 to 42 Hz it never locked (and did
not recover during the 12-h night of 15-16 Dec); from a locked 51 Hz it lost the lock at 50 Hz and did not regain it at 49, 48, 47 Hz.</li>
<li>So at 48-49 Hz a restart did not lock, while keeping the AVR on through the up-ramp did. The AVR follows the PT frequency (its
line moves with it); the mechanism behind the lock is not known. ESO-519961 (another C-RED One) also reports case modes at about
95-100 Hz, where 2f falls for the PT at 47-50 Hz.</li>
</ul>

<h2>3. Results, 42-52 Hz</h2>
{img("all.jpg", 100)}
<p class="sub">Case displacement from the PT lines vs PT frequency and AVR state; orange: PT power of the 15-min states. The 1 um line is for scale only.</p>
<table class="t"><tr><th>State</th><th>UTC</th><th>X_F [um]</th><th>Y_F [um]</th><th>Z_F [um]</th><th>3 axes [um]</th><th>XY [um]</th>
<th>ptvibrms</th><th>2f offset [Hz]</th><th>PT [W]</th></tr>{rows}</table>
<p class="sub">Ramp steps shorter than 3 min are not in the table (on the up-ramp of run 2, AVR kept on and locked: 48 Hz 2.43,
49 Hz 1.94, 50 Hz 1.60 um).</p>
{img("spectra.jpg", 92)}
<p class="sub">Case spectra, 5-min windows: 47 Hz AVR on (not locked), 42 Hz AVR kept on from 47 Hz (not locked), 42 Hz AVR
restarted (locked), 47 Hz AVR off.</p>

<h2>4. Pulse tube power and temperatures</h2>
<ul>
<li>Steady PT power depends only on the frequency: 55.6 W at 42 Hz, 50.8 at 44, 50.0 at 47, 51.5 at 48, 54.6 at 49, 65.0 at 51,
72.8 at 52 Hz. At the same frequency AVR off, locked and not locked differ by less than 0.3 W in the 15-min states (the ramp steps
are not steady: up to 2.7 W apart).</li>
<li>When the AVR starts, one telemetry sample (6 s) shows a power spike: 61-67 W at 42-49 Hz, 73 W at 51 Hz; none at 52 Hz nor at
one of the 47 Hz restarts. The 47 -> 42 Hz step with
the AVR on reached 58.5 W for about 70 s. A single 47 -> 42 Hz jump (15 Dec) drove the PT controller to 80.16 K and the power to
66 W within 2 min; in 1 Hz steps the PT controller stayed within 79.95-80.04 K and each step settled in 3-6.5 min.</li>
<li>PT controller 80.00 +- 0.02 K and diode 82.99 K in every steady state. At 52 Hz the PT draws 72.8 W, only 7 W below the
80 W abort limit used by the script.</li>
</ul>

<h2>5. Limits</h2>
<ul>
<li>Camera-case accelerations at one point on the case top. REQ-FRE-033 limits the detector motion relative to the front flange:
rigid-body motion of the case cancels in it, a resonance of the cold finger or detector mount would add to it. The case values are
neither a bound nor a compliance check; they rank the PT/AVR excitation. The detector needs the image motion (IT-011).</li>
<li>One run per frequency (42 and 47 Hz repeated within the day). Triaxial at its nominal 100 mV/g; transverse sensitivity up to about
5 % could change the small Y_F values with the AVR off (0.21-0.25 um) by up to about 0.07 um.</li>
<li>A line at 46.9-47.0 Hz that does not come from the PT is present at every frequency and AVR state (0.31-0.36 um on the three
axes, mostly X_F); it is not in the values above, except at 47 Hz where it falls in the band of the PT fundamental. Source unknown.</li>
<li>Below 20 Hz there is content that is the same in every state (Y_F about 1.7 um in 5-10 Hz): sensor noise or floor motion, not
the PT; not included.</li>
</ul>

<h2>6. Open points</h2>
<ul>
<li>Repeatability: the restart at 42 Hz on another day; a 42 Hz locked state held for hours; whether a lock carried up from 42 Hz can
be held at 46-47 Hz.</li>
<li>Source of the 46.9-47.0 Hz line (e.g. 10 min with the chiller or other motors stopped); noise floor of the triaxial below 20 Hz.</li>
<li>Image motion with light on the detector in the candidate states (47 Hz AVR on, 42 Hz AVR restarted).</li>
</ul>

<h2>7. Data and scripts</h2>
<p class="sub">vibration test/VIB-001/: 20261216_triax and 20261216_triax_high (raw, telemetry, state_log.csv, analysis/triax_analysis.py,
triax_plot_all.py, report/, review_*.md); this report: report/final/make_vib001_final.py. Run scripts: freda_vib repo, unattended/
(PR alfiopuglisi/freda_vib#2). Dashboard: https://claude.ai/artifact/UDau43mhktBupKT9z5xdeP.</p>
'''
CSS = '''* { font-family: sans-serif; } body { font-size: 9.5pt; line-height: 1.35; }
h1 { font-size: 15pt; margin-bottom: 2pt; } h2 { font-size: 12pt; margin-top: 10pt; margin-bottom: 3pt; } p.sub { color: #555; font-size: 8.5pt; }
table.t { border-collapse: collapse; width: 100%; font-size: 7.8pt; }
table.t td, table.t th { border-bottom: 0.5pt solid #bbb; padding: 1.5pt 3pt; text-align: right; }
table.t td:first-child, table.t th:first-child { text-align: left; } table.t th { color: #444; }'''
out = os.path.join(HERE, 'VIB-001_report_final_20261217_v2.pdf')
story = fitz.Story(html=HTML, user_css=CSS, archive=fitz.Archive(HERE))
MB = fitz.paper_rect('a4'); W = MB + (40, 40, -40, -50)
wr = fitz.DocumentWriter(out); more = True
while more:
    dev = wr.begin_page(MB); more, _ = story.place(W); story.draw(dev); wr.end_page()
wr.close()
doc = fitz.open(out)
for i, p in enumerate(doc):
    p.insert_text((40, MB.height - 22), f'FREDA VIB-001 report, 17 Dec 2026    page {i + 1}/{len(doc)}', fontsize=7, color=(.4, .4, .4))
doc.saveIncr(); print(out, len(doc), 'pages', os.path.getsize(out) // 1024, 'kB')
