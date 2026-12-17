"""Five-stage evaluation from independent labels, with no acquisition imports.

Training hook: write_evaluation(y_test_names, model.predict(X_test), new_output).
CLI: python -m offline_sleep.evaluation --help
No training, probability-to-label guessing, or changes to online decisions.
"""
from __future__ import annotations

import argparse
import base64
import csv
from datetime import datetime, timezone
from html import escape
import io
import json
import math
from pathlib import Path
import sys
import warnings

STAGES = ("W", "N1", "N2", "N3", "REM")
VERSION = "sleep-confusion-matrix-en-20261103"
SPLITS = ("independent_test", "validation", "training", "unspecified")
UNSCORED = {"", "UNKNOWN", "UNSCORED", "UNK", "?", "NA", "N/A"}


def stage_name(value):
    """Do not guess numeric encodings: sleep datasets use different conventions."""
    text = "" if value is None else str(value).strip().upper()
    if text == "R":
        text = "REM"
    if text in STAGES:
        return text
    if text in UNSCORED:
        return None
    raise ValueError(f"Unsupported stage {value!r}. Use W, N1, N2, N3 or REM. Decode numeric labels using the original dataset mapping first.")


def read_rows(path):
    path = Path(path).expanduser().resolve()
    if path.suffix.lower() == ".jsonl":
        with path.open(encoding="utf-8-sig") as stream:
            rows = [json.loads(line) for line in stream if line.strip()]
        if any(not isinstance(row, dict) for row in rows):
            raise ValueError("JSONL requires one classification object per line.")
        return rows
    if path.suffix.lower() != ".csv":
        raise ValueError("Select a CSV or classifications.jsonl. Raw EEG values are not reference stage labels.")
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if not reader.fieldnames or len(set(reader.fieldnames)) != len(reader.fieldnames):
            raise ValueError("CSV requires unique column headers.")
        rows = list(reader)
    if any(None in row or any(value is None for value in row.values()) for row in rows):
        raise ValueError("CSV row/column counts do not match.")
    return rows


def _required(rows, fields):
    if not rows:
        raise ValueError("The input has no data rows.")
    for i, row in enumerate(rows, 2):
        for name in fields:
            if name not in row:
                raise ValueError(f"Row {i} is missing column: {name}")


def _intervals(rows):
    _required(rows, ("start_s", "end_s"))
    result = {}
    for i, row in enumerate(rows, 2):
        try:
            start, end = float(row["start_s"]), float(row["end_s"])
        except (TypeError, ValueError) as exc:
            raise ValueError(f"Row {i} has invalid start_s/end_s seconds.") from exc
        if not math.isfinite(start) or not math.isfinite(end) or start < 0 or abs(end-start-30) > 1e-6:
            raise ValueError(f"Row {i} must describe a complete 30-second epoch on a nonnegative timeline.")
        key = (round(start*1_000_000), round(end*1_000_000))
        if key in result:
            raise ValueError("Duplicate epochs: use one session and one prediction per epoch.")
        result[key] = row
    keys = sorted(result)
    if any(current[0] < previous[1]-1 for previous, current in zip(keys, keys[1:])):
        raise ValueError("Overlapping epochs: align reference and predictions to the same 30-second grid first.")
    return result


def load_paired(path, true_column="y_true", pred_column="y_pred", id_column=None):
    rows = read_rows(path)
    _required(rows, (true_column, pred_column))
    if true_column == pred_column:
        raise ValueError("Reference and prediction cannot use the same column.")
    if id_column is None and all("sample_id" in row for row in rows):
        id_column = "sample_id"
    if id_column:
        _required(rows, (id_column,))
    ids = [str(row[id_column]).strip() if id_column else str(i) for i, row in enumerate(rows)]
    return [row[true_column] for row in rows], [row[pred_column] for row in rows], ids, {
        "mode": "paired_predictions", "input": str(Path(path).expanduser().resolve()),
        "true_column": true_column, "prediction_column": pred_column, "id_column": id_column}


