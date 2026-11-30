package mengxu.algorithm.MAPElites.GridMapElites;

import mengxu.algorithm.MAPElites.FuzzySystem.revision.ArchiveCandidate;
import mengxu.algorithm.MAPElites.FuzzySystem.revision.FinalArchiveReader;
import mengxu.complexsimulation.HeterogeneousSimulation;
import mengxu.ruleanalysis.MultipleTreeRuleTestMAPElites;
import org.apache.commons.math3.random.RandomDataGenerator;
import yimei.jss.jobshop.Objective;
import yimei.jss.jobshop.OperationOption;
import yimei.jss.jobshop.WorkCenter;
import yimei.jss.rule.AbstractRule;
import yimei.jss.rule.RuleType;
import yimei.jss.rule.operation.evolved.GPRule;
import yimei.jss.ruleanalysis.MultipleTreeTestResult;
import yimei.jss.ruleanalysis.RuleTypeV2;
import yimei.jss.simulation.RoutingDecisionSituation;
import yimei.jss.simulation.SequencingDecisionSituation;
import yimei.jss.simulation.state.SystemState;

import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.ObjectInputStream;
import java.io.ObjectOutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.function.Function;
import java.util.stream.Collectors;

import static java.nio.file.StandardOpenOption.CREATE_NEW;
import static java.nio.file.StandardOpenOption.WRITE;

/** Evaluates top-five archive ensembles against the historical single rules in six scenarios. */
public final class ArchiveVotingEnsembleStudy {
    private static final List<TestScenario> SCENARIOS = List.of(
            new TestScenario(Objective.MAX_FLOWTIME, 0.85),
            new TestScenario(Objective.MAX_FLOWTIME, 0.95),
            new TestScenario(Objective.MEAN_TARDINESS, 0.85),
            new TestScenario(Objective.MEAN_TARDINESS, 0.95),
            new TestScenario(Objective.MEAN_WEIGHTED_FLOWTIME, 0.85),
            new TestScenario(Objective.MEAN_WEIGHTED_FLOWTIME, 0.95));
    private static final int GENERATION = 200;
    private static final int ENSEMBLE_SIZE = 5;
    private static final int TEST_COUNT = 50;
    private static final int MACHINES = 10;
    private static final int RECORDED_JOBS = 1000;
    private static final int WARMUP_JOBS = 500;
    private static final double DUE_DATE_FACTOR = 1.5;
    private static final long TEST_SEED = MultipleTreeRuleTestMAPElites.simSeed;
    private static final Comparator<ArchiveCandidate> FITNESS_ORDER = Comparator
            .comparingDouble(ArchiveCandidate::storedFitness).thenComparingInt(ArchiveCandidate::ordinal);

    private ArchiveVotingEnsembleStudy() {}

    private record TestScenario(Objective objective, double utilisation) {
        String archiveFolder() { return objective.getName() + "-" + utilisation + "-1.5"; }
        String testSet() { return "missing-" + utilisation + "-1.5"; }
    }

    private record Policy(String name, AbstractRule sequencing, AbstractRule routing, String members) {}
    private record Evaluation(List<Double> values, double finiteMean, int failures) {}

    public static void main(String[] args) throws IOException {
        if (args.length != 3) {
            throw new IllegalArgumentException("Usage: ArchiveVotingEnsembleStudy "
                    + "<NewResults3> <new-output.csv> <run-count-per-scenario>");
        }
        Path root = Path.of(args[0]).toRealPath();
        Path output = Path.of(args[1]).toAbsolutePath().normalize();
        int runCount = Integer.parseInt(args[2]);
        if (runCount < 1 || runCount > 30) {
            throw new IllegalArgumentException("Run count must be between 1 and 30.");
        }
        if (Files.exists(output) || !Files.isDirectory(output.getParent())) {
            throw new IllegalArgumentException("Output must be a new CSV in an existing directory: " + output);
        }

        FinalArchiveReader reader = new FinalArchiveReader();
        List<String> rows = new ArrayList<>();
        for (TestScenario scenario : SCENARIOS) {
            for (int run = 0; run < runCount; run++) {
                for (String folder : List.of("NGPfixIns", "NfixIns")) {
                    String source = folder.equals("NGPfixIns") ? "GPf" : "QDGPf";
                    Path directory = root.resolve(folder).resolve("multipletreegp-dynamic")
                            .resolve(scenario.archiveFolder());
                    evaluateRun(directory, scenario, run, source, reader, rows);
                }
            }
        }

        try (BufferedWriter writer = Files.newBufferedWriter(output, CREATE_NEW, WRITE)) {
            writer.write("scenario,run_id,archive_source,policy,archive_sha256,eligible_rules,members,"
                    + "test_base_seed,test_replication,test_objective,test_mean_objective,"
                    + "finite_test_mean_objective,test_failures,"
                    + "saved_historical_test_mean,saved_mean_matches");
            writer.newLine();
            for (String row : rows) {
                writer.write(row);
                writer.newLine();
            }
        }
    }

