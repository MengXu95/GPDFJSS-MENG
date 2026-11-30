package mengxu.algorithm.MAPElites.GridMapElites.DescriptorSensitivityGPQD;

import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Properties;
import mengxu.algorithm.MAPElites.FuzzySystem.revision.ArchiveCandidate;
import mengxu.algorithm.MAPElites.FuzzySystem.revision.FinalArchiveReader;
import mengxu.algorithm.MAPElites.FuzzySystem.revision.SchedulingEvaluator;
import yimei.jss.jobshop.Objective;

public final class DcSampledTest {
    private static final String PROTOCOL = "qdgpf-dc-sampled-test-v1";
    private static final String SAMPLE_HEADER = "setting_id,run_id,sample_index,candidate_id,tree_hash,"
            + "raw_fixed_training_fitness,mean_validation_objective,validation_failure_count,"
            + "validation_evaluation_count,quality_mode";
    private static final String BEST_HEADER = "setting_id,run_id,candidate_id,tree_hash,raw_fixed_training_fitness,"
            + "instance_index,simulation_seed,mean_tardiness,status,failure_reason";
    private static final String INSTANCES = "sampled_test_instances.csv";
    private static final String RULES = "sampled_rules.csv";
    private static final String[] METRICS = {"best_test_mean", "sample_test_mean_all",
        "sample_test_mean_complete_finite", "sampled_heuristics", "failed_heuristics", "failed_instances"};

    private DcSampledTest() { }

    private record Case(DcTest.CaseInput input, ArchiveCandidate best, List<ArchiveCandidate> sample,
                        List<Double> bestValues) {
        String id() { return input.setting.id() + "-run-" + input.run; }
    }

    public static void main(String[] args) throws IOException {
        if (args.length < 1 || args[0].equals("--help")) {
            System.out.println("DcSampledTest <new output directory> --config <original resolved-test.properties>"
                    + " [--dry-run] [--resume]");
            return;
        }
        DcConfiguration config = DcConfiguration.parse(Arrays.copyOfRange(args, 1, args.length));
        Path oldTest = config.testRoot.toRealPath();
        Path destination = Path.of(args[0]).toAbsolutePath().normalize();
        Path root = destination.getParent().toRealPath().resolve(destination.getFileName());
        if (Files.exists(root)) { root = root.toRealPath(); }
        Path training = config.trainingRoot.toRealPath();
        require(!root.startsWith(oldTest) && !oldTest.startsWith(root)
                && !root.startsWith(training) && !training.startsWith(root),
                "Output must be separate from the archived training and test roots");
        require(Files.notExists(root) || (config.resume && Files.isRegularFile(root.resolve("manifest.properties"))),
                "Existing output requires --resume and a sampled-test manifest");
        require(config.runs == 5 && config.settings.size() == 6
                && config.testInstances == 50 && config.qualitySample == 200,
                "Use the full archived study: six settings, five runs, 50 test instances, sample target 200");

        DcTest.Inputs inputs = DcTest.Inputs.read(config);
        Path oldManifest = oldTest.resolve("manifest.properties");
        String oldHash = DcFiles.hash(oldManifest);
        Properties previous = DcFiles.read(oldManifest);
        require("COMPLETE".equals(previous.getProperty("status"))
                && DcTest.PROTOCOL.equals(previous.getProperty("protocol"))
                && inputs.studyHash.equals(previous.getProperty("training-study-hash")),
                "Original test manifest must be complete and match the training study");
        List<Case> cases = new ArrayList<>();
        for (DcTest.CaseInput input : inputs.cases) {
            cases.add(readCase(config, input, oldTest, previous));
        }
        int sampleCount = cases.stream().mapToInt(c -> c.sample.size()).sum();
        require(cases.size() == 30 && sampleCount == 5405, "Unexpected archive or sample count");
        DcFiles.checkHash(oldManifest, oldHash);
        Properties controls = config.properties();
        controls.setProperty("protocol", PROTOCOL);
        controls.setProperty("training-study-hash", inputs.studyHash);
        controls.setProperty("original-test-manifest-sha256", oldHash);
        String fingerprint = DcFiles.fingerprint(controls, DcSampledTest.class, DcTest.class,
                SchedulingEvaluator.class, FinalArchiveReader.class, ArchiveCandidate.class);
        if (config.dryRun) {
            System.out.printf("PREFLIGHT PASSED: %d verified libraries, %d archived sample members, "
                    + "%d sampled test outcomes planned. No simulations run.%n",
                    cases.size(), sampleCount, sampleCount * config.testInstances);
            return;
        }

        Files.createDirectories(root);
        try (FileChannel lockFile = FileChannel.open(root.resolve(".sampled-test.lock"),
                     StandardOpenOption.CREATE, StandardOpenOption.WRITE);
             FileLock lock = lockFile.tryLock()) {
            require(lock != null, "Another process is using " + root);
            Path manifestPath = root.resolve("manifest.properties");
            if (Files.exists(manifestPath)) {
                require(config.resume && fingerprint.equals(DcFiles.read(manifestPath).getProperty("study-hash")),
                        "Existing output was produced under a different protocol or runtime");
            } else {
                controls.setProperty("study-hash", fingerprint);
                DcFiles.write(manifestPath, controls, false);
            }
            SchedulingEvaluator evaluator = new SchedulingEvaluator(config.machines, config.jobs,
                    config.warmup, config.utilisation, config.dueFactor, Objective.MEAN_TARDINESS);
            Map<Case, Properties> results = new LinkedHashMap<>();
            for (Case c : cases) {
                Path completed = root.resolve(c.id());
                if (!Files.exists(completed)) {
                    System.out.printf("Testing %s (%d sampled heuristics on %d instances)%n",
                            c.id(), c.sample.size(), config.testInstances);
                    Path attempt = Files.createTempDirectory(root, c.id() + "-attempt-");
                    writeCase(attempt, c, config, evaluator, fingerprint);
                    Files.move(attempt, completed, StandardCopyOption.ATOMIC_MOVE);
                }
                Properties result = DcFiles.read(completed.resolve("result.properties"));
                require(fingerprint.equals(result.getProperty("study-hash"))
                        && c.id().equals(result.getProperty("case")), "Mismatched completed case: " + c.id());
                DcFiles.checkHash(completed.resolve(INSTANCES), result.getProperty("data." + INSTANCES + ".sha256"));
                DcFiles.checkHash(completed.resolve(RULES), result.getProperty("data." + RULES + ".sha256"));
                results.put(c, result);
                System.out.printf("%d/%d %s: %s/%d sampled heuristics failed at least one test instance%n",
                        results.size(), cases.size(), c.id(), result.getProperty("failed_heuristics"), c.sample.size());
            }
            inputs.verify();
            DcFiles.checkHash(oldManifest, oldHash);
            writeReports(root, config, results);
            System.out.println("COMPLETE: " + root.resolve("summary.csv"));
        }
    }

