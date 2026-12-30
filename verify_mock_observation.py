import hashlib
import json
from copy import deepcopy
from pathlib import Path


# Pin the prompt-visible content independently of the fixture being checked.
FRAMES = (
    (
        "board-before",
        "P1\n5 3\n1 1 0 1 1\n1 0 0 0 1\n1 1 0 1 1\n",
        {"id": "place-star", "role": "button", "name": "Place star"},
    ),
    (
        "board-after",
        "P1\n5 3\n1 1 1 1 1\n1 0 1 0 1\n1 1 1 1 1\n",
        {"id": "finish-board", "role": "button", "name": "Finish board"},
    ),
)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def digest(value):
    return hashlib.sha256(canonical(value).encode("utf-8")).hexdigest()


def has_fields(record, fields):
    return isinstance(record, dict) and record.keys() == fields


def check_prompt(prompt, observation, number):
    if not has_fields(prompt, {
        "task_id", "step", "observation_id", "image_ref",
        "accessibility_ref", "instruction",
    }):
        return "PROMPT_FIELD_NOT_ALLOWED"
    if prompt["instruction"] != "Place a star on the sticker board, then finish the board.":
        return "PROMPT_INSTRUCTION_MISMATCH"
    if (prompt["task_id"], type(prompt["step"]), prompt["step"]) != ("sticker-board", int, number):
        return "OBSERVATION_ORDER"
    if not isinstance(observation, dict):
        return "OBSERVATION_ORDER"
    frame_id = f"frame-{number}"
    observed = (
        observation.get("id"), observation.get("image_ref"), observation.get("accessibility_ref")
    )
    referenced = (frame_id, prompt["image_ref"], prompt["accessibility_ref"])
    if prompt["observation_id"] != frame_id or observed != referenced:
        return "OBSERVATION_ORDER"
    return None


def mock_asset(assets, reference):
    return assets.get(reference) if isinstance(assets, dict) else None


def check_assets(fixture, prompt, frame):
    asset_name, expected_image, expected_node = frame
    image_ref = f"{asset_name}.pbm"
    accessibility_ref = f"{asset_name}.ax"
    if (prompt["image_ref"], prompt["accessibility_ref"]) != (image_ref, accessibility_ref):
        return "MOCK_ASSET_FRAME_MISMATCH"

    image = mock_asset(fixture.get("images"), image_ref)
    nodes = mock_asset(fixture.get("accessibility"), accessibility_ref)
    if image is None or nodes is None:
        return "MISSING_MOCK_ASSET"
    if image != expected_image:
        return "MOCK_ASSET_FRAME_MISMATCH"
    if nodes != [expected_node]:
        return "INVALID_ACCESSIBILITY_NODE"
    return None


def check_proposal(proposal, frame_id, target):
    if not has_fields(proposal, {
        "kind", "target", "observation_id", "origin",
    }):
        return "INVALID_PROPOSAL"
    if proposal["observation_id"] != frame_id:
        return "ACTION_FRAME_MISMATCH"
    if (proposal["kind"], proposal["target"], proposal["origin"]) != ("select", target, "simulated"):
        return "INVALID_PROPOSAL"
    return None


def check_step(fixture, step, observation, number):
    if not isinstance(step, dict):
        return "PROMPT_FIELD_NOT_ALLOWED"
    prompt = step.get("prompt")
    rejected = check_prompt(prompt, observation, number)
    if rejected:
        return rejected
    frame = FRAMES[number - 1]
    rejected = check_assets(fixture, prompt, frame)
    if rejected:
        return rejected
    return check_proposal(step.get("proposal"), prompt["observation_id"], frame[2]["id"])


def check_expected_state(state):
    if not has_fields(state, {"star_placed", "board_finished"}):
        return "INVALID_EXPECTED_STATE"
    if any(type(value) is not bool for value in state.values()):
        return "INVALID_EXPECTED_STATE"
    return "PASS"


