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


def verify(fixture):
    steps = fixture["steps"]
    observations = fixture["observations"]
    if len(steps) != len(FRAMES) or len(observations) != len(FRAMES):
        return "OBSERVATION_ORDER"

    for number, (step, observation, frame) in enumerate(zip(steps, observations, FRAMES), 1):
        prompt = step["prompt"]
        if set(prompt) != {
            "task_id", "step", "observation_id", "image_ref",
            "accessibility_ref", "instruction",
        }:
            return "PROMPT_FIELD_NOT_ALLOWED"
        if prompt["instruction"] != "Place a star on the sticker board, then finish the board.":
            return "PROMPT_INSTRUCTION_MISMATCH"
        if (
            prompt["task_id"] != "sticker-board"
            or type(prompt["step"]) is not int
            or prompt["step"] != number
            or observation["id"] != f"frame-{number}"
            or prompt["observation_id"] != observation["id"]
            or prompt["image_ref"] != observation["image_ref"]
            or prompt["accessibility_ref"] != observation["accessibility_ref"]
        ):
            return "OBSERVATION_ORDER"

        asset_name, expected_image, expected_node = frame
        image_ref = f"{asset_name}.pbm"
        accessibility_ref = f"{asset_name}.ax"
        if prompt["image_ref"] != image_ref or prompt["accessibility_ref"] != accessibility_ref:
            return "MOCK_ASSET_FRAME_MISMATCH"

        image = fixture["images"].get(image_ref)
        nodes = fixture["accessibility"].get(accessibility_ref)
        if not image or not nodes:
            return "MISSING_MOCK_ASSET"
        if image != expected_image:
            return "MOCK_ASSET_FRAME_MISMATCH"
        if nodes != [expected_node]:
            return "INVALID_ACCESSIBILITY_NODE"

        proposal = step["proposal"]
        if set(proposal) != {"kind", "target", "observation_id", "origin"}:
            return "INVALID_PROPOSAL"
        if proposal["observation_id"] != prompt["observation_id"]:
            return "ACTION_FRAME_MISMATCH"
        if (
            proposal["origin"] != "simulated"
            or proposal["kind"] != "select"
            or proposal["target"] != expected_node["id"]
        ):
            return "INVALID_PROPOSAL"

    return "PASS"


def main():
    path = Path(__file__).with_name("mock_observation.json")
    fixture = json.loads(path.read_text(encoding="utf-8"))
    result = verify(fixture)
    if result != "PASS":
        raise SystemExit(f"Candidate failed: {result}")

    swapped, missing, future, leaked, nested_leak, future_image = (
        deepcopy(fixture) for _ in range(6)
    )
    swapped_steps = swapped["steps"]
    for field in ("observation_id", "image_ref", "accessibility_ref"):
        first, second = (step["prompt"] for step in swapped_steps)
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

    inputs = []
    proposals = []
    for step in fixture["steps"]:
        prompt = step["prompt"]
        inputs.append({
            "prompt": prompt,
            "image": fixture["images"][prompt["image_ref"]],
            "accessibility": fixture["accessibility"][prompt["accessibility_ref"]],
        })
        proposals.append(step["proposal"])

    evidence = {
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
    print(canonical({"evidence": evidence, "evidence_sha256": digest(evidence)}))


if __name__ == "__main__":
    main()
