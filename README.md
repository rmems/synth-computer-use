# synth-computer-use

Multimodal GUI interaction examples belong here, using mock fixtures with observable interface states and expected outcomes.

Synthetic Factory (synthetic-factory) is the source for selective extraction into this repository. Its long-term architecture remains open. No content has been extracted during this initialization.

## Offline mock observation contract

From the repository root, run the following in PowerShell. It checks both exit codes and compares the two canonical JSON outputs.

```powershell
$first = python verify_mock_observation.py
if ($LASTEXITCODE -ne 0) { throw "First verification run failed" }
$second = python verify_mock_observation.py
if ($LASTEXITCODE -ne 0) { throw "Second verification run failed" }
if ($first -cne $second) { throw "Verification outputs differ" }
$first
```

Two runs with Python 3.15.0 produced identical evidence. One candidate passed structural validation and its application outcome remains unverified. The verifier rejected all six negative cases with the expected codes.

| Negative case | Rejection code |
| --- | --- |
| Swapped observation | `OBSERVATION_ORDER` |
| Missing mock asset | `MISSING_MOCK_ASSET` |
| Action bound to a future frame | `ACTION_FRAME_MISMATCH` |
| Embedded answer key | `PROMPT_FIELD_NOT_ALLOWED` |
| Answer key inside an accessibility node | `INVALID_ACCESSIBILITY_NODE` |
| Future image referenced by both the current prompt and its observation record | `MOCK_ASSET_FRAME_MISMATCH` |

The verifier emits the verdicts and SHA-256 digests to stdout under separate candidate and negative-evidence sections. It creates no generated files. If retaining stdout for a handoff, save it outside the checkout.

[`mock_observation.json`](mock_observation.json) contains the held-out `mock-sticker-board-v1` multimodal SFT input example. Each step's input consists of its prompt and the referenced inline PBM image and accessibility nodes. The verifier pins the references, image content, and accessibility node fields and values for each frame. The paired response is a simulated action record. Assemble each input from its own prompt and references. The fixture bundle also contains later observations and an expected-state record for verification context and should never be included wholesale in a prompt.

### Rights and provenance

The fictional sticker board, images, accessibility descriptions and action proposals were authored in this repository for RM-2864. The example uses no third-party assets, captures or provider output. The source checkout revision was `a0d96e6247d179eeb42ec8925ed3be691765ebd9`, and the emitted fixture digest identifies the authored content. The `mock-sticker-board` family belongs to the `held-out` split. This provenance note records authorship and the local verification scope. Training and publication rights have no recorded approval.

The verifier checks only the structure of the authored sequence. Application success remains unverified pending rendered replay and a saved-state check. The local prompt and simulated proposal fields are a producer-side pair. They lack Factory's replay-verified `training_view`, independent outcome evidence and route-specific rights approval. Shared export and admission compatibility remains unverified.
