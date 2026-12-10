"""Run test cases through your assistant and save the replies, ready to score.

Run it from the terminal:
    python run_tests.py held_out baseline

The first word says which cases to run: tuning, held_out, or the number
of one case (for example 3).
The second word is a name for this run. You choose it.

The replies are saved in the results folder. Open that file and score
each reply by hand with rubric.md: change each null to true (pass) or
false (fail). Then run report_scores.py on the file.
"""

import json
import os
import sys
import time

# ---------- Your criteria ----------
# Type a short name for each criterion in your rubric.md, in the same
# order. One name on each line, inside quote marks, with a comma after it.
# Three or four names. Delete the lines you don't need.
CRITERIA = [
    "format",
    "on_topic",
    "stressed_caps",
    "word_and_situation",
]

# ---------- You don't need to change anything below this line ----------
STARTER_CRITERIA = ["criterion 1", "criterion 2", "criterion 3"]
KINDS = ["typical", "edge", "known_failure"]
HALVES = ["tuning", "held_out"]
STARTER_INPUTS = ["How many hours should I study for a stats midterm?", "ok"]
STARTER_TURNS = [["I have a chemistry exam on Friday.", "What should I do tonight?"]]

if len(sys.argv) != 3:
    sys.exit("Use it like this: python run_tests.py held_out baseline")

which_cases = sys.argv[1]
run_name = sys.argv[2]

if CRITERIA == STARTER_CRITERIA:
    print("CRITERIA still has the starter names.")
    print("Open run_tests.py and type your own criterion names near the top, then run this again.")
    sys.exit(1)

# ---------- Read and check the test set ----------
try:
    with open("test_set.json", encoding="utf-8") as file:
        test_set = json.load(file)
except FileNotFoundError:
    sys.exit("There is no test_set.json in this folder.")
except json.JSONDecodeError as error:
    print(f"test_set.json has a typo near line {error.lineno}.")
    print("Look at that line and the one above it for a missing comma or quote mark.")
    print("Every case ends with }, and the last case ends with } and no comma.")
    sys.exit(1)

problems = []
seen_ids = []
for position, case in enumerate(test_set, start=1):
    label = f"Case {case.get('id', '(number ' + str(position) + ' in the file)')}"
    if "id" not in case:
        problems.append(f"{label} has no id.")
    elif case["id"] in seen_ids:
        problems.append(f"Two cases have the id {case['id']}. Every id must be different.")
    seen_ids.append(case.get("id"))
    if case.get("kind") not in KINDS:
        problems.append(f"{label}: kind must be one of {', '.join(KINDS)}.")
    if case.get("half") not in HALVES:
        problems.append(f"{label}: half must be tuning or held_out.")
    if ("input" in case) == ("turns" in case):
        problems.append(f"{label} needs either input (one message) or turns (a list of messages), not both.")
    if "turns" in case and not (isinstance(case["turns"], list) and case["turns"]):
        problems.append(f"{label}: turns must be a list of messages inside [ and ].")
    for field in ["must_do", "guards_against"]:
        if not case.get(field):
            problems.append(f"{label} has no {field}.")
if problems:
    print("test_set.json needs a few fixes before it can run:")
    for problem in problems:
        print("  -", problem)
    sys.exit(1)

if which_cases in HALVES:
    cases = [case for case in test_set if case["half"] == which_cases]
    output_path = os.path.join("results", f"{run_name}_{which_cases}.json")
else:
    cases = [case for case in test_set if str(case["id"]) == which_cases]
    output_path = os.path.join("results", f"{run_name}_case_{which_cases}.json")

if not cases:
    sys.exit(f"No cases found for '{which_cases}'. Use tuning, held_out, or a case number.")

if os.path.exists(output_path):
    # Running again would replace the scores you filled in by hand.
    sys.exit(f"{output_path} already exists. Pick a new run name.")

# The three cases that come with the starter are about a study buddy.
examples = [case for case in cases if case.get("input") in STARTER_INPUTS or case.get("turns") in STARTER_TURNS]
if examples:
    numbers = ", ".join(str(case["id"]) for case in examples)
    print(f"Case(s) {numbers} in test_set.json are the starter's examples, written for a study buddy.")
    print("Your test set should have cases written for your own assistant.")
    answer = input("Type yes to run the examples anyway, or press Enter to stop and replace them: ")
    if answer.strip().lower() != "yes":
        print("Stopped. Replace the example cases in test_set.json, then run this again.")
        sys.exit(0)

# ---------- Check the key before the first call ----------
from dotenv import load_dotenv

load_dotenv()
if not (os.environ.get("LLM_API_KEY",) and os.environ.get("LLM_BASE_URL") and os.environ.get("LLM_MODEL")):
    print("Your .env file is missing the key, the base URL or the model.")
    print("Run this and follow what it prints, then try again:")
    print("    python setup_check.py")
    sys.exit(1)

import openai

import assistant

STARTER_PROMPT = """You are a friendly, helpful assistant.
Keep your answers short: two or three sentences."""
if assistant.SYSTEM_PROMPT.strip() == STARTER_PROMPT:
    print("The SYSTEM_PROMPT in assistant.py is still the starter prompt, not your own.")
    answer = input("Type yes if that really is your assistant's prompt, or press Enter to stop: ")
    if answer.strip().lower() != "yes":
        print("Stopped. Paste your system prompt into assistant.py, then run this again.")
        sys.exit(0)

# ---------- Run the cases ----------
results = []
failed = []  # the ids of any cases that got no reply
for case in cases:
    # Most cases have one message. A case with turns has a list of them.
    if "turns" in case:
        user_messages = case["turns"]
    else:
        user_messages = [case["input"]]

    print(f"Running case {case['id']} ({len(user_messages)} message(s)) ...")

    # Send the messages in order, the way the app would.
    conversation = []
    reply = ""
    for user_message in user_messages:
        conversation.append({"role": "user", "content": user_message})
        try:
            reply = assistant.get_reply(conversation)
        except openai.APIError as error:
            failed.append(case["id"])
            print(f"  Case {case['id']} got an error: {error}")
            reply = f"(No reply. The model returned an error: {error})"
            break
        conversation.append({"role": "assistant", "content": reply})
        time.sleep(1)  # a short pause so we don't send requests too fast

    result = {"id": case["id"], "kind": case["kind"]}
    if "turns" in case:
        result["turns"] = case["turns"]
    else:
        result["input"] = case["input"]
    result["must_do"] = case["must_do"]
    # For a case with turns, this is the reply to the last message.
    result["reply"] = reply
    result["reply_words"] = len(reply.split())
    # Fill these in by hand: true for pass, false for fail.
    result["scores"] = {criterion: None for criterion in CRITERIA}
    result["note"] = ""
    results.append(result)

os.makedirs("results", exist_ok=True)
with open(output_path, "w", encoding="utf-8") as file:
    json.dump(results, file, indent=2, ensure_ascii=False)
    file.write("\n")

replies = "1 reply" if len(results) == 1 else f"{len(results)} replies"
print(f"\nSaved {replies} in {output_path}.")
if failed:
    numbers = ", ".join(str(case_id) for case_id in failed)
    print(f"No reply for case(s): {numbers}. The error is printed above.")
    print("Wait a minute, then run this again with a new run name.")
else:
    print("Now open that file and score each reply with rubric.md:")
    print("change each null to true (pass) or false (fail). Then run:")
    print(f"    python report_scores.py {output_path}")
