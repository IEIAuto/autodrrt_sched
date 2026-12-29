# Release checklist

This directory is the public release candidate for the PI05 asynchronous scheduler.

Included are the Python package, CPU tests, deterministic example, license, notice, README, reproducibility notes, and CI workflow.

Excluded are model weights, tokenizer files, datasets, captured observations, internal evidence, logs, Docker paths, Orin paths, credentials, and access tokens.

Handoff steps are to review the documentation and licenses, run `python -m pip install .`, run `python -m unittest -v`, run `pi05-async demo --parallel --stride 12`, scan for private paths, copy this directory into the approved destination repository, and commit on the approved release branch.

The A5.1 and A6 results are fixed-hardware research evidence and are not production guarantees.