def load_aligned(predictions, reference, pred_column="stage", true_column="true_stage"):
    """Join by saved time intervals, never row order, prediction receipt, or GUI polls.

    A reference epoch with no prediction is counted separately. A
    prediction without a reference is audited as unscored, not used as truth.
    Rounded microseconds absorb serialization noise, not clock-origin offsets.
    """
    pred_rows, true_rows = read_rows(predictions), read_rows(reference)
    _required(pred_rows, (pred_column,))
    _required(true_rows, (true_column,))
    if Path(predictions).expanduser().resolve() == Path(reference).expanduser().resolve() and pred_column == true_column:
        raise ValueError("Reference and prediction cannot be the same column of the same file.")
    pred, truth = _intervals(pred_rows), _intervals(true_rows)
    if not pred.keys() & truth.keys():
        raise ValueError("No matching 30-second intervals. Check start_s/end_s and the session origin; reference labels are never shifted automatically.")
    keys = sorted(pred.keys() | truth.keys())
    _intervals([{"start_s": start/1e6, "end_s": end/1e6} for start, end in keys])
    return ([truth.get(k, {}).get(true_column) for k in keys],
            [pred.get(k, {}).get(pred_column) for k in keys],
            [f"{a/1e6:.6f}:{b/1e6:.6f}" for a, b in keys], {
                "mode": "saved_epoch_alignment", "predictions": str(Path(predictions).expanduser().resolve()),
                "reference": str(Path(reference).expanduser().resolve()), "prediction_column": pred_column,
                "true_column": true_column, "time_key": "start_s/end_s rounded to microseconds",
                "matched_intervals": len(pred.keys() & truth.keys()),
                "reference_intervals_without_prediction": len(truth.keys()-pred.keys()),
                "prediction_intervals_without_reference": len(pred.keys()-truth.keys())})


def make_reference_template(predictions, output):
    rows = _intervals(read_rows(predictions))
    output = Path(output).expanduser().resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["start_s", "end_s", "true_stage"])
        for start, end in sorted(rows):
            writer.writerow([f"{start/1e6:.6f}", f"{end/1e6:.6f}", ""])
    return output


def compute_evaluation(y_true, y_pred, *, sample_ids=None):
    import numpy as np
    from sklearn.metrics import accuracy_score, cohen_kappa_score, confusion_matrix, precision_recall_fscore_support

    truth, pred = list(y_true), list(y_pred)
    if len(truth) != len(pred) or not truth:
        raise ValueError("Reference and prediction arrays must be nonempty and have equal lengths.")
    ids = [str(i) for i in range(len(truth))] if sample_ids is None else [str(x).strip() for x in sample_ids]
    if len(ids) != len(truth) or any(not x for x in ids) or len(set(ids)) != len(ids):
        raise ValueError("sample_id must correspond one-to-one with samples, be nonempty and be unique.")
    truth = [stage_name(x) for x in truth]
    pred = [stage_name(x) for x in pred]
    included = [i for i, label in enumerate(truth) if label in STAGES]
    if not included:
        raise ValueError("No W/N1/N2/N3/REM reference labels. Add independent reference scores before generating a matrix.")
    actual, predicted = [truth[i] for i in included], [pred[i] for i in included]
    paired = [i for i, label in enumerate(predicted) if label in STAGES]
    paired_actual, paired_predicted = [actual[i] for i in paired], [predicted[i] for i in paired]
    # The matrix has exactly five classes. Unavailable predictions affect
    # coverage and overall-reference accuracy, never become a sixth class.
    matrix = (confusion_matrix(paired_actual, paired_predicted, labels=list(STAGES))
              if paired else np.zeros((5, 5), dtype=int))
    support = matrix.sum(axis=1)
    full_support = np.array([actual.count(name) for name in STAGES])
    normalized = np.divide(matrix, support[:, None], out=np.zeros_like(matrix, dtype=float), where=support[:, None] != 0)
    precision, recall, f1, _ = (precision_recall_fscore_support(paired_actual, paired_predicted, labels=list(STAGES), zero_division=0)
                              if paired else (np.zeros(5), np.zeros(5), np.zeros(5), support))
    predicted_support = matrix.sum(axis=0)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        kappa = float(cohen_kappa_score(paired_actual, paired_predicted, labels=list(STAGES))) if paired else math.nan
    total = len(included)
    per_class = []
    for i, name in enumerate(STAGES):
        per_class.append({"stage": name, "reference_support": int(full_support[i]), "support": int(support[i]), "predicted": int(predicted_support[i]),
                          "precision": float(precision[i]) if predicted_support[i] else None,
                          "recall": float(recall[i]) if support[i] else None,
                          "f1": float(f1[i]) if support[i]+predicted_support[i] else None,
                          "recall_all_reference": float(matrix[i, i]/full_support[i]) if full_support[i] else None,
                          "unavailable_predictions": int(full_support[i]-support[i])})
    metrics = {"labelled_epochs": total, "input_epochs": len(truth),
               "unlabelled_epochs_excluded": len(truth)-total,
               "evaluated_epochs": len(paired),
               "unavailable_predictions": total-len(paired),
               "prediction_coverage": float(len(paired)/total),
               "accuracy_evaluated_epochs": float(accuracy_score(paired_actual, paired_predicted)) if paired else None,
               "accuracy_all_reference_including_unavailable_as_incorrect": float(np.trace(matrix)/total),
               "macro_f1_fixed_five_zero_division_0": float(np.mean(f1)) if paired else None,
               "macro_f1_evaluated_reference_present_classes": float(np.mean(f1[support > 0])) if paired else None,
               "weighted_f1": float(np.dot(f1, support)/len(paired)) if paired else None,
               "balanced_accuracy_evaluated_reference_present_classes": float(np.mean(recall[support > 0])) if paired else None,
               "cohen_kappa": kappa if math.isfinite(kappa) else None,
               "reference_classes_present": [s for i, s in enumerate(STAGES) if full_support[i]],
               "reference_classes_absent": [s for i, s in enumerate(STAGES) if not full_support[i]],
               "reference_classes_without_evaluable_predictions": [s for i, s in enumerate(STAGES) if full_support[i] and not support[i]]}
    audit = [{"sample_id": ids[i], "y_true": t, "y_pred": p, "included": t in STAGES and p in STAGES,
              "correct": t == p if t in STAGES and p in STAGES else None,
              "exclusion_reason": ("reference_unscored" if t not in STAGES else "prediction_unavailable" if p not in STAGES else "")}
             for i, (t, p) in enumerate(zip(truth, pred))]
    return {"software": VERSION, "true_labels": list(STAGES), "prediction_labels": list(STAGES),
            "matrix_counts": matrix.tolist(), "matrix_row_normalized": normalized.tolist(),
            "normalization": "each row divided by paired, five-class reference epochs of that class; unavailable predictions reported separately",
            "metrics": metrics, "per_class": per_class, "audit": audit}


