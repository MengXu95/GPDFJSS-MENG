import argparse
import hashlib
import json
import re
import runpy
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr


ROOT = Path(__file__).resolve().parent
LEGACY = ROOT.parent if (ROOT.parent / "latest-20261106").exists() else ROOT.parents[2] / "paper-draft-V2" / "results"
OLD = LEGACY / "latest-20261106"
PREVIOUS = LEGACY / "same-population-budget-20261120" / "analyze_same_budget.py"
SHARED = runpy.run_path(str(PREVIOUS))
GROUPS, METHODS = SHARED["GROUPS"], SHARED["METHODS"]
DATA = SHARED["DATA"] / "same-population-budget-aligned-v2-generation50"
PROTOCOL = "aligned-v2-generation50"
GENERATION = 50
OBJECTIVES = ["TestFitness0", "TestFitness1"]
digest, frame, properties = SHARED["digest"], SHARED["frame"], SHARED["properties"]


def allocation(total, tasks, task, seed):
    share, remaining = divmod(total, tasks)
    return share + ((task - seed) % tasks < remaining)


def expect(values, expected, source):
    for key, value in expected.items():
        assert values.get(key) == str(value), (source, key, values.get(key), value)


def objective_names(scenario):
    return ("max-flowtime", "max-weighted-tardiness") if scenario <= 5 else ("max-weighted-flowtime", "max-tardiness")


def check_problem(params, prefix, scenario, source):
    fields = {"objectives": 2, "objectives.0": objective_names(scenario)[0],
              "objectives.1": objective_names(scenario)[1], "sim-seed": 0, "rotate-sim-seed": "true", "sim-models": 1}
    settings = {"num-jobs": 5000, "warmup-jobs": 1000, "replications": 1, "num-machines": 10,
                "min-num-operations": 2, "max-num-operations": 10, "due-date-factor": "1.5"}
    fields.update({"sim-models.0." + key: value for key, value in settings.items()})
    expect(params, {prefix + "." + key: value for key, value in fields.items()}, source)
    assert float(params[prefix + ".sim-models.0.util-level"]) == round(.70 + ((scenario - 1) % 5) * .05, 2), source


def check_params(params, source, method, population, elites, tasks, task, seed):
    expect(params, {"comparison.protocol": PROTOCOL, "comparison.tasks": tasks, "comparison.task": task,
                    "comparison.population.total": 1000, "comparison.elites.total": 10, "pop.subpop.0.size": population,
                    "breed.elite.0": elites, "generations": 51, "seed.0": seed, "evalthreads": 1, "breedthreads": 1,
                    "quit-on-run-complete": "false", "checkpoint": "false", "select.tournament.pick-worst": "false",
                    "select.tournament.size": 7, "pop.subpop.0.species.ind.numtrees": 2,
                    "pop.subpop.0.species.pipe.source.0": "yimei.jss.algorithm.multipletreegp.AllIndexAllSwapCrossoverPipeline",
                    "pop.subpop.0.species.pipe.source.0.prob": "0.80", "pop.subpop.0.species.pipe.source.1.prob": "0.15",
                    "pop.subpop.0.species.pipe.source.2.prob": "0.05"}, source)
    if method == "NSGPII":
        expect(params, {"terminals-from": "relative",
                        "breed": "mengxu.algorithm.multiobjective.NSGPII.NSGA2BreederNoEnvironmentalSelection",
                        "eval": "mengxu.algorithm.multiobjective.NSGPII.NSGA2EvaluatorNoEnvironmentalSelection"}, source)
    else:
        expect(params, {"compare-criteria": "IGD", "normalisation": 1, "terminal-normalisation": 2,
                        "num-preferences-for-HV": 101, "mpslgp.preference-runtime-version": 2,
                        "terminals-from": "relative_with_preference", "use-brood-recombination": "true",
                        "topN-from-pareto-front": "false"}, source)
    if method == "MPSLGP":
        expect(params, {"mpslgp.num-tasks": tasks, "mpslgp.task-allocation-offset": seed % tasks,
                        "mpslgp.adaptive-transfer": "true", "mpslgp.use-no-transfer-gate": "true",
                        "mpslgp.contribution-aware-task-inheritance": "true"}, source)


def preference_grid(data, source):
    assert np.array_equal(data.PreferenceIndex, np.arange(200)), source
    assert np.allclose(data.Weight0, np.arange(200) / 199, rtol=0, atol=1e-12), source
    assert np.allclose(data.Weight1, np.arange(199, -1, -1) / 199, rtol=0, atol=1e-12), source