    private static Case readCase(DcConfiguration config, DcTest.CaseInput input, Path oldRoot,
                                 Properties previous) throws IOException {
        String key = input.setting.id() + ".run." + input.run;
        Path directory = DcFiles.mapped(oldRoot, previous.getProperty(key + ".path"));
        Path manifest = directory.resolve("manifest.properties");
        DcFiles.checkHash(manifest, previous.getProperty(key + ".manifest-sha256"));
        Properties saved = DcFiles.read(manifest);
        require("COMPLETE".equals(saved.getProperty("status"))
                && input.hashes.get(input.directory.resolve("manifest.properties"))
                        .equals(saved.getProperty("input-run-manifest-sha256")), "Wrong original test case: " + key);
        String sampleFile = "quality_sample.csv", bestFile = "test_instance_outcomes.csv";
        DcFiles.checkHash(directory.resolve(sampleFile), saved.getProperty("data." + sampleFile + ".sha256"));
        DcFiles.checkHash(directory.resolve(bestFile), saved.getProperty("data." + bestFile + ".sha256"));
        List<ArchiveCandidate> sample = DcTest.qualitySample(input.archive.candidates(),
                config.qualitySample, Math.addExact(config.qualitySamplingSeed, input.run));
        List<List<String>> savedSample = DcTest.csv(directory.resolve(sampleFile), SAMPLE_HEADER);
        int expected = input.setting.id().equals("d2-c3") ? 81 : 200;
        require(sample.size() == expected && savedSample.size() == expected, "Wrong sample size: " + key);
        for (int i = 0; i < expected; i++) {
            ArchiveCandidate a = sample.get(i);
            List<String> row = savedSample.get(i);
            require(row.get(2).equals(Integer.toString(i))
                    && row.get(3).equals(a.id()) && row.get(4).equals(a.treeHash()), "Sample mismatch: " + key);
        }
        ArchiveCandidate best = DcTest.representative(input.archive.candidates());
        List<List<String>> tests = DcTest.csv(directory.resolve(bestFile), BEST_HEADER);
        require(best != null && tests.size() == config.testInstances, "Missing control outcomes: " + key);
        List<Double> values = new ArrayList<>();
        for (int i = 0; i < tests.size(); i++) {
            List<String> row = tests.get(i);
            double objective = Double.parseDouble(row.get(7));
            require(row.get(2).equals(best.id()) && row.get(3).equals(best.treeHash())
                    && row.get(5).equals(Integer.toString(i))
                    && row.get(6).equals(Long.toString(Math.addExact(config.testSeed, i)))
                    && row.get(8).equals("FINITE") && Double.isFinite(objective), "Control mismatch: " + key);
            values.add(objective);
        }
        return new Case(input, best, sample, values);
    }

