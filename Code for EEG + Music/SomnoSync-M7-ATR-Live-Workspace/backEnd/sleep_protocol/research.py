"""Independent scoring, crossover allocation and participant-level inference.

These tools consume real externally scored observations. They never manufacture
SOL, clinical significance, annotations, or substitute model stages for ground truth.
"""
import itertools
import math
import random
import numpy as np
from scipy import stats, signal

CONDITIONS = ('baseline', 'sham', 'active')


def check_input_profiles(rows):
    if len({row.get('input_profile', 'multimodal') for row in rows}) > 1:
        raise ValueError('Do not pool different input profiles; select input_profile=eeg_eog or multimodal')
    if len({row.get('protocol_version', 'unversioned') for row in rows}) > 1:
        raise ValueError('Do not pool different protocol versions; select protocol_version explicitly')


def crossover_schedule(participants, seed=42):
    if not participants or len(set(participants)) != len(participants):
        raise ValueError('Need unique participant IDs')
    rng = random.Random(seed)
    people = list(participants)
    rng.shuffle(people)
    permutations = list(itertools.permutations(CONDITIONS))
    rows = []
    for start in range(0, len(people), 6):
        orders = permutations.copy()
        rng.shuffle(orders)
        for participant, order in zip(people[start:start + 6], orders):
            for period, condition in enumerate(order, 1):
                rows.append({'participant': participant, 'period': period, 'condition': condition,
                             'sequence': ','.join(order), 'seed': seed})
    return rows


def independent_endpoints(epochs, lights_off_s, recording_end_s, scorer, definition='first_sleep'):
    if definition not in ('first_sleep', 'sustained_sleep_60s', 'first_n2'):
        raise ValueError('Unknown endpoint definition')
    if not scorer.strip() or not math.isfinite(lights_off_s) or not math.isfinite(recording_end_s) or recording_end_s <= lights_off_s:
        raise ValueError('Independent scorer and valid observation bounds required')
    rows = sorted(epochs, key=lambda e: e['start_s'])
    previous_end = float('-inf')
    for row in rows:
        if row['stage'] not in ('W', 'N1', 'N2', 'N3', 'REM', 'UNKNOWN'):
            raise ValueError('Unsupported independent stage')
        if not all(math.isfinite(row[k]) for k in ('start_s', 'duration_s')) or row['duration_s'] != 30:
            raise ValueError('Independent scoring requires finite 30-second epochs')
        if row['start_s'] < previous_end or row['start_s'] + 30 > recording_end_s + 1e-6:
            raise ValueError('Overlapping scoring or epoch beyond observation')
        previous_end = row['start_s'] + 30
    onset = n2 = None
    for i, row in enumerate(rows):
        if row['start_s'] < lights_off_s:
            continue
        if n2 is None and row['stage'] == 'N2':
            n2 = row['start_s']
        sleeping = row['stage'] in ('N1', 'N2', 'N3', 'REM')
        valid = sleeping if definition != 'first_n2' else row['stage'] == 'N2'
        if definition == 'sustained_sleep_60s':
            valid = sleeping and i + 1 < len(rows) and rows[i + 1]['stage'] in ('N1', 'N2', 'N3', 'REM') and rows[i + 1]['start_s'] == row['start_s'] + 30
        if onset is None and valid:
            onset = row['start_s']
    # An unscored gap before onset means onset cannot be established reliably.
    limit = onset if onset is not None else recording_end_s
    coverage = sum(max(0, min(e['start_s'] + 30, limit) - max(e['start_s'], lights_off_s))
                   for e in rows if e['stage'] != 'UNKNOWN')
    complete = coverage >= limit - lights_off_s - 1e-6
    n2_coverage = sum(max(0, min(e['start_s'] + 30, n2) - max(e['start_s'], lights_off_s))
                      for e in rows if e['stage'] != 'UNKNOWN') if n2 is not None else 0
    n2_complete = n2 is not None and n2_coverage >= n2 - lights_off_s - 1e-6
    return {'sol_s': onset - lights_off_s if onset is not None and complete else None,
            'n2_latency_s': n2 - lights_off_s if n2_complete else None,
            'censored': onset is None, 'scoring_complete_to_onset': complete,
            'observation_s': recording_end_s - lights_off_s, 'definition': definition, 'scorer': scorer,
            'source': 'independent_human_scoring_not_live_classifier'}


