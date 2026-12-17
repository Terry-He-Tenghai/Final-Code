"""Self-contained, escaped HTML report; no network calls or patient data uploads."""
from html import escape
import json


def write_report(path, rows, summary):
    def h(value):
        return escape(str(value))
    stages = ('W', 'REM', 'N1', 'N2', 'N3', 'UNKNOWN')
    colors = {'W': '#db9f19', 'N1': '#4c9cc6', 'N2': '#3c60b5', 'N3': '#68449d', 'REM': '#c75687', 'UNKNOWN': '#999'}
    width, height, left, top = 1050, 230, 65, 20
    usable = width - left - 20
    svg = []
    for i, s in enumerate(stages):
        y = top + i * 34
        svg.append(f'<text x="0" y="{y + 5}">{"Unscored" if s == "UNKNOWN" else s}</text><path d="M{left} {y}H{width}" stroke="#e4e8ee"/>')
    for i, r in enumerate(rows):
        x = left + i * usable / len(rows)
        y = top + stages.index(r['stage']) * 34
        color = colors[r['stage']]
        svg.append(f'<rect x="{x:.2f}" y="{y - 5}" width="{max(1, usable / len(rows)):.2f}" height="10" fill="{color}"><title>epoch {i + 1}: {r["stage"]}</title></rect>')
    for i in range(6):
        x = left + usable * i / 5
        minute = len(rows) * .5 * i / 5
        svg.append(f'<text x="{x:.2f}" y="220" text-anchor="{"start" if i == 0 else "end" if i == 5 else "middle"}">{minute:g} min</text>')
    table = []
    labels = {'model_prediction': 'Model prediction', 'low_confidence': 'Low model probability; review required', 'short_context': 'Less than five minutes of context; review required',
              'insufficient_contiguous_context': 'Less than 60 seconds of continuous usable input', 'montage_domain_shift': 'Accuracy on this montage is unvalidated; review required'}
    quality_labels = {'high_filtered_amplitude': 'Analysis-band amplitude limit exceeded', 'raw_saturation': 'Raw signal near saturation',
                      'timestamp_gap': 'Sample timestamp gap', 'missing_coverage': 'Incomplete window coverage',
                      'flat_signal': 'Flat raw signal', 'frozen_signal': 'Frozen raw samples',
                      'nonfinite_samples': 'Nonfinite samples', 'flat_analysis_band': 'Flat analysis band'}
    for r in rows:
        confidence = '—' if r['confidence'] is None else f'{r["confidence"]:.1%}'
        probs = r.get('probabilities', {})
        values = ''.join(f'<td>{probs.get(s, 0):.1%}</td>' if s in probs else '<td>—</td>' for s in ('W', 'N1', 'N2', 'N3', 'REM'))
        reason = labels.get(r['reason'], r['reason'])
        for key, value in quality_labels.items():
            reason = reason.replace(':' + key, ': ' + value)
        table.append(f'<tr data-stage="{h(r["stage"])}" data-review="{str(r["review_required"]).lower()}"><td>{r["epoch"] + 1}</td>'
                     f'<td>{r["start_s"]:.2f}–{r["end_s"]:.2f}</td><td><b>{h("Unscored" if r["stage"] == "UNKNOWN" else r["stage"])}</b></td><td>{confidence}</td>{values}'
                     f'<td>{"Available" if r["quality_passed"] else "No estimate"}</td><td>{h(reason)}</td></tr>')
    cards = ''.join(f'<div><b style="color:{colors[s]}">{summary["stage_counts"][s]}</b><span>{"Unscored" if s == "UNKNOWN" else s} epochs / {summary["stage_counts"][s] * .5:g} minutes</span></div>' for s in ('W', 'N1', 'N2', 'N3', 'REM', 'UNKNOWN'))
    note_labels = {
        'Research estimates, not independently scored reference labels or a validated diagnosis.': 'Research estimates, not independently scored reference labels or a validated diagnosis.',
        'Confidence is model probability, not measured accuracy on this customer/device.': 'Confidence is model probability, not measured accuracy on this customer/device.',
        'Offline context includes future epochs; these results must not be described as live closed-loop decisions.': 'Offline context includes future epochs; these results must not be described as live closed-loop decisions.',
        'SHORT_RECORDING: less than five minutes; predictions require careful review.': 'SHORT_RECORDING: less than five minutes; predictions require careful review.',
        'MONTAGE_DOMAIN_SHIFT: actual electrode/reference differs from recommended central EEG derivations; accuracy is unvalidated.': 'MONTAGE_DOMAIN_SHIFT: actual electrode/reference differs from recommended central EEG derivations; accuracy is unvalidated.',
        'CONTEXT_RESET: inference was restarted across invalid epochs; temporal features are relative to each valid block.': 'CONTEXT_RESET: inference was restarted across invalid epochs; temporal features are relative to each valid block.',
        'NO_PREDICTIONS: no continuous, usable block of at least two complete epochs was available.': 'NO_PREDICTIONS: no continuous, usable block of at least two complete epochs was available.',
        'REPLAY_INPUT: this is a replay/synthetic recording, not new human acquisition.': 'REPLAY_INPUT: this is a replay/synthetic recording, not new human acquisition.',
        'INCOMPLETE_SAVE: acquisition marked raw_complete=false; review completeness.': 'INCOMPLETE_SAVE: acquisition marked raw_complete=false; review completeness.',
        'Model was distributed by YASA with older sklearn pickle metadata; load warnings are recorded below.': 'Model was distributed by YASA with older sklearn pickle metadata; load warnings are recorded below.',
    }
    notes = ''.join(f'<li>{h(note_labels.get(n, n))}</li>' for n in summary['notes'])
    model = summary['classifier'] or {}
    path.write_text('''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>EEG Offline Five-stage Results</title><style>body{font-family:system-ui,sans-serif;color:#233145;background:#f4f6fa;margin:0}main{max-width:1180px;margin:auto;padding:36px 22px}h1{font-size:30px}h2{font-size:20px}section{background:white;border:1px solid #dce2eb;border-radius:12px;padding:22px;margin:20px 0}.badge{color:#437b78;font-weight:700}.muted{color:#627187}.cards{display:grid;grid-template-columns:repeat(6,1fr);gap:12px}.cards div{border:1px solid #e5e9ef;padding:16px;border-radius:8px}.cards b{display:block;font-size:30px}.cards span{font-size:13px}table{border-collapse:collapse;width:100%;font-size:13px}td,th{text-align:left;padding:10px;border-bottom:1px solid #e3e8ef;white-space:nowrap}th{background:#edf2f8;position:sticky;top:0}.scroll{overflow:auto;max-height:550px}select{padding:8px;margin:8px}code{overflow-wrap:anywhere}summary{cursor:pointer}li{margin:8px 0}svg{width:100%;min-width:600px;font-size:12px}a{color:#315ba5}@media(max-width:700px){.cards{grid-template-columns:repeat(3,1fr)}}</style><main>
<p class="badge">EEG OFFLINE · Research model estimates</p><h1>Sleep Staging After Acquisition</h1>
<p class="muted">30-second epochs / W, N1, N2, N3, REM / Original acquisition files preserved</p>'''
        + f'<section><b>Input: {h(summary["channels"]["eeg"])}</b>; EOG: {h(summary["channels"]["eog"] or "Not used (EEG-only model)")}<br>'
          f'Electrode: {h(summary["channels"]["eeg_position"])}; reference: {h(summary["channels"]["reference"])}<p>Total {len(rows)} epochs, {len(rows) * .5:g} minutes; available epochs: {summary["quality_passed_epochs"]}. '
          'Engineering checks do not establish physiological validity. Model probability is not measured accuracy on this device.</p></section>'
        + f'<section><div class="cards">{cards}</div></section>'
        + f'<section><h2>Hypnogram</h2><div style="overflow:auto"><svg viewBox="0 0 {width} {height}" role="img" aria-label="30-second estimates in time order">{"".join(svg)}</svg></div><p class="muted">The axis begins at the first saved EEG sample; each bar is 30 seconds. Unscored intervals have no stage estimate and are separate from the five classes.</p></section>'
        + '<section><h2>Epoch results</h2><select id="stage"><option value="">All results</option>'
        + ''.join(f'<option value="{s}">{"Unscored" if s == "UNKNOWN" else s}</option>' for s in (*stages,))
        + '</select><label><input id="review" type="checkbox">Show review-required epochs only</label><div class="scroll"><table><thead><tr><th>Epoch</th><th>Session seconds</th><th>Stage</th><th>Maximum probability</th><th>p_W</th><th>p_N1</th><th>p_N2</th><th>p_N3</th><th>p_REM</th><th>Availability</th><th>Notes</th></tr></thead><tbody>'
        + ''.join(table) + '</tbody></table></div></section>'
        + f'<section><h2>Model and interpretation</h2><p>Software {h(summary["software"])}; model {h(model.get("name", "Not run"))}</p><p class="muted">The model was pretrained on public sleep recordings. Frontal electrodes, the actual reference and short recordings require independent labeled evaluation. Model output is not a reference score.</p><ul>{notes}</ul>'
        + '<p><a href="predictions.csv">Epoch CSV</a> · <a href="preprocessed.csv">Preprocessed waveform CSV</a> · <a href="features.csv">Model features CSV</a> · <a href="summary.json">Metadata JSON</a></p>'
        + f'<details><summary>Processing settings and provenance</summary><pre style="white-space:pre-wrap">{h(json.dumps(summary, ensure_ascii=False, indent=2))}</pre></details></section>'
        + '''<script>const stage=document.getElementById('stage'),review=document.getElementById('review');function filter(){document.querySelectorAll('tbody tr').forEach(r=>r.hidden=(stage.value&&r.dataset.stage!==stage.value)||(review.checked&&r.dataset.review!=='true'))}stage.onchange=filter;review.onchange=filter;</script></main></html>''', encoding='utf-8')
