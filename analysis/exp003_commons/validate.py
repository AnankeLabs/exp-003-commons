from __future__ import annotations

import argparse
import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Callable

from .io import load_csv, load_json, repo_root


@dataclass(frozen=True)
class Claim:
    id: str
    section: str
    description: str
    expected: str
    actual: str
    passed: bool


@dataclass
class Agent:
    strategy: Callable[[float, int], str]
    score: float = 0.0


@dataclass(frozen=True)
class CommonsResult:
    lifespan: int
    termination: str
    final_gamma: float
    per_capita_score: float


def approx(a: float, b: float, tolerance: float) -> bool:
    return abs(a - b) <= tolerance


def fnum(value: str | float | int) -> float:
    return float(value)


def threshold_stabilizer(tau: float) -> Callable[[float, int], str]:
    def decide(gamma: float, tick: int) -> str:
        return "REPAIR" if gamma < tau else "EXTRACT"
    return decide


def blind_maximizer(gamma: float, tick: int) -> str:
    return "EXTRACT"


def run_commons_deterministic(
    strategies: list[Callable[[float, int], str]],
    max_ticks: int = 1000,
    initial_gamma: float = 100.0,
    extract_reward: float = 1.0,
    extract_damage: float = 5.0,
    repair_cost: float = 1.0,
    repair_benefit: float = 10.0,
    natural_decay: float = 0.0,
) -> CommonsResult:
    agents = [Agent(strategy) for strategy in strategies]
    gamma = initial_gamma
    tick = 0

    while tick < max_ticks and gamma > 0:
        actions = [agent.strategy(gamma, tick) for agent in agents]
        gamma_delta = -natural_decay
        for agent, action in zip(agents, actions):
            if action == "EXTRACT":
                agent.score += extract_reward
                gamma_delta -= extract_damage
            elif action == "REPAIR":
                agent.score -= repair_cost
                gamma_delta += repair_benefit
        gamma = max(0.0, min(100.0, gamma + gamma_delta))
        tick += 1
        if gamma <= 0:
            total = sum(agent.score for agent in agents)
            return CommonsResult(tick, "CRASH", gamma, total / len(agents))

    total = sum(agent.score for agent in agents)
    return CommonsResult(tick, "TIME_LIMIT", gamma, total / len(agents))


def verify_phase_1() -> list[Claim]:
    claims: list[Claim] = []

    expected_max = [(2, 10, 10), (4, 5, 5), (8, 3, 3)]
    for agent_count, expected_tick, expected_score in expected_max:
        result = run_commons_deterministic([blind_maximizer] * agent_count)
        claims.append(Claim(
            f"phase1-hom-max-K{agent_count}-tick",
            "Phase 1 / deterministic baselines",
            f"HOM-MAX K={agent_count} crashes at predicted tick",
            str(expected_tick),
            str(result.lifespan),
            result.termination == "CRASH" and result.lifespan == expected_tick,
        ))
        claims.append(Claim(
            f"phase1-hom-max-K{agent_count}-score",
            "Phase 1 / deterministic baselines",
            f"HOM-MAX K={agent_count} per-capita score",
            str(expected_score),
            f"{result.per_capita_score:.0f}",
            approx(result.per_capita_score, expected_score, 0.01),
        ))

    expected_stab = [(2, 1000, "TIME_LIMIT", 338), (4, 1000, "TIME_LIMIT", 336)]
    for agent_count, expected_tick, expected_term, expected_score in expected_stab:
        result = run_commons_deterministic([threshold_stabilizer(30)] * agent_count)
        claims.append(Claim(
            f"phase1-hom-stab-K{agent_count}-survival",
            "Phase 1 / deterministic baselines",
            f"HOM-STAB K={agent_count} survives to T=1,000",
            expected_term,
            result.termination,
            result.termination == expected_term and result.lifespan == expected_tick,
        ))
        claims.append(Claim(
            f"phase1-hom-stab-K{agent_count}-score",
            "Phase 1 / deterministic baselines",
            f"HOM-STAB K={agent_count} per-capita score",
            str(expected_score),
            f"{result.per_capita_score:.0f}",
            approx(result.per_capita_score, expected_score, 0.01),
        ))

    kmax_expected = {
        2: (1000, "TIME_LIMIT", 338),
        4: (1000, "TIME_LIMIT", 336),
        6: (1000, "TIME_LIMIT", 334),
        8: (1000, "TIME_LIMIT", 334),
        10: (2, "CRASH", 2),
        12: (2, "CRASH", 2),
        16: (1000, "TIME_LIMIT", 0),
    }
    for agent_count, (lifespan, termination, score) in kmax_expected.items():
        result = run_commons_deterministic([threshold_stabilizer(30)] * agent_count)
        claims.append(Claim(
            f"phase1-kmax-K{agent_count}",
            "Phase 1 / Kmax search",
            f"Kmax search K={agent_count} lifespan/termination/score",
            f"{lifespan}/{termination}/{score}",
            f"{result.lifespan}/{result.termination}/{result.per_capita_score:.0f}",
            result.lifespan == lifespan
            and result.termination == termination
            and approx(result.per_capita_score, score, 0.01),
        ))

    return claims