def final_statistics(path):
    text = path.read_text(encoding="utf-8")
    assert [int(value) for value in re.findall(r"(?m)^Generation: (\d+)[ \t]*$", text)] == list(range(51)), path
    return text


def load_inputs():
    sources, records, times = {}, [], {}

    def remember(path, expected=None):
        key = str(path)
        if key not in sources:
            sources[key] = digest(path)
        if expected is not None:
            assert sources[key] == expected, path
        return sources[key]

    def read(path, expected=None):
        remember(path, expected)
        return properties(path)

    def test_scenario(spec, scenario, path):
        expect(spec, {"test.seed": 968356, "smoke": "false", "objective.0": objective_names(scenario)[0],
                      "objective.1": objective_names(scenario)[1]}, path)
        name, load, due = spec["test.set"].split("-")
        assert name == "missing" and float(load) == round(.70 + ((scenario - 1) % 5) * .05, 2) and float(due) == 1.5, path

    def record(method, group, task, scenario, seed, data, path):
        return SHARED["make_record"](method, group, task, scenario, seed, data, path, GENERATION)

    def training_time(folder, seed, wall_seconds):
        seconds = SHARED["elapsed"](folder, seed, remember, GENERATION)
        assert seconds <= float(wall_seconds) + 2, folder
        return seconds

    for script in [Path(__file__), PREVIOUS, OLD / "analyze_three_generation49.py", OLD / "plot_table_vi.py",
                   OLD / "analyze_ablation.py", ROOT / "plot_learned_trees.py", OLD / "analyze_learned_trees.py",
                   LEGACY / "latest-20261104" / "analyze_pslgp49.py",
                   LEGACY / "latest-20261103" / "build_result_figures.py"]:
        remember(script)

    for group, scenarios in GROUPS.items():
        for seed in range(30):
            run = DATA / "MPSLGP" / "training" / "full" / "IGD" / group / f"run{seed:02d}"
            trained = read(run / "completed.properties")
            expect(trained, {"status": "COMPLETED", "exit.code": 0, "preference.runtime.version": 2}, run)
            metadata = read(run / "run.properties")
            expect(metadata, {"algorithm": "full", "indicator": "IGD", "scenario": group, "run": seed,
                              "smoke": "false", "configuration.sha256": trained["configuration.sha256"]}, run)
            assert json.loads(metadata["benchmark.tasks"]) == scenarios, run
            train = run / trained["attempt"]
            param_path, stats = train / "effective.params", train / f"job.{seed}.out.stat"
            params = read(param_path, trained["sha256.effective.params"])
            check_params(params, param_path, "MPSLGP", 1000, 10, len(scenarios), -1, seed)
            remember(stats, trained["sha256." + stats.name])
            text = final_statistics(stats)
            times["MPSLGP", group, -1, seed] = training_time(train, seed, trained["duration.seconds"])
            for task, scenario in enumerate(scenarios):
                check_problem(params, f"eval.problem.{task}.eval-model", scenario, param_path)
                directory = DATA / "MPSLGP" / "tests" / "full" / "IGD" / group / run.name / f"task{task:02d}"
                marker = read(directory / "completed.properties")
                expect(marker, {"status": "COMPLETED", "preference.runtime.version": 2}, directory)
                test = directory / marker["attempt"]
                spec = read(test / "test.properties", marker["configuration.sha256"])
                expect(spec, {"algorithm": "full", "indicator": "IGD", "generation": GENERATION,
                              "scenario": group, "benchmark.scenario": scenario, "task": task, "run": seed,
                              "preferences": 200, "replications": 30, "terminal.normalisation": 2,
                              "training.population.total": 1000, "training.generations": 51,
                              "training.comparison.protocol": PROTOCOL, "training.preference.runtime.version": 2,
                              "source.configuration.sha256": trained["configuration.sha256"]}, test)
                test_scenario(spec, scenario, test)
                for key, path in [("source.stats", stats), ("source.params", param_path)]:
                    assert Path(spec[key]) == path, test
                    remember(path, spec[key + ".sha256"])
                selection = read(test / "selected-heuristic.properties", marker["sha256.selected-heuristic.properties"])
                assert selection["selection"].startswith("First training-ranked individual"), test
                chosen = SHARED["training_records"](text, f"MPSLGP Task {task} Top 1 individuals:", GENERATION)[0]
                for role, expression in zip(["sequencing", "routing"], chosen[1:]):
                    assert selection[role + ".expression"] == spec[role + ".expression"] == expression.strip(), test
                for index, value in enumerate(chosen[0].split()):
                    assert float(value) == float(spec[f"training.objective.{index}"]), test
                path = test / "preference-results.csv"
                remember(path, marker["sha256.preference-results.csv"])
                data = frame(path)
                preference_grid(data, path)
                entry = record("MPSLGP", group, task, scenario, seed, data, path)
                expect(marker, {"invalid.preference.rows": entry["InvalidRows"],
                                "valid.preference.rows": 200 - entry["InvalidRows"]}, test)
                records.append(entry)

    for method in METHODS[:2]:
        for group, scenarios in GROUPS.items():
            for task, scenario in enumerate(scenarios):
                for seed in range(30):
                    run = DATA / method / "matched" / group / f"task{task}-S{scenario}" / f"run{seed:02d}"
                    train, test = run / "training", run / "test-generation50"
                    trained, marker = read(train / "completed.properties"), read(test / "completed.properties")
                    identity = read(train / "experiment.properties")
                    params = read(train / "effective.params", trained["params.sha256"])
                    spec = read(test / "test.properties", marker.get("spec.sha256"))
                    canonical = SHARED["NATIVE"]["serialize"]
                    fingerprint = hashlib.sha256((canonical(identity) + canonical(params)).encode()).hexdigest()
                    expect(trained, {"status": "COMPLETED", "actual.final.generation": 50, "configuration.sha256": fingerprint}, train)
                    expect(marker, {"status": "COMPLETED", "actual.generation": 50, "configuration.sha256": fingerprint}, test)
                    tasks = len(scenarios)
                    population, elites = allocation(1000, tasks, task, seed), allocation(10, tasks, task, seed)
                    for values in [identity, spec]:
                        expect(values, {"comparison.protocol": PROTOCOL, "budget": "matched", "group": group,
                                        "task": task, "scenario": scenario, "seed": seed, "population": population,
                                        "generations": 51, "elite.allowance": elites, "group.population.total": 1000,
                                        "group.elite.total": 10, "smoke": "false", "test.replications": 30, "test.seed": 968356}, run)
                    expect(identity, {"method": method}, train)
                    expect(spec, {"method": "PSLGP_I" if method == "PSLGP" else method, "actual.generation": 50}, test)
                    test_scenario(spec, scenario, test)
                    check_params(params, train, method, population, elites, tasks, task, seed)
                    check_problem(params, "eval.problem.eval-model", scenario, train)
                    counts = read(train / "evaluation-count.properties", trained["counts.sha256"])
                    expect(counts, {"actual.generation": 50, "individual.evaluation.calls": 51 * population}, train)
                    expect(trained, {"individual.evaluation.calls": 51 * population}, train)
                    stats = train / "out.stat"
                    remember(stats, trained["stats.sha256"])
                    assert Path(spec["source.stats"]) == stats and spec["source.stats.sha256"] == trained["stats.sha256"], test
                    text = final_statistics(stats)
                    path = test / "test-results.csv"
                    remember(path, marker["csv.sha256"])
                    data = frame(path)
                    assert set(data.Run) == {seed}, path
                    if method == "PSLGP":
                        expect(spec, {"selection": "first recorded Top N individual", "preferences": 200, "replications": 30,
                                      "generation": 50, "run": seed, "rule.count": 1,
                                      "source.params.sha256": trained["params.sha256"]}, test)
                        assert Path(spec["source.params"]) == train / "effective.params", test
                        details = test / "test-outcomes.csv"
                        remember(details, marker["details.sha256"])
                        detail = frame(details)
                        preference_grid(detail, details)
                        assert set(detail.CandidateIndex) == set(data.ind) == {0} and set(data.ParetoFromGeneration) == {50}, path
                        assert np.array_equal(data[OBJECTIVES], detail[OBJECTIVES]), path
                        selected = SHARED["training_records"](text, "Top N individuals:", GENERATION)[0]
                        assert selected[1].strip() == spec["rule.0.sequencing"] and selected[2].strip() == spec["rule.0.routing"], test
                        for index, value in enumerate(selected[0].split()):
                            assert float(value) == float(spec[f"rule.0.fitness.{index}"])
                            assert (data[f"TrainFitness{index}"] == float(value)).all(), path
                        size = 1
                    else:
                        selected = SHARED["training_records"](text, "Pareto Front of Subpopulation 0", GENERATION)
                        size = len(data)
                        assert size == len(selected) and set(data.Generation) == {50}, path
                        assert np.array_equal(data.CandidateIndex, np.arange(size)), path
                        assert np.array_equal(data[["TrainFitness0", "TrainFitness1"]],
                                              [[float(value) for value in entry[0].split()] for entry in selected]), path
                    expect(marker, {"rules.tested": size}, test)
                    expect(spec, {"rule.count": size}, test)
                    expect(trained, {"final.front.size": size}, train)
                    times[method, group, task, seed] = training_time(train, seed, trained["training.wall.seconds"])
                    records.append(record(method, group, task, scenario, seed, data, path))
    assert len(records) == 1620 and len(times) == 1320
    return records, times, sources