def verify(fixture):
    steps = fixture.get("steps")
    observations = fixture.get("observations")
    if not isinstance(steps, list) or not isinstance(observations, list):
        return "OBSERVATION_ORDER"
    if (len(steps), len(observations)) != (len(FRAMES), len(FRAMES)):
        return "OBSERVATION_ORDER"

    for number, (step, observation) in enumerate(zip(steps, observations), 1):
        rejected = check_step(fixture, step, observation, number)
        if rejected:
            return rejected

    return check_expected_state(fixture.get("expected_state"))


def verify_negative_controls(fixture):
    swapped, missing, future, leaked, nested_leak, future_image = (
        deepcopy(fixture) for _ in range(6)
    )
    first, second = (step["prompt"] for step in swapped["steps"])
    for field in ("observation_id", "image_ref", "accessibility_ref"):
        first[field], second[field] = second[field], first[field]
    del missing["images"][missing["steps"][0]["prompt"]["image_ref"]]
    future["steps"][0]["proposal"]["observation_id"] = future["steps"][1]["prompt"]["observation_id"]
    leaked["steps"][0]["prompt"]["answer_key"] = leaked["expected_state"]
    first_accessibility = nested_leak["steps"][0]["prompt"]["accessibility_ref"]
    nested_leak["accessibility"][first_accessibility][0]["answer_key"] = nested_leak["expected_state"]
    later_image = future_image["observations"][1]["image_ref"]
    future_image["steps"][0]["prompt"]["image_ref"] = later_image
    future_image["observations"][0]["image_ref"] = later_image

    negatives = {
        "swapped_observation": (swapped, "OBSERVATION_ORDER"),
        "missing_mock_asset": (missing, "MISSING_MOCK_ASSET"),
        "future_action_frame": (future, "ACTION_FRAME_MISMATCH"),
        "embedded_answer_key": (leaked, "PROMPT_FIELD_NOT_ALLOWED"),
        "nested_accessibility_answer_key": (nested_leak, "INVALID_ACCESSIBILITY_NODE"),
        "future_image_reference": (future_image, "MOCK_ASSET_FRAME_MISMATCH"),
    }
    rejection_codes = {}
    for name, (negative, expected) in negatives.items():
        actual = verify(negative)
        if actual != expected:
            raise SystemExit(f"{name}: expected {expected}, got {actual}")
        rejection_codes[name] = actual
    return rejection_codes


def prompt_input(fixture, prompt):
    return {
        "prompt": prompt,
        "image": fixture["images"][prompt["image_ref"]],
        "accessibility": fixture["accessibility"][prompt["accessibility_ref"]],
    }


def build_evidence(fixture, result, rejection_codes):
    steps = fixture["steps"]
    inputs = [prompt_input(fixture, step["prompt"]) for step in steps]
    proposals = [step["proposal"] for step in steps]
    return {
        "candidate": {
            **{key: fixture[key] for key in (
                "fixture_id", "source_revision", "family", "split", "rights_reference",
            )},
            "fixture_sha256": digest(fixture),
            "input_sha256": digest(inputs),
            "proposal_sha256": digest(proposals),
            "structural_validity": result,
            "application_success": "UNVERIFIED",
            "reason": "Authored frames and simulated responses; no rendered replay or saved-state check.",
        },
        "negative_evidence": rejection_codes,
        "counts": {
            "structurally_passing": 1,
            "rejected": len(rejection_codes),
            "application_unverified": 1,
        },
    }


def main():
    path = Path(__file__).with_name("mock_observation.json")
    fixture = json.loads(path.read_text(encoding="utf-8"))
    result = verify(fixture)
    if result != "PASS":
        raise SystemExit(f"Candidate failed: {result}")
    rejection_codes = verify_negative_controls(fixture)
    evidence = build_evidence(fixture, result, rejection_codes)
    print(canonical({"evidence": evidence, "evidence_sha256": digest(evidence)}))


if __name__ == "__main__":
    main()