def _plot_report(result):
    import numpy as np
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    counts = np.asarray(result["matrix_counts"])
    fractions = np.asarray(result["matrix_row_normalized"])
    ncols = 5
    columns = list(STAGES)
    fig = Figure(figsize=(13.4, 5.8), layout="constrained")
    FigureCanvasAgg(fig)
    axes = fig.subplots(1, 2)
    for ax, values, title, percent in zip(axes, (counts[:, :ncols], fractions[:, :ncols]),
                                         ("Epoch counts", "Percentage of reference stage"), (False, True)):
        im = ax.imshow(values, cmap="Blues", vmin=0, vmax=1 if percent else max(1, int(counts.max())))
        ax.set_xticks(range(ncols), columns, rotation=25 if ncols == 6 else 0)
        ax.set_yticks(range(5), STAGES)
        ax.set_xlabel("Predicted stage")
        ax.set_ylabel("Reference stage")
        ax.set_title(title, fontsize=12, pad=12)
        for row in range(5):
            absent = result["per_class"][row]["support"] == 0
            for col in range(ncols):
                val = values[row, col]
                text = "N/A" if absent and percent else (f"{val:.1%}" if percent else str(int(val)))
                limit = .5 if percent else max(1, int(counts.max()))/2
                ax.text(col, row, text, ha="center", va="center", fontsize=10,
                        color="white" if val > limit else "#17334b")
        fig.colorbar(im, ax=ax, fraction=.045, pad=.03, label="Fraction" if percent else "Epochs")
    metadata = result.get("metadata", {})
    fig.suptitle("Sleep-stage confusion matrix | W / N1 / N2 / N3 / REM\n"
                 f"Split: {metadata.get('split', 'unspecified')} | Evaluated / Reference: {result['metrics']['evaluated_epochs']} / {result['metrics']['labelled_epochs']} | "
                 f"Unavailable: {result['metrics']['unavailable_predictions']}", fontsize=12)
    png, svg = io.BytesIO(), io.BytesIO()
    fig.savefig(png, format="png", dpi=200)
    fig.savefig(svg, format="svg")
    return png.getvalue(), svg.getvalue()