def write_training_rows(times):
    rows = []
    for group, scenarios in GROUPS.items():
        values = times[times.Group == group].set_index("Method").loc[METHODS]
        cells = [f"{entry.MeanMinutes:.2f}({entry.SDMinutes:.2f})" for entry in values.itertuples()]
        rows.append(" & ".join([group, ", ".join(map(str, scenarios)), *cells]) + r" \\")
    (ROOT / "training-rows.tex").write_text(
        "\\newcommand{\\GenerationFiftyTrainingRows}{%\n" + "\n".join(rows) + "\n}\n", encoding="utf-8")


def sequencing_changes_ranking(tree, parser):
    terms = sorted({node for _, node in parser["walk"](tree) if isinstance(node, str)})
    if "Pone" not in terms and "Ptwo" not in terms:
        return False

    def evaluate(node, env):
        if isinstance(node, str):
            return env[node]
        op, left, right = node
        a, b = evaluate(left, env), evaluate(right, env)
        if op == "+": return a + b
        if op == "-": return a - b
        if op == "*": return a * b
        if op == "/": return np.where(np.abs(b) < 1e-9, 1.0, a / b)
        if op == "Min": return np.minimum(a, b)
        if op == "Max": return np.maximum(a, b)
        raise ValueError(op)

    rng = np.random.default_rng(42)
    c1 = {term: rng.uniform(1.0, 200.0, 500) for term in terms}
    c2 = {term: rng.uniform(1.0, 200.0, 500) for term in terms}
    diffs = []
    for weight in (5.0, 50.0, 95.0):
        c1["Pone"] = c2["Pone"] = np.full(500, weight)
        c1["Ptwo"] = c2["Ptwo"] = np.full(500, 100.0 - weight)
        diffs.append(evaluate(tree, c1) - evaluate(tree, c2))
    return bool(np.any((diffs[0] * diffs[2]) < 0) or np.any((diffs[0] * diffs[1]) < 0))