def paired_analysis(rows, metric='sol_s', bootstrap=2000, seed=42):
    check_input_profiles(rows)
    if len({r.get('definition') for r in rows if r.get('definition') is not None}) > 1:
        raise ValueError('Do not pool different independent endpoint definitions')
    # First average repeated sessions within each participant × condition.
    groups = {}
    for row in rows:
        value = row.get(metric)
        if row.get('mode', 'live') != 'live' or row.get('synthetic', False) or row.get('condition') not in CONDITIONS:
            continue
        if value is None or not math.isfinite(value) or row.get('censored', False):
            continue
        groups.setdefault((row['participant'], row['condition']), []).append(float(value))
    means = {key: float(np.mean(values)) for key, values in groups.items()}
    rng = np.random.default_rng(seed)
    result = {}
    for control in ('baseline', 'sham'):
        people = sorted({p for p, c in means if c == 'active' and (p, control) in means})
        d = np.asarray([means[p, 'active'] - means[p, control] for p in people])
        n = len(d)
        item = {'n_participants': n, 'participants': people, 'mean_difference': float(d.mean()) if n else None,
                'ci95': None, 'cohen_dz': None, 'p': None, 'p_holm': None}
        if n >= 3:
            sample_means = rng.choice(d, (bootstrap, n), replace=True).mean(axis=1)
            item['ci95'] = np.quantile(sample_means, [.025, .975]).tolist()
            sd = d.std(ddof=1)
            item['cohen_dz'] = float(d.mean() / sd) if sd > 0 else None
            item['p'] = float(stats.wilcoxon(d).pvalue) if np.any(d) else 1.
        result['active_minus_' + control] = item
    previous = 0.
    tests = sorted([r for r in result.values() if r['p'] is not None], key=lambda r: r['p'])
    for i, row in enumerate(tests):
        previous = min(1., max(previous, row['p'] * (len(tests) - i)))
        row['p_holm'] = previous
    return {'metric': metric, 'comparisons': result, 'bootstrap_seed': seed,
            'scope': 'exploratory complete-pair analysis; censored/excluded outcomes not imputed; no period/carryover adjustment'}


def mixed_effects(rows, metric='sol_s'):
    check_input_profiles(rows)
    import pandas as pd
    import statsmodels.formula.api as smf
    # Aggregate repeats in a participant × period × condition, rather than pooling windows.
    frame = pd.DataFrame([r for r in rows if r.get('mode', 'live') == 'live' and not r.get('synthetic', False)
                          and not r.get('censored', False) and r.get(metric) is not None
                          and r.get('condition') in CONDITIONS])
    if frame.empty or not {'participant', 'period', 'condition', metric}.issubset(frame):
        raise ValueError('Need participant, period, condition and independent endpoint')
    frame = frame.groupby(['participant', 'period', 'condition'], as_index=False)[metric].mean()
    if frame.participant.nunique() < 6 or frame.condition.nunique() != 3:
        raise ValueError('Need at least six participants and all three conditions')
    fit = smf.mixedlm(f'{metric} ~ C(condition) + C(period)', frame, groups=frame.participant).fit(reml=False)
    if not fit.converged:
        raise ValueError('Mixed model did not converge')
    return {'coefficients': fit.params.to_dict(), 'ci95': fit.conf_int().to_dict(),
            'p': fit.pvalues.to_dict(), 'n_participants': int(frame.participant.nunique()),
            'scope': 'participant random intercept; condition + period; no automatic carryover test'}