    private static void writeCase(Path directory, Case c, DcConfiguration config, SchedulingEvaluator evaluator,
                                  String fingerprint) throws IOException {
        SchedulingEvaluator.Evaluation control = evaluator.evaluateRecordingFailures(c.best, config.testSeed,
                config.testInstances);
        for (int i = 0; i < config.testInstances; i++) {
            double expected = c.bestValues.get(i);
            require(Double.isFinite(control.values().get(i))
                    && Math.abs(control.values().get(i) - expected) <= 1e-10 * Math.max(1, Math.abs(expected)),
                    "Best-heuristic test reproduction failed: " + c.id() + ", test index " + i);
        }
        List<Double> means = new ArrayList<>();
        List<Double> finiteMeans = new ArrayList<>();
        int failedInstances = 0;
        try (BufferedWriter instances = DcFiles.create(directory.resolve(INSTANCES));
             BufferedWriter rules = DcFiles.create(directory.resolve(RULES))) {
            DcFiles.row(instances, "sample_index", "candidate_id", "tree_hash", "simulation_seed",
                    "test_tardiness", "failure_reason");
            DcFiles.row(rules, "sample_index", "candidate_id", "tree_hash", "test_mean", "failed_instances");
            for (int j = 0; j < c.sample.size(); j++) {
                ArchiveCandidate a = c.sample.get(j);
                SchedulingEvaluator.Evaluation outcome = a.id().equals(c.best.id()) ? control
                        : evaluator.evaluateRecordingFailures(a, config.testSeed, config.testInstances);
                int failures = 0;
                for (int i = 0; i < config.testInstances; i++) {
                    String failure = outcome.failures().get(i);
                    if (!failure.isEmpty()) { failures++; }
                    DcFiles.row(instances, j, a.id(), a.treeHash(), Math.addExact(config.testSeed, i),
                            outcome.values().get(i), failure);
                }
                double mean = DcTest.mean(outcome.values());
                means.add(mean);
                if (failures == 0) { finiteMeans.add(mean); }
                failedInstances += failures;
                DcFiles.row(rules, j, a.id(), a.treeHash(), mean, failures);
            }
        }
        Properties result = new Properties();
        result.setProperty("study-hash", fingerprint);
        result.setProperty("case", c.id());
        double[] stats = {DcTest.mean(c.bestValues), DcTest.mean(means), DcTest.mean(finiteMeans),
            c.sample.size(), c.sample.size() - finiteMeans.size(), failedInstances};
        for (int i = 0; i < METRICS.length; i++) { result.setProperty(METRICS[i], numeric(stats[i])); }
        for (String file : List.of(INSTANCES, RULES)) {
            result.setProperty("data." + file + ".sha256", DcFiles.hash(directory.resolve(file)));
        }
        DcFiles.write(directory.resolve("result.properties"), result, false);
    }

    private static void writeReports(Path root, DcConfiguration config, Map<Case, Properties> results) throws IOException {
        Path report = Files.createTempDirectory(root, "report-attempt-");
        try (BufferedWriter runs = DcFiles.create(report.resolve("run_results.csv"));
             BufferedWriter summary = DcFiles.create(report.resolve("summary.csv"))) {
            List<String> header = new ArrayList<>(List.of("setting_id", "run_id", "test_instances"));
            header.addAll(List.of(METRICS));
            DcFiles.row(runs, header.toArray());
            for (Map.Entry<Case, Properties> item : results.entrySet()) {
                DcTest.CaseInput input = item.getKey().input;
                List<Object> row = new ArrayList<>(List.of(input.setting.id(), input.run, config.testInstances));
                for (String metric : METRICS) { row.add(item.getValue().getProperty(metric)); }
                DcFiles.row(runs, row.toArray());
            }
            DcFiles.row(summary, "setting_id", "runs", "metric", "mean", "population_sd");
            for (DcConfiguration.Setting setting : config.settings) {
                for (String metric : METRICS) {
                    List<Double> values = new ArrayList<>();
                    for (Map.Entry<Case, Properties> item : results.entrySet()) {
                        if (item.getKey().input.setting.id().equals(setting.id())) {
                            String value = item.getValue().getProperty(metric);
                            values.add(value.equals("NA") ? Double.NaN : Double.parseDouble(value));
                        }
                    }
                    require(values.size() == config.runs, "Incomplete summary for " + setting.id());
                    double mean = DcTest.mean(values);
                    double sd = values.stream().allMatch(Double::isFinite)
                            ? Math.sqrt(values.stream().mapToDouble(v -> (v - mean) * (v - mean)).average().orElseThrow())
                            : Double.NaN;
                    DcFiles.row(summary, setting.id(), values.size(), metric, numeric(mean), numeric(sd));
                }
            }
        }
        for (String file : List.of("run_results.csv", "summary.csv")) {
            Files.move(report.resolve(file), root.resolve(file), StandardCopyOption.ATOMIC_MOVE,
                    StandardCopyOption.REPLACE_EXISTING);
        }
        Files.delete(report);
    }

    private static String numeric(double value) { return Double.isNaN(value) ? "NA" : Double.toString(value); }

    private static void require(boolean condition, String message) throws IOException {
        if (!condition) { throw new IOException(message); }
    }
}