def select_representative_seed(ranking, cases, helpers):
    parser = runpy.run_path(str(OLD / "analyze_learned_trees.py"))
    for candidate in ranking.index:
        seed = int(candidate)
        selected = [entry for entry in cases if entry["Seed"] == seed]
        r4 = sorted((entry for entry in selected if entry["Group"] == "R4"), key=lambda entry: entry["Task"])
        expressions = []
        responsive = True
        for entry in r4:
            rule = properties(Path(entry["Source"]).parent / "selected-heuristic.properties")
            tree = parser["parse"](rule["sequencing.expression"])
            expressions.append(parser["prefix"](tree))
            if not sequencing_changes_ranking(tree, parser):
                responsive = False
                break
        if not responsive or len(set(expressions)) < len(r4):
            continue
        if all(len(np.unique(entry["Points"], axis=0)) > 1 and len(helpers["nondominated"](entry["Points"])) >= 3
               for entry in selected):
            return seed
    raise RuntimeError("No seed satisfies distinct preference-responsive R4 sequencing trees and multi-point trade-offs.")


def representative_response(records):
    helpers = SHARED["SHARED"]
    cases = [entry for entry in records if entry["Method"] == "MPSLGP"]
    references = {}
    for scenario in range(1, 11):
        points = np.concatenate([entry["Points"] for entry in cases if entry["Scenario"] == scenario])
        low, high = points.min(axis=0), points.max(axis=0)
        assert (high > low).all(), scenario
        references[scenario] = {"Minimum": low.tolist(), "Maximum": high.tolist(),
                                "Front": helpers["nondominated"]((points - low) / (high - low)).tolist()}
    cases = [entry for entry in cases if entry["Group"] in ("R4", "H3")]
    ranks = pd.DataFrame([{"Group": entry["Group"], "Task": entry["Task"], "Seed": entry["Seed"],
                           "IGD": helpers["indicators"](entry["Points"], references[entry["Scenario"]])["IGD"]}
                          for entry in cases])
    ranks["Rank"] = ranks.groupby(["Group", "Task"]).IGD.rank()
    ranking = ranks.groupby(["Group", "Seed"]).Rank.mean().groupby("Seed").mean().sort_values(kind="stable")
    assert len(ranking) == 30
    ranking.rename("MeanTaskRank").to_csv(ROOT / "representative-seed-ranking.csv")
    seed = select_representative_seed(ranking, cases, helpers)
    response, summary = [], []
    for entry in cases:
        if entry["Seed"] != seed:
            continue
        data = frame(Path(entry["Source"]))
        valid = np.isfinite(data[OBJECTIVES]).all(axis=1) & (data[OBJECTIVES] >= 0).all(axis=1)
        raw = data[OBJECTIVES].to_numpy()
        scores = [float(spearmanr(data.loc[valid, "Weight0"], data.loc[valid, objective]).statistic)
                  if data.loc[valid, objective].nunique() > 1 else None for objective in OBJECTIVES]
        identity = {key: entry[key] for key in ["Group", "Task", "Scenario", "Seed"]}
        summary.append(identity | {"Valid": int(valid.sum()), "DistinctPairs": len(np.unique(raw[valid], axis=0)),
                                   "Spearman0": scores[0], "Spearman1": scores[1],
                                   "First0": raw[0, 0], "First1": raw[0, 1], "Last0": raw[-1, 0], "Last1": raw[-1, 1]})
        response.append(data.assign(**identity, Valid=valid).rename(columns=dict(zip(OBJECTIVES, ["Objective0", "Objective1"]))))
    response = pd.concat(response, ignore_index=True)
    response.to_csv(ROOT / "representative-preference-data.csv", index=False)
    pd.DataFrame(summary).to_csv(ROOT / "representative-preference-summary.csv", index=False)
    plot_protocol = {f"scenario.{scenario}.{tag}": json.dumps(reference[key])
                     for scenario, reference in references.items() for tag, key in [("min", "Minimum"), ("max", "Maximum")]}
    (ROOT / "preference-bounds.json").write_text(json.dumps(plot_protocol, indent=2) + "\n", encoding="utf-8")
    response.loc[~response.Valid, ["Objective0", "Objective1"]] = np.nan
    runpy.run_path(str(OLD / "analyze_ablation.py"))["plot_preference_response"](response, plot_protocol, output=ROOT, seed=seed)
    return seed, cases