def _write_csv(path, fields, rows):
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def _html_report(result, png):
    h = lambda x: escape(str(x))
    pct = lambda x: "—" if x is None else f"{x:.1%}"
    m, metadata = result["metrics"], result["metadata"]
    rows = "".join(f'<tr><th>{r["stage"]}</th><td>{r["reference_support"]}</td><td>{r["support"]}</td><td>{r["predicted"]}</td>'
                   f'<td>{pct(r["precision"])}</td><td>{pct(r["recall"])}</td><td>{pct(r["f1"])}</td>'
                   f'<td>{r["unavailable_predictions"]}</td></tr>' for r in result["per_class"])
    cards = "".join(f"<div><b>{h(value)}</b><span>{label}</span></div>" for value, label in (
        (f'{m["evaluated_epochs"]} / {m["labelled_epochs"]}', "Evaluated pairs / all reference epochs"),
        (pct(m["accuracy_evaluated_epochs"]), "Accuracy on evaluated pairs"),
        (pct(m["macro_f1_fixed_five_zero_division_0"]), "Macro-F1 (fixed five classes)"),
        (pct(m["prediction_coverage"]), "Prediction coverage of reference epochs")))
    missing = "/".join(m["reference_classes_absent"]) or "None"
    split = {"independent_test": "Independent test set (caller declaration)", "validation": "Validation set (caller declaration)",
             "training": "Training-set predictions; not independent test accuracy", "unspecified": "Data split not specified"}[metadata["split"]]
    return '''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Five-stage Sleep Confusion Matrix</title><style>
body{margin:0;background:#f2f6fa;color:#19334b;font:16px/1.65 system-ui,sans-serif}main{max-width:1160px;margin:auto;padding:30px 18px}
h1{font-size:28px}h2{font-size:20px}section{background:white;border:1px solid #d9e4ee;border-radius:12px;padding:22px;margin:20px 0;min-width:0}
.cards{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:14px}.cards b,.cards span{display:block}.cards b{font-size:27px}.cards span{font-size:13px}
img{width:100%;height:auto}.scroll{overflow:auto}table{width:100%;border-collapse:collapse;white-space:nowrap}th,td{text-align:right;border-bottom:1px solid #dce5ee;padding:10px}
th:first-child{text-align:left}pre{white-space:pre-wrap;overflow-wrap:anywhere;font-size:13px}button{padding:8px 16px;background:white;border:1px solid #9fb4c8;border-radius:6px;cursor:pointer}
@media(max-width:650px){.cards{grid-template-columns:repeat(2,minmax(0,1fr))}section{padding:14px}h1{font-size:24px}}@media print{button{display:none}body{background:white}section{break-inside:avoid}}</style><main>
<button onclick="window.print()">Print / Save PDF</button><h1>Five-stage Sleep Confusion Matrix</h1>'''+f'''
<p>Model: {h(metadata['model_name'])} · Dataset: {h(metadata['dataset_name'])}<br>Reference source: {h(metadata['reference_source'])}<br>Evaluation split: {h(split)}</p>
<section><div class="cards">{cards}</div></section>
<section><h2>Reference stages × Model predictions</h2><p>Rows are reference stages; columns are predictions. The diagonal counts correct classifications. Left: epoch counts. Right: percentages normalized by evaluated reference rows.</p>
<img alt="Count and row-percentage confusion matrices" src="data:image/png;base64,{base64.b64encode(png).decode('ascii')}">
<p>Reference epochs without a five-class prediction: {m['unavailable_predictions']} ; counted separately, without adding a class to the 5×5 matrix. Epochs excluded without reference labels: {m['unlabelled_epochs_excluded']} . Reference classes absent: {h(missing)}. N/A indicates no evaluable pairs for that class.</p>
<p>Correctly classified / all reference epochs: {pct(m['accuracy_all_reference_including_unavailable_as_incorrect'])} (correct predictions / all reference epochs; missing predictions are not counted as correct). Read matrix accuracy together with coverage.</p></section>
<section><h2>Per-stage Metrics</h2><div class="scroll"><table><thead><tr><th>Stage</th><th>All reference</th><th>Evaluated pairs</th><th>Predicted count</th><th>Precision</th><th>Recall</th><th>F1</th><th>Unavailable count</th></tr></thead><tbody>{rows}</tbody></table></div>
<p>Precision, recall and F1 in this table use evaluated pairs only. Fixed-five macro-F1 uses all five labels with zero division set to 0. If classes are absent, also inspect the present-class macro-F1 in metrics.json. Undefined values are shown as a dash. If there are no predictions, evaluated-pair accuracy and F1 are undefined.</p></section>
<section><h2>Interpretation</h2><p>This report evaluates the submitted label pairs. Reference scoring and subject separation are not independently verified by this tool. Use held-out subjects after model selection. Randomly splitting neighboring epochs from the same person does not establish performance on unseen people.</p>
<p>Do not copy model predictions into reference labels. Evaluate raw online stage, stabilized display and offline re-analysis separately. This report alone does not establish accuracy on household recordings.</p></section>
<section><details><summary>Full Evaluation Metadata</summary><pre>{h(json.dumps({k:v for k,v in result.items() if k != 'audit'},ensure_ascii=False,indent=2,allow_nan=False))}</pre></details></section></main></html>'''