    private static void evaluateRun(Path directory, TestScenario scenario, int run, String source,
                                    FinalArchiveReader reader, List<String> rows) throws IOException {
        Path file = directory.resolve("job." + run + ".out.stat");
        FinalArchiveReader.Archive archive = reader.read(file);
        List<ArchiveCandidate> candidates = eligibleCandidates(archive, file);
        Policy single = historicalSingleRule(file);
        Policy ensemble = votingPolicy("top-five", candidates.subList(0, ENSEMBLE_SIZE));
        double archivedMean = readArchivedMean(directory, scenario, run);
        List<byte[]> workloadStates = new ArrayList<>(TEST_COUNT);
        Evaluation singleTest = evaluate(single, scenario, workloadStates, true);
        if (!matchesArchivedMean(singleTest.finiteMean(), archivedMean)) {
            throw new IllegalStateException(String.format(
                    "%s %s run %d: expected saved historical mean %s, reproduced %s",
                    scenario.archiveFolder(), source, run, archivedMean, singleTest.finiteMean()));
        }
        Evaluation ensembleTest = evaluate(ensemble, scenario, workloadStates, false);
        appendRows(rows, scenario, run, source, archive, candidates.size(), single, singleTest, archivedMean);
        appendRows(rows, scenario, run, source, archive, candidates.size(), ensemble, ensembleTest, null);
        System.out.printf("%s %s run %d complete%n", scenario.archiveFolder(), source, run);
    }

    private static void appendRows(List<String> rows, TestScenario scenario, int run, String source,
                                   FinalArchiveReader.Archive archive, int candidateCount,
                                   Policy policy, Evaluation test, Double archivedMean) {
        if (test.failures() > 0) {
            System.err.printf("%s %s run %d %s: %d incomplete or invalid replications%n",
                    scenario.archiveFolder(), source, run, policy.name(), test.failures());
        }
        for (int i = 0; i < test.values().size(); i++) {
            rows.add(String.join(",", scenario.archiveFolder(), Integer.toString(run), source, policy.name(),
                    archive.sourceHash(), Integer.toString(candidateCount),
                    policy.members(), Long.toString(TEST_SEED), Integer.toString(i + 1),
                    Double.toString(test.values().get(i)),
                    Double.toString(test.failures() == 0 ? test.finiteMean() : Double.POSITIVE_INFINITY),
                    Double.toString(test.finiteMean()), Integer.toString(test.failures()),
                    archivedMean == null ? "" : Double.toString(archivedMean),
                    archivedMean == null ? "" : "true"));
        }
    }

    private static List<ArchiveCandidate> eligibleCandidates(FinalArchiveReader.Archive archive, Path file) {
        Map<String, ArchiveCandidate> distinct = new LinkedHashMap<>();
        archive.candidates().stream().filter(ArchiveCandidate::hasFiniteStoredFitness).sorted(FITNESS_ORDER)
                .forEach(candidate -> distinct.putIfAbsent(candidate.treeHash(), candidate));
        if (distinct.size() < ENSEMBLE_SIZE) {
            throw new IllegalStateException("Need five distinct training-finite rules in " + file);
        }
        return new ArrayList<>(distinct.values());
    }

    private static Policy historicalSingleRule(Path file) {
        var result = MultipleTreeTestResult.readFromFile(file.toFile(), RuleTypeV2.MULTIOBJECTIVE_RULE, 2);
        if (result.getGenerationalRules().size() != GENERATION + 1) {
            throw new IllegalStateException("Expected rule records for generations 0 through 200 in " + file);
        }
        AbstractRule[] rules = result.getGenerationalRules(GENERATION);
        if (rules == null || rules.length != 2 || rules[0] == null || rules[1] == null
                || rules[0].getType() != RuleType.SEQUENCING || rules[1].getType() != RuleType.ROUTING) {
            throw new IllegalStateException("No generation-200 single-rule baseline in " + file);
        }
        return new Policy("historical-single", rules[0], rules[1], "generation-" + GENERATION);
    }

    private static double readArchivedMean(Path directory, TestScenario scenario, int run) throws IOException {
        Path file = directory.resolve("test").resolve(scenario.testSet() + "_" + run + ".csv");
        try (BufferedReader reader = Files.newBufferedReader(file)) {
            String header = reader.readLine();
            List<String> columns = header == null ? List.of() : List.of(header.split(",", -1));
            int fitnessColumn = columns.indexOf("TestFitness");
            if (fitnessColumn < 2 || !columns.subList(0, 2).equals(List.of("Run", "Generation"))) {
                throw new IOException("Unexpected legacy test CSV header in " + file);
            }
            String line;
            while ((line = reader.readLine()) != null) {
                if (line.startsWith(run + "," + GENERATION + ",")) {
                    String[] values = line.split(",", -1);
                    if (fitnessColumn >= values.length) {
                        throw new IOException("Missing saved test value in " + file);
                    }
                    return Double.parseDouble(values[fitnessColumn]);
                }
            }
        }
        throw new IOException("Missing saved generation-200 test mean in " + file);
    }