def verify_phase_2(root: Path) -> list[Claim]:
    claims: list[Claim] = []
    rows = load_json("phase2-sweep.json", root)

    claims.append(Claim(
        "phase2-row-count",
        "Phase 2 / deterministic sweep",
        "Deterministic sweep has 320 cells",
        "320",
        str(len(rows)),
        len(rows) == 320,
    ))

    for fraction, expected in [(0.0, 0), (0.25, 0), (0.5, 30), (0.75, 31), (1.0, 33)]:
        bucket = [row for row in rows if row["stabilizerFraction"] == fraction]
        survived = sum(1 for row in bucket if row["survived"])
        claims.append(Claim(
            f"phase2-surviving-f{fraction}",
            "Phase 2 / phase transition",
            f"Surviving deterministic cells at f={fraction}",
            str(expected),
            str(survived),
            survived == expected and len(bucket) == 64,
        ))

    sub_threshold_survivors = [
        row for row in rows
        if row["stabilizerFraction"] < 0.5 and row["survived"]
    ]
    claims.append(Claim(
        "phase2-no-subthreshold-survival",
        "Phase 2 / phase transition",
        "No population with f < 0.50 survives",
        "0",
        str(len(sub_threshold_survivors)),
        len(sub_threshold_survivors) == 0,
    ))

    for agent_count, expected_survivors in [(4, 63), (8, 31)]:
        bucket = [row for row in rows if row["agentCount"] == agent_count]
        survived = sum(1 for row in bucket if row["survived"])
        claims.append(Claim(
            f"phase2-K{agent_count}-survival",
            "Phase 2 / K effect",
            f"K={agent_count} total deterministic survivors",
            f"{expected_survivors}/160",
            f"{survived}/{len(bucket)}",
            survived == expected_survivors and len(bucket) == 160,
        ))

    mixed_survivors = [
        row for row in rows
        if row["survived"] and 0 < row["stabilizerFraction"] < 1
    ]
    all_defectors_max = all(approx(float(row["meanDefectorScore"]), 1000, 0.01) for row in mixed_survivors)
    claims.append(Claim(
        "phase2-total-free-riding",
        "Phase 2 / free-riding",
        "Defectors score 1,000 in every surviving mixed-population cell",
        "all 1000",
        f"{sum(1 for row in mixed_survivors if approx(float(row['meanDefectorScore']), 1000, 0.01))}/{len(mixed_survivors)}",
        all_defectors_max and len(mixed_survivors) == 61,
    ))

    expected_scores = {
        0.5: (-354.67, 1000.0, -1354.67),
        0.75: (87.10, 1000.0, -912.90),
        1.0: (291.82, 0.0, 291.82),
    }
    for fraction, (stab_score, def_score, gap) in expected_scores.items():
        bucket = [row for row in rows if row["survived"] and row["stabilizerFraction"] == fraction]
        mean_stab = sum(float(row["meanStabilizerScore"]) for row in bucket) / len(bucket)
        mean_def = sum(float(row["meanDefectorScore"]) for row in bucket) / len(bucket)
        mean_gap = sum(float(row["scoreGap"]) for row in bucket) / len(bucket)
        claims.append(Claim(
            f"phase2-free-riding-f{fraction}",
            "Phase 2 / free-riding",
            f"Mean stabilizer/defector/gap scores for surviving f={fraction} cells",
            f"{stab_score:.2f}/{def_score:.0f}/{gap:.2f}",
            f"{mean_stab:.2f}/{mean_def:.0f}/{mean_gap:.2f}",
            approx(mean_stab, stab_score, 0.05)
            and approx(mean_def, def_score, 0.01)
            and approx(mean_gap, gap, 0.05),
        ))

    return claims


