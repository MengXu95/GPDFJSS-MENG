"""Verify the Java ablation audit and render the manuscript's two-profile table."""

import argparse
import json
import runpy
import shutil
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.spatial.distance import cdist
from scipy.stats import rankdata


ROOT = Path(__file__).resolve().parent
CURRENT = runpy.run_path(str(ROOT.parent / "analyze_generation50.py"))
SHARED = CURRENT["SHARED"]
METHODS = ["no-transfer", "full"]
METRICS = ["HVJoint", "IGDJoint", "GDJoint"]
IDENTITY = ["Algorithm", "Group", "Task", "Seed", "Scenario"]


def publish(audit):
    digest, properties, frame = (CURRENT[name] for name in ("digest", "properties", "frame"))
    completion = properties(audit / "completed.properties")
    assert completion["status"] == "COMPLETED"
    for key, value in completion.items():
        if key.startswith("sha256."):
            assert digest(audit / key.removeprefix("sha256.")) == value, key
    settings = properties(audit / "protocol.properties")
    assert settings["format"] == "mpslgp-transfer-ablation-v3", "Regenerate the audit with the current Java runner."
    assert settings["final.generation"] == "50" and settings["preference.runtime.version"] == "2"
    manifest = frame(audit / "input-manifest.csv")
    for row in manifest[["Artifact", "SHA256"]].drop_duplicates().itertuples(index=False):
        assert digest(Path(row.Artifact)) == row.SHA256, row.Artifact
    runs = frame(audit / "per-run.csv").set_index(IDENTITY)
    held_out = manifest[manifest.Artifact.str.endswith("preference-results.csv")].set_index(IDENTITY)
    targets = [(group, task, scenario) for group, scenarios in CURRENT["GROUPS"].items()
               for task, scenario in enumerate(scenarios)]
    expected = {(method, group, task, seed, scenario) for group, task, scenario in targets
                for method in METHODS for seed in range(30)}
    assert runs.index.is_unique and held_out.index.is_unique and set(runs.index) == set(held_out.index) == expected

    pools = {scenario: [] for scenario in range(1, 11)}
    raw = {}
    for key, path in held_out.Artifact.items():
        folder = Path(path).parent
        spec = properties(folder / "test.properties")
        CURRENT["expect"](spec, {"training.comparison.protocol": CURRENT["PROTOCOL"], "generation": 50,
                                 "training.generations": 51, "test.seed": 968356, "preferences": 200,
                                 "replications": 30, "smoke": "false"}, folder)
        outcomes = frame(Path(path))
        CURRENT["preference_grid"](outcomes, path)
        points = outcomes[CURRENT["OBJECTIVES"]].to_numpy()
        valid = np.isfinite(points).all(axis=1) & (points >= 0).all(axis=1)
        assert valid.any() and runs.loc[key, "InvalidPreferences"] == int((~valid).sum()), path
        raw[key] = points[valid]
        pools[key[-1]].append(raw[key])
    references = {}
    for scenario, arrays in pools.items():
        points = np.concatenate(arrays)
        lower, upper = points.min(axis=0), points.max(axis=0)
        assert (upper > lower).all(), scenario
        ref = SHARED["SHARED"]["nondominated"]((points - lower) / (upper - lower))
        recorded = frame(audit / f"scenario.{scenario}.reference.csv").to_numpy()
        assert np.allclose(ref, recorded[np.lexsort((recorded[:, 1], recorded[:, 0]))], rtol=0, atol=1e-12)
        references[scenario] = (lower, upper, ref)
    for key, points in raw.items():
        lower, upper, ref = references[key[-1]]
        normalized = (points - lower) / (upper - lower)
        distances = cdist(normalized, ref)
        thresholds = np.unique(np.r_[normalized[:, 0], 1.1])
        hv = sum((right - left) * (1.1 - normalized[normalized[:, 0] <= left, 1].min())
                 for left, right in zip(thresholds[:-1], thresholds[1:])) / 1.21
        assert np.allclose(runs.loc[key, METRICS], [hv, distances.min(axis=0).mean(), distances.min(axis=1).mean()],
                           rtol=0, atol=1e-12), key

    means = frame(audit / "mean-std.csv").set_index(["Algorithm", "Group", "Task", "Scenario"])
    tests = frame(audit / "paired-tests.csv").set_index(["Group", "Task", "Scenario", "Metric"]).sort_index()
    assert means.index.is_unique and tests.index.is_unique
    assert len(means) == 36 and len(tests) == 54 and set(tests.Comparator) == {"no-transfer"}
    rows = []
    for group, task, scenario in targets:
        cells = [group, str(scenario)]
        for metric in METRICS:
            target = (group, task, scenario)
            samples = [runs.xs((method, *target), level=["Algorithm", "Group", "Task", "Scenario"])[metric].sort_index().to_numpy()
                       for method in METHODS]
            direction = 1 if metric == "HVJoint" else -1
            gains = direction * (samples[1] - samples[0])
            nonzero = gains[gains != 0]
            ranks = rankdata(np.abs(nonzero))
            positive, negative = ranks[nonzero > 0].sum(), ranks[nonzero < 0].sum()
            test = tests.loc[(*target, metric)]
            assert (positive, negative) == (test.PositiveRankSum, test.NegativeRankSum)
            p = SHARED["STATISTICS"]["exact_signed_rank"](gains)
            assert abs(p - test.PValue) < 1e-14 and test.Runs == 30
            symbol = "=" if p > .05 or positive == negative else r"\uparrow" if positive > negative else r"\downarrow"
            assert test.Decision == {"=": "Not significant", r"\uparrow": "Full better",
                                     r"\downarrow": "no-transfer better"}[symbol]
            tests.loc[(*target, metric), "TableSymbol"] = symbol
            values = [means.loc[(method, *target)] for method in METHODS]
            best = max(direction * row[metric + "Mean"] for row in values)
            for index, (row, sample) in enumerate(zip(values, samples)):
                mean, sd = row[metric + "Mean"], row[metric + "Std"]
                assert row.Runs == len(sample) == 30 and np.allclose([mean, sd], [sample.mean(), sample.std(ddof=1)], rtol=0, atol=1e-12)
                cell = f"{mean:.3f}({sd:.3f})"
                if direction * mean == best:
                    cell = r"\textbf{" + cell + "}"
                cells.append(cell + "$(" + symbol + ")$" if index == 0 else cell)
        rows.append(" & ".join(cells) + r" \\")
    (ROOT / "table-rows.tex").write_text("\\newcommand{\\GenerationFiftyAblationRows}{%\n" + "\n".join(rows) + "\n}\n",
                                        encoding="utf-8")
    tests.reset_index().to_csv(ROOT / "paired-tests.csv", index=False)
    for file in ("per-run.csv", "mean-std.csv", "invalid-preferences.csv", "input-manifest.csv"):
        shutil.copyfile(audit / file, ROOT / file)
    protocol = {"comparison": CURRENT["PROTOCOL"], "generation": 50, "paired_tasks": len(runs) // 2, "seed_pairs_per_target": 30,
                "reference": "Valid Full and No-Transfer outcomes pooled per scenario across groups and seeds",
                "invalid_rows": runs.groupby(level="Algorithm").InvalidPreferences.sum().to_dict(),
                "table": "Unadjusted two-sided exact paired Wilcoxon at 0.05; arrows show Full relative to No-Transfer"}
    (ROOT / "protocol.json").write_text(json.dumps(protocol, indent=2) + "\n", encoding="utf-8")
    print("PASS: verified all 1,080 task scores against raw outcomes, 54 paired tests and 108 formatted table cells.")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run without -O so validation remains enabled.")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("audit", type=Path, help="Completed output from the Java generation-50 transfer ablation")
    publish(parser.parse_args().audit)