    private static boolean matchesArchivedMean(double rerun, double archived) {
        return Double.isFinite(rerun) && Math.abs(rerun - archived) <= 1e-8;
    }

    private static Policy votingPolicy(String name, List<ArchiveCandidate> members) {
        List<GPRule> sequencing = new ArrayList<>();
        List<GPRule> routing = new ArrayList<>();
        for (ArchiveCandidate member : members) {
            GPRule[] rules = member.rules();
            sequencing.add(rules[0]);
            routing.add(rules[1]);
        }
        String memberIds = members.stream().map(ArchiveCandidate::id).collect(Collectors.joining("|"));
        return new Policy(name, new VotingRule(RuleType.SEQUENCING, sequencing),
                new VotingRule(RuleType.ROUTING, routing), memberIds);
    }

    private static Evaluation evaluate(Policy policy, TestScenario scenario,
                                       List<byte[]> workloadStates, boolean recordWorkloads) throws IOException {
        LegacyTestSimulation simulation = new LegacyTestSimulation(scenario.utilisation());
        // The archived tester resets the simulator after every preceding generation.
        simulation.reset();
        simulation.setSequencingRule(policy.sequencing());
        simulation.setRoutingRule(policy.routing());

        List<Double> values = new ArrayList<>();
        int failures = 0;
        double sum = 0.0;
        for (int i = 0; i < TEST_COUNT; i++) {
            // Legacy runs can consume different numbers of arrivals. Pair the workloads
            // by replaying the single heuristic's RNG state before each replication.
            if (recordWorkloads) {
                workloadStates.add(simulation.captureWorkload());
            } else {
                simulation.restoreWorkload(workloadStates.get(i));
            }
            simulation.rerun();
            double value = simulation.objectiveValue(scenario.objective());
            if (simulation.getThroughput() < simulation.getNumJobsRecorded() || !Double.isFinite(value)
                    || value < 0 || value == Double.MAX_VALUE) {
                failures++;
                value = Double.POSITIVE_INFINITY;
            } else {
                sum += value;
            }
            values.add(value);
        }
        int validCount = values.size() - failures;
        return new Evaluation(values, validCount == 0 ? Double.POSITIVE_INFINITY : sum / validCount, failures);
    }

    private static final class LegacyTestSimulation extends HeterogeneousSimulation {
        LegacyTestSimulation(double utilisation) {
            // Match the archived MTruletest.jar missing-job-shop factory and job-counting semantics.
            super(TEST_SEED, null, null, MACHINES, RECORDED_JOBS, WARMUP_JOBS,
                    1, MACHINES, utilisation, DUE_DATE_FACTOR, false);
            onlyConsiderTotalSameJobs = false;
        }

        byte[] captureWorkload() throws IOException {
            ByteArrayOutputStream bytes = new ByteArrayOutputStream();
            try (ObjectOutputStream stream = new ObjectOutputStream(bytes)) {
                stream.writeObject(randomDataGenerator);
            }
            return bytes.toByteArray();
        }

        void restoreWorkload(byte[] snapshot) throws IOException {
            try (ObjectInputStream stream = new ObjectInputStream(new ByteArrayInputStream(snapshot))) {
                if (!(stream.readObject() instanceof RandomDataGenerator restored)) {
                    throw new IOException("Unexpected workload RNG snapshot.");
                }
                randomDataGenerator = restored;
            } catch (ClassNotFoundException e) {
                throw new IOException("Could not restore the workload RNG snapshot.", e);
            }
        }
    }

    private static final class VotingRule extends AbstractRule {
        private final List<GPRule> members;

        VotingRule(RuleType type, List<GPRule> members) {
            this.type = type;
            this.name = "plurality-vote-" + type;
            this.members = List.copyOf(members);
        }

        @Override
        public OperationOption priorOperation(SequencingDecisionSituation situation) {
            return choose(situation.getQueue(), rule -> rule.priorOperation(situation));
        }

        @Override
        public OperationOption nextOperationOption(RoutingDecisionSituation situation) {
            return choose(situation.getQueue(), rule -> rule.nextOperationOption(situation));
        }

        private OperationOption choose(List<OperationOption> queue, Function<GPRule, OperationOption> choice) {
            int[] votes = new int[queue.size()];
            for (GPRule member : members) {
                int index = queue.indexOf(choice.apply(member));
                if (index < 0) {
                    throw new IllegalStateException("A vote did not refer to an eligible dispatch option.");
                }
                votes[index]++;
            }
            return queue.get(pluralityWinner(votes));
        }

        @Override
        public double priority(OperationOption option, WorkCenter workCenter, SystemState state) {
            throw new UnsupportedOperationException("Voting requires the full decision queue.");
        }
    }

    static int pluralityWinner(int[] votes) {
        int winner = 0;
        for (int i = 1; i < votes.length; i++) {
            if (votes[i] > votes[winner]) {
                winner = i;
            }
        }
        return winner;
    }
}