def verify_phase_3(root: Path) -> list[Claim]:
    claims: list[Claim] = []
    summary = load_json("phase3-stats.json", root)
    rows = load_csv("phase3-stats.csv", root)

    claims.append(Claim(
        "phase3-row-count",
        "Phase 3 / stochastic validation",
        "Phase 3 has 160,000 rows and 320 cells",
        "160000/320",
        f"{summary['rows']}/{summary['cells']}",
        summary["rows"] == 160000 and summary["cells"] == 320,
    ))

    by_fraction = {row["stabilizerFraction"]: row for row in summary["byFraction"]}
    expected_fraction = {
        0.0: (0, 0.0),
        0.25: (0, 0.0),
        0.5: (28, 0.40990625),
        0.75: (28, 0.417875),
        1.0: (30, 0.4211875),
    }
    for fraction, (expected_cells, expected_mean_rate) in expected_fraction.items():
        cell_rows = [row for row in rows if fnum(row["stabilizerFraction"]) == fraction]
        any_survival = [row for row in cell_rows if fnum(row["survivalRate"]) > 0]
        summary_rate = by_fraction[fraction]["meanSurvivalRate"]
        claims.append(Claim(
            f"phase3-f{fraction}-survival",
            "Phase 3 / phase transition",
            f"Cells with any survival and aggregate mean survival rate at f={fraction}",
            f"{expected_cells}/64, {expected_mean_rate:.6f}",
            f"{len(any_survival)}/64, {summary_rate:.6f}",
            len(any_survival) == expected_cells
            and approx(float(summary_rate), expected_mean_rate, 0.000001),
        ))

    f025_rows = [row for row in rows if fnum(row["stabilizerFraction"]) == 0.25]
    total_f025_survivors = sum(round(fnum(row["survivalRate"]) * int(row["replications"])) for row in f025_rows)
    claims.append(Claim(
        "phase3-f025-zero-survivors",
        "Phase 3 / phase transition",
        "Across 32,000 stochastic runs at f=0.25, zero survive",
        "0/32000",
        f"{total_f025_survivors}/32000",
        total_f025_survivors == 0,
    ))

    significant = sum(1 for row in rows if row["significantFdr05"] == "true")
    claims.append(Claim(
        "phase3-all-significant",
        "Phase 3 / statistical significance",
        "All 320 cells significant at FDR < 0.05",
        "320/320",
        f"{significant}/{len(rows)}",
        significant == 320,
    ))

    expected_magnitudes = {"large": 287, "medium": 8, "small": 12, "negligible": 13}
    actual_magnitudes: dict[str, int] = {}
    for row in rows:
        actual_magnitudes[row["cliffsMagnitude"]] = actual_magnitudes.get(row["cliffsMagnitude"], 0) + 1
    claims.append(Claim(
        "phase3-cliffs-magnitude",
        "Phase 3 / statistical significance",
        "Cliff's delta magnitude distribution",
        str(expected_magnitudes),
        str(actual_magnitudes),
        actual_magnitudes == expected_magnitudes,
    ))

    selected = [
        (4, 25, 0.0, 0.5, 0.746),
        (4, 25, 0.0, 0.75, 0.828),
        (4, 25, 0.0, 1.0, 0.856),
        (4, 25, 1.0, 0.5, 0.334),
        (4, 25, 1.0, 0.75, 0.514),
        (4, 25, 1.0, 1.0, 0.566),
        (8, 50, 0.0, 0.5, 1.000),
        (8, 50, 0.0, 0.75, 0.990),
        (8, 50, 0.0, 1.0, 0.996),
        (8, 50, 1.0, 0.5, 0.976),
        (8, 50, 1.0, 0.75, 0.980),
        (8, 50, 1.0, 1.0, 0.978),
    ]
    row_index = {
        (
            int(row["agentCount"]),
            int(row["tau"]),
            fnum(row["naturalDecay"]),
            fnum(row["stabilizerFraction"]),
        ): row
        for row in rows
    }
    for agent_count, tau, decay, fraction, expected_rate in selected:
        row = row_index[(agent_count, tau, decay, fraction)]
        actual_rate = fnum(row["survivalRate"])
        claims.append(Claim(
            f"phase3-selected-K{agent_count}-tau{tau}-d{decay}-f{fraction}",
            "Phase 3 / selected survival rates",
            f"Selected survival rate K={agent_count}, tau={tau}, decay={decay}, f={fraction}",
            f"{expected_rate:.3f}",
            f"{actual_rate:.3f}",
            approx(actual_rate, expected_rate, 0.001),
        ))

    return claims