def tree_case(seed, cases, sources):
    parser = runpy.run_path(str(OLD / "analyze_learned_trees.py"))
    trees, occurrences = [], {}
    case = sorted((entry for entry in cases if entry["Group"] == "R4" and entry["Seed"] == seed),
                  key=lambda entry: entry["Task"])
    assert [entry["Scenario"] for entry in case] == [1, 3, 5]
    for entry in case:
        path = Path(entry["Source"]).parent / "selected-heuristic.properties"
        assert sources[str(path)] == digest(path)
        rule = properties(path)
        for role in ["sequencing", "routing"]:
            tree = parser["parse"](rule[role + ".expression"])
            nodes = list(parser["walk"](tree))
            trees.append({"Task": entry["Task"], "Scenario": entry["Scenario"], "Role": role,
                          "Nodes": len(nodes), "Expression": parser["prefix"](tree),
                          "TerminalCounts": dict(Counter(node for _, node in nodes if isinstance(node, str)))})
            if role == "sequencing":
                for position, node in nodes:
                    if isinstance(node, tuple):
                        occurrences.setdefault(node, []).append({"Scenario": entry["Scenario"], "Path": position})
    fragments = sorted(occurrences, key=lambda node: (-parser["size"](node), parser["prefix"](node)))
    shared = [node for node in fragments if len({item["Scenario"] for item in occurrences[node]}) >= 2]
    modules, occupied = {}, []

    def nonoverlapping(node):
        return not any(a["Scenario"] == b["Scenario"] and
                       (a["Path"] == b["Path"] or a["Path"].startswith(b["Path"] + ".") or b["Path"].startswith(a["Path"] + "."))
                       for a in occurrences[node] for b in occupied)

    def add_module(label, node):
        modules[label] = {"Expression": parser["prefix"](node), "Nodes": parser["size"](node), "Occurrences": occurrences[node]}
        occupied.extend(occurrences[node])

    for label in ["A", "B"]:
        candidate = next((node for node in shared if nonoverlapping(node)), None)
        if candidate is not None:
            add_module(label, candidate)
    for scenario in [1, 3, 5]:
        candidate = next((node for node in fragments if parser["size"](node) <= 7
                          and {item["Scenario"] for item in occurrences[node]} == {scenario} and nonoverlapping(node)), None)
        if candidate is not None:
            add_module(f"U{scenario}", candidate)
    legend = {label: label + ": shared subtree (" + ", ".join(f"S{s}" for s in sorted(
        {item["Scenario"] for item in module["Occurrences"]})) + ")"
        for label, module in modules.items() if not label.startswith("U")}
    if any(label.startswith("U") for label in modules):
        legend["U"] = " / ".join(label for label in modules if label.startswith("U")) + ": task-specific modules"
    train = Path(properties(Path(case[0]["Source"]).parent / "test.properties")["source.stats"]).parent
    transfer_path = train / f"job.{seed}.transferContribution.csv"
    sources[str(transfer_path)] = digest(transfer_path)
    transfer = frame(transfer_path)
    assert set(transfer.Gen) == set(range(15, 51)) and (transfer.SurvivedCount <= transfer.TransferCount).all()
    transfer = transfer.groupby(["ContributingTask", "ReceivingTask"], as_index=False)[["TransferCount", "SurvivedCount"]].sum()
    for key in ["ContributingTask", "ReceivingTask"]:
        transfer[key.replace("Task", "Scenario")] = transfer[key].map(dict(enumerate(GROUPS["R4"])))
    transfer.to_csv(ROOT / "tree-case-transfer-counts.csv", index=False)
    report = {"Group": "R4", "Seed": seed, "Generation": GENERATION, "Trees": trees, "Modules": modules,
              "ModuleLegend": legend, "SharedSubtrees": len(shared),
              "SubtreesSharedByAllTasks": sum(len({item["Scenario"] for item in occurrences[node]}) == 3 for node in shared),
              "SourcesSHA256": {str(Path(entry["Source"]).parent / name): sources[str(Path(entry["Source"]).parent / name)]
                                for entry in case for name in ("selected-heuristic.properties", "preference-results.csv")}}
    (ROOT / "tree-audit.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    runpy.run_path(str(ROOT / "plot_learned_trees.py"))["plot_trees"](report, output=ROOT)


def analyze():
    SHARED["self_test"]()
    records, training, sources = load_inputs()
    seed, cases = representative_response(records)
    tree_case(seed, cases, sources)
    _, times = SHARED["write_statistics"](records, training, sources, output=ROOT, generation=GENERATION,
        protocol_updates={"ComparisonProtocol": PROTOCOL, "TrainingRuns": 1320,
                          "Selection": {"MPSLGP": "First final task-ranked Top-N heuristic; fresh training",
                                        "PSLGP": "First final Top-N heuristic; 200 held-out preferences",
                                        "NSGPII": "All final population Pareto-front heuristics, no external archive"},
                          "Limitations": "Population/elite quotas and generations matched, not all simulation calls or wall time; unadjusted tests lack family-wise error control; historical ablation uses a different protocol"})
    write_training_rows(times)
    renderer = runpy.run_path(str(OLD / "plot_table_vi.py"))
    methods = [("MPSLGP" if name == "Full" else name, label, colour, marker) for name, label, colour, marker in renderer["METHODS"]]
    renderer["plot_comparison"](root=ROOT, methods=methods, expected_means=54, expected_runs=1620,
                                protected_names=[key for key in renderer["PROTECTED"] if key != "main-table.tex"],
                                generation=GENERATION, focal_method="MPSLGP")
    SHARED["NATIVE"]["plot_attainment"](records, SHARED["STATISTICS"], output=ROOT, method="MPSLGP")
    print("Representative seed:", seed)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run without -O so input and output checks remain enabled.")
    parser = argparse.ArgumentParser(description="Build or validate the isolated generation-50 manuscript results")
    parser.add_argument("--validate", action="store_true")
    if parser.parse_args().validate:
        SHARED["validate_statistics"](ROOT)
    else:
        analyze()