def write_evaluation(y_true, y_pred, output, *, model_name="Not specified", dataset_name="Not specified",
                     reference_source="Not specified", split="unspecified", sample_ids=None, provenance=None):
    """Export after model.fit, using label names from a held-out set.

    output must be a NEW directory. These functions never fit a model or use
    model predictions to generate reference labels. Numeric class encodings
    must first be decoded using the training dataset's own label mapping.
    """
    if split not in SPLITS:
        raise ValueError("split must be one of: "+", ".join(SPLITS))
    output = Path(output).expanduser().resolve()
    if output.exists():
        raise FileExistsError("Output already exists. Choose a new folder to retain earlier results.")
    result = compute_evaluation(y_true, y_pred, sample_ids=sample_ids)
    result["metadata"] = {"created_utc": datetime.now(timezone.utc).isoformat(), "model_name": str(model_name),
                          "dataset_name": str(dataset_name), "reference_source": str(reference_source),
                          "split": split, "split_independence_verified_by_tool": False,
                          "provenance": provenance or {"mode": "training_array_hook"}}
    png, svg = _plot_report(result)
    html = _html_report(result, png)
    output.mkdir(parents=True, exist_ok=False)
    (output/"confusion_matrix.png").write_bytes(png)
    (output/"confusion_matrix.svg").write_bytes(svg)
    for suffix, key in (("counts", "matrix_counts"), ("row_normalized", "matrix_row_normalized")):
        matrix = result[key]
        labels = list(STAGES)
        rows = [{"reference_stage": stage, **dict(zip(labels, matrix[i]))} for i, stage in enumerate(STAGES)]
        _write_csv(output/f"confusion_matrix_{suffix}.csv", ["reference_stage", *labels], rows)
    _write_csv(output/"classification_report.csv", list(result["per_class"][0]), result["per_class"])
    _write_csv(output/"paired_predictions.csv", list(result["audit"][0]), result["audit"])
    summary = {k: v for k, v in result.items() if k != "audit"}
    (output/"metrics.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")
    (output/"report.html").write_text(html, encoding="utf-8")
    return output


def parser():
    p = argparse.ArgumentParser(description="Five-class sleep-stage confusion matrix from independent reference labels.")
    source = p.add_mutually_exclusive_group(required=True)
    source.add_argument("--input", help="Paired CSV with reference/prediction columns, default y_true,y_pred")
    source.add_argument("--predictions", help="Online classifications.csv/jsonl or offline predictions.csv, aligned by start_s/end_s")
    source.add_argument("--make-reference", help="Create a blank reference CSV using the saved 30-second windows")
    p.add_argument("--reference", help="Reference CSV: start_s,end_s,true_stage")
    p.add_argument("--output", required=True, help="NEW report directory, or NEW CSV file for a reference template")
    p.add_argument("--true-column", help="Reference label column; defaults to y_true for pairs or true_stage for reference CSV")
    p.add_argument("--pred-column", help="Prediction column; defaults to y_pred for pairs or stage for saved epochs; stable_stage selects the display")
    p.add_argument("--id-column", help="Pair ID column; defaults to sample_id when present")
    p.add_argument("--model-name", default="YASA/LightGBM (specify actual model and version)")
    p.add_argument("--dataset-name", default="Not specified")
    p.add_argument("--reference-source", default="Not specified")
    p.add_argument("--split", choices=SPLITS, default="unspecified")
    return p


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        if args.make_reference:
            print("Blank reference template: "+str(make_reference_template(args.make_reference, args.output)))
            print("Fill true_stage using independent scores. Predictions are not copied into reference labels.")
            return 0
        if args.input:
            if args.reference:
                raise ValueError("--input paired input does not use --reference; use --predictions for a separate reference file.")
            data = load_paired(args.input, args.true_column or "y_true", args.pred_column or "y_pred", args.id_column)
        else:
            if not args.reference:
                raise ValueError("--predictions requires --reference. Without labels, create a blank template with --make-reference.")
            data = load_aligned(args.predictions, args.reference, args.pred_column or "stage", args.true_column or "true_stage")
        truth, pred, ids, provenance = data
        target = write_evaluation(truth, pred, args.output, sample_ids=ids, provenance=provenance,
                                  model_name=args.model_name, dataset_name=args.dataset_name,
                                  reference_source=args.reference_source, split=args.split)
        print("Done: "+str(target/"report.html"))
        print("PNG / SVG / CSV / metrics.json  saved.")
        return 0
    except (OSError, ValueError, ImportError) as exc:
        print("Cannot generate report: "+str(exc), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