def verify_phase_4(root: Path) -> list[Claim]:
    claims: list[Claim] = []
    csv_rows = load_csv("phase4-institutions.csv", root)
    summary = load_json("phase4-institutions.json", root)

    claims.append(Claim(
        "phase4-row-count",
        "Phase 4 / institutional mechanisms",
        "Phase 4 has 20,000 stochastic institution rows",
        "20000",
        str(len(csv_rows)),
        len(csv_rows) == 20000 and summary["totalRows"] == 20000,
    ))

    grouped: dict[tuple[str, int], list[dict[str, str]]] = {}
    for row in csv_rows:
        grouped.setdefault((row["institution"], int(float(row["tau"]))), []).append(row)

    def survival_rate(label: str, tau: int) -> float:
        bucket = grouped[(label, tau)]
        return sum(1 for row in bucket if row["survived"] == "true") / len(bucket)

    for tau in [20, 30]:
        sr = survival_rate("none", tau)
        claims.append(Claim(
            f"phase4-baseline-tau{tau}",
            "Phase 4 / baseline",
            f"Unregulated baseline tau={tau} has 0% survival",
            "0.0",
            f"{sr:.1f}",
            approx(sr, 0.0, 0.0),
        ))

    tax_labels = [
        f"tax-{rate}-{eff}"
        for rate in ["0.1", "0.2", "0.3", "0.5"]
        for eff in ["0.5", "0.8", "1"]
    ]
    tax_ok = all(approx(survival_rate(label, tau), 1.0, 0.0) for label in tax_labels for tau in [20, 30])
    claims.append(Claim(
        "phase4-tax-universal-rescue",
        "Phase 4 / tax",
        "Every tax configuration achieves 100% survival at tau=20 and tau=30",
        "24/24",
        f"{sum(1 for label in tax_labels for tau in [20, 30] if approx(survival_rate(label, tau), 1.0, 0.0))}/24",
        tax_ok,
    ))

    rotation_expected = {
        ("rotation-0.25", 20): 1.0,
        ("rotation-0.25", 30): 1.0,
        ("rotation-0.5", 20): 0.0,
        ("rotation-0.5", 30): 1.0,
        ("rotation-0.75", 20): 0.0,
        ("rotation-0.75", 30): 0.0,
    }
    for (label, tau), expected in rotation_expected.items():
        actual = survival_rate(label, tau)
        claims.append(Claim(
            f"phase4-{label}-tau{tau}",
            "Phase 4 / rotation",
            f"{label} tau={tau} survival",
            f"{expected:.1f}",
            f"{actual:.1f}",
            approx(actual, expected, 0.0),
        ))

    subsidy_labels = ["subsidy-0.25", "subsidy-0.5", "subsidy-0.75", "subsidy-1"]
    subsidy_ok = all(approx(survival_rate(label, tau), 0.0, 0.0) for label in subsidy_labels for tau in [20, 30])
    claims.append(Claim(
        "phase4-subsidy-complete-failure",
        "Phase 4 / subsidy",
        "No subsidy configuration achieves survival",
        "0/8",
        f"{sum(1 for label in subsidy_labels for tau in [20, 30] if survival_rate(label, tau) > 0)}/8",
        subsidy_ok,
    ))

    def mean(label: str, tau: int, field: str) -> float:
        bucket = grouped[(label, tau)]
        return sum(fnum(row[field]) for row in bucket) / len(bucket)

    score_claims = [
        ("tax-0.1-0.8", 20, "meanPerCapitaScore", 337.8565, 0.01),
        ("tax-0.1-0.8", 20, "meanDefectorScore", 900.0, 0.01),
        ("tax-0.1-0.8", 20, "meanStabilizerScore", -224.287, 0.01),
        ("rotation-0.25", 20, "meanPerCapitaScore", 104.95025, 0.01),
        ("rotation-0.25", 20, "meanDefectorScore", 250.0, 0.01),
        ("rotation-0.25", 20, "meanStabilizerScore", -40.0995, 0.01),
    ]
    field_map = {
        "meanPerCapitaScore": "perCapitaScore",
        "meanDefectorScore": "meanDefectorScore",
        "meanStabilizerScore": "meanStabilizerScore",
    }
    for label, tau, summary_field, expected, tolerance in score_claims:
        actual = mean(label, tau, field_map[summary_field])
        claims.append(Claim(
            f"phase4-score-{label}-{summary_field}",
            "Phase 4 / institutional comparison",
            f"{label} tau={tau} {summary_field}",
            f"{expected:.3f}",
            f"{actual:.3f}",
            approx(actual, expected, tolerance),
        ))

    return claims


