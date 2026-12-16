# Adding or changing a model

## What a model looks like

One folder, under the folder of its type, with everything it needs:

```
validators/validate_values_between/
  __init__.py      makes the class importable from the folder
  model.py         the model
  model.toml       what it is: name, version, dependencies
  README.md        when to use it, an example, its settings
  test_model.py    its tests, the README's example among them
```

People copy this folder into their own repository, so:

- It imports nothing from the rest of this one. Inside the folder, use relative imports.
- Everything in it is meant to be read. Clear beats clever.
- What differs between users, such as a limit, is a setting and not something to edit in the code.

## model.toml

```toml
name = "validate-values-between"     # the folder's name, with - for _
type = "validator"                   # predictor, validator, optimizer or simulator
version = "1.0.0"
title = "Validate values between"
description = "Removes values below a minimum or above a maximum, and flags them."
class = "ValidateValuesBetween"      # the class in model.py
access = "open"
toolkit = ">=0.11"                   # the rebase-toolkit versions it works with
dependencies = ["polars>=1.30"]      # everything else it imports
```

## A new validator

1. Write the README first: what it catches, and an example with what goes in and what comes out.
2. Turn the example into a test.
3. Write the class. Its name starts with `Validate`, as in `ValidateValuesBetween`.
4. Never drop a value without a flag that says why.
5. Add an example to `gallery/examples.py`, so that it shows up in the gallery: `uv run python gallery/build.py --open`.

Keep one validator for all kinds of data when the same rule holds for all. Write separate ones when it does not:
a flat line at zero is normal for solar power at night, and a fault for wind.

## Check it

```bash
uv sync
uv run python tools/models.py check
uv run ruff check . && uv run ruff format --check . && uv run ty check
uv run pytest
```

Every pull request runs the same.

## Releases

Any change to a released model needs a new `version` in its `model.toml`; the check refuses one without.

| Change | Version |
| --- | --- |
| Results stay the same: text, speed, tests | 1.0.0 → 1.0.1 |
| Something new, and what worked still works the same | 1.0.0 → 1.1.0 |
| Same data and settings can give another result, or code that uses it must change | 1.0.0 → 2.0.0 |

When it reaches `main`, the new version is recorded in `releases.json` with its fingerprint, and tagged
`<name>/v<version>`. Nobody edits that file by hand, except to set `supported` to `false` on a version that is too old.
