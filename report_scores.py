"""Add up the scores in a results file and print the pass rate.

Run it from the terminal:
    python report_scores.py results/baseline_held_out.json

A reply passes when it passes every criterion in rubric.md.
"""

import json
import sys

if len(sys.argv) != 2:
    sys.exit("Use it like this: python report_scores.py results/baseline_held_out.json")

path = sys.argv[1]
try:
    with open(path, encoding="utf-8") as file:
        results = json.load(file)
except FileNotFoundError:
    sys.exit(f"There is no file named {path}. Check the name in the results folder.")
except json.JSONDecodeError as error:
    print(f"{path} has a typo near line {error.lineno}.")
    print("A score is true or false: lowercase, with no quote marks.")
    print("Check that line and the one above it. Every line of scores but the last ends with a comma.")
    sys.exit(1)

# Stop if any score is still empty, or is something other than true or false.
problems = []
for result in results:
    for criterion, score in result["scores"].items():
        if score is None:
            problems.append(f"Case {result['id']} has no score yet for \"{criterion}\".")
        elif score is not True and score is not False:
            problems.append(f"Case {result['id']}, \"{criterion}\": the score must be true or false, not {json.dumps(score)}.")
if problems:
    print(f"{path} isn't fully scored yet. {len(problems)} score(s) need fixing. The first few:")
    for problem in problems[:4]:
        print("  -", problem)
    print("Change each null to true (pass) or false (fail), save the file, and run this again.")
    sys.exit(1)

total = len(results)
print(f"{path}: {total} replies\n")

# How many replies pass each criterion?
never_failed = []
for criterion in results[0]["scores"]:
    passed = len([r for r in results if r["scores"][criterion]])
    print(f"  {criterion}: {passed} of {total}")
    if passed == total:
        never_failed.append(criterion)

# How many replies pass every criterion?
passing = [r for r in results if all(r["scores"].values())]
failing = [r for r in results if not all(r["scores"].values())]

percent = round(100 * len(passing) / total)
print(f"\nPass rate: {len(passing)} of {total} replies pass every criterion ({percent}%)")
print("Failed cases:", ", ".join(str(r["id"]) for r in failing) or "none")

if never_failed:
    print("\nPassed on every reply in this run:", ", ".join(never_failed))
    print("That is not a mistake, and you don't have to fix anything.")
    print("But a criterion that has never failed hasn't shown that it can catch a bad reply.")
    print("For each one, try adding a test case that is meant to make it fail, then run again.")