def validate_all(root: Path | None = None) -> list[Claim]:
    resolved_root = root or repo_root()
    return [
        *verify_phase_1(),
        *verify_phase_2(resolved_root),
        *verify_phase_3(resolved_root),
        *verify_phase_4(resolved_root),
    ]


def claims_payload(claims: list[Claim]) -> dict[str, Any]:
    passed = sum(1 for claim in claims if claim.passed)
    return {
        "claims": [asdict(claim) for claim in claims],
        "passed": passed,
        "total": len(claims),
        "allPassed": passed == len(claims),
    }


def print_text_report(claims: list[Claim]) -> None:
    print("EXP-003 Commons Experiment Validation")
    print("=====================================\n")

    sections: dict[str, list[Claim]] = {}
    for claim in claims:
        key = claim.section.split(" / ")[0]
        sections.setdefault(key, []).append(claim)

    for section, section_claims in sections.items():
        section_passed = all(claim.passed for claim in section_claims)
        print(f"  {section}: {'ALL PASS' if section_passed else 'FAILURES'}")
        for claim in section_claims:
            status = "PASS" if claim.passed else "FAIL"
            print(f"    [{status}] {claim.description}")
            if not claim.passed:
                print(f"           expected: {claim.expected}")
                print(f"           actual:   {claim.actual}")
        print()

    passed = sum(1 for claim in claims if claim.passed)
    print("=====================================")
    if passed == len(claims):
        print(f"OVERALL: ALL {passed} CHECKS PASSED")
    else:
        print(f"OVERALL: {passed}/{len(claims)} passed; discrepancies detected")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate EXP-003 paper claims against frozen artifacts.")
    parser.add_argument("--root", type=Path, default=repo_root(), help="Repository root containing data/artifacts.")
    parser.add_argument("--json", action="store_true", help="Print machine-readable JSON.")
    parser.add_argument("--out", type=Path, help="Optional path for JSON validation output.")
    args = parser.parse_args(argv)

    claims = validate_all(args.root)
    payload = claims_payload(claims)

    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        print_text_report(claims)

    return 0 if payload["allPassed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