def make_figures(rows, epochs, before, after, rate, output):
    check_input_profiles(rows)
    from pathlib import Path
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    directory = Path(output)
    directory.mkdir(parents=True, exist_ok=True)
    fig, axes = plt.subplots(1, 3, figsize=(14, 4), constrained_layout=True)
    valid = [r for r in rows if r.get('sol_s') is not None and r.get('mode', 'live') == 'live' and not r.get('synthetic', False) and not r.get('censored', False)]
    grouped = {}
    for row in valid:
        grouped.setdefault((row['participant'], row['condition']), []).append(row['sol_s'])
    for person in sorted({p for p, _ in grouped}):
        ys = [np.mean(grouped[person, c]) / 60 if (person, c) in grouped else np.nan for c in CONDITIONS]
        axes[0].plot(range(3), ys, 'o-', alpha=.6)
    distributions = [[np.mean(v) / 60 for (p, cond), v in grouped.items() if cond == c] for c in CONDITIONS]
    for i, data in enumerate(distributions):
        if len(data) >= 3 and np.std(data) > 0:
            axes[0].violinplot([data], positions=[i], showmeans=True)
    axes[0].set(xticks=range(3), xticklabels=CONDITIONS, ylabel='Independent SOL (min)')
    mapping = {'W': 4, 'REM': 3, 'N1': 2, 'N2': 1, 'N3': 0}
    axes[1].step([e['start_s'] / 60 for e in epochs], [mapping.get(e['stage'], np.nan) for e in epochs], where='post')
    axes[1].set(yticks=range(5), yticklabels=['N3', 'N2', 'N1', 'REM', 'W'], xlabel='Time (min)', title='Independent hypnogram')
    for values, label in [(before, 'Before'), (after, 'After')]:
        f, p = signal.welch(np.asarray(values), fs=rate, nperseg=min(len(values), round(rate * 4)))
        axes[2].semilogy(f, np.maximum(p, 1e-12), label=label)
    axes[2].set(xlim=(.5, 35), xlabel='Hz', ylabel='PSD (uV²/Hz)'); axes[2].legend()
    fig.savefig(directory / 'protocol_results.png', dpi=180)
    fig.savefig(directory / 'protocol_results.pdf')
    plt.close(fig)
    return str(directory / 'protocol_results.png')


def make_veto_figure(raw_path, events_path, output, center_s=None):
    import json
    from pathlib import Path
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    events = [json.loads(line) for line in Path(events_path).read_text(encoding='utf8').splitlines()]
    vetoes = [e['elapsed_s'] for e in events if e['control']['veto']]
    if center_s is None:
        if not vetoes:
            raise ValueError('No motion veto recorded; do not fabricate an interception figure')
        center_s = vetoes[0]
    lo, hi = max(0, center_s - 10), center_s + 15
    traces = {m: ([], []) for m in ('eeg', 'eog', 'imu', 'emg')}
    with Path(raw_path).open(encoding='utf8') as stream:
        for line in stream:
            packet = json.loads(line)
            times, values = np.asarray(packet['timestamps_s']), np.asarray(packet['samples'])
            keep = (times >= lo) & (times <= hi)
            if not keep.any():
                continue
            trace = np.maximum(np.linalg.norm(values, axis=1) - 1, 0) if packet['modality'] == 'imu' else values[:, 0]
            a, b = traces[packet['modality']]
            a.extend(times[keep]); b.extend(trace[keep])
    fig, axes = plt.subplots(4, 1, figsize=(10, 7), sharex=True, constrained_layout=True)
    for axis, (modality, (times, values)) in zip(axes, traces.items()):
        axis.plot(times, values, linewidth=.6)
        axis.set_ylabel(modality.upper() + (' (g)' if modality == 'imu' else ' (uV)'))
        axis.axvline(center_s, color='red', linestyle='--', label='Veto control event')
        axis.set_xlim(lo, hi)
    axes[0].legend(); axes[-1].set_xlabel('Session time (s)')
    fig.suptitle('Recorded sensor traces and controller veto; not measured acoustic latency')
    output = Path(output); output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output, dpi=180); plt.close(fig)
    return str(output)


def approximate_pairs(effect_s, difference_sd_s, power=.8, alpha=.025):
    if effect_s <= 0 or difference_sd_s <= 0 or not 0 < power < 1 or not 0 < alpha < 1:
        raise ValueError('Specify a positive target effect and paired-difference SD')
    n = math.ceil(((stats.norm.ppf(1-alpha/2) + stats.norm.ppf(power)) * difference_sd_s / effect_s) ** 2)
    return {'pairs_normal_approximation': n, 'effect_s': effect_s, 'difference_sd_s': difference_sd_s,
            'power': power, 'alpha': alpha, 'scope': 'rough paired normal approximation; not validated crossover power; add dropout and period assumptions separately'}
