# Rebase Models

Open models for energy time series, to copy into your own repository.

You don't install a model from here as a package. You copy its folder, and the code is yours: read it, run it,
change it. What you do install is the framework the models run on,
[`rebase-toolkit`](https://github.com/rebase-energy/rebase-toolkit).

> **Early days.** The framework part, `rb.Validator`, is not in a released version of `rebase-toolkit` yet.
> Names may still change.

## Models

| Model | Type | What it does |
| --- | --- | --- |
| [`ValidateValuesBetween`](validators/validate_values_between) | Validator | Removes values below a minimum or above a maximum, and flags them |
| [`ValidateNoFlatLine`](validators/validate_no_flat_line) | Validator | Removes the values of a sensor that is stuck, and flags them |
| [`ValidateNoSpikes`](validators/validate_no_spikes) | Validator | Removes single values that jump away from both their neighbours, and flags them |
| [`ValidateNoGaps`](validators/validate_no_gaps) | Validator | Flags where values are missing |

## Use a model

Copy its folder into a `models/` folder of your own, from a release:

```bash
git clone https://github.com/rebase-energy/rebase-models
mkdir -p models/validate_values_between
git -C rebase-models archive validate-values-between/v1.0.0:validators/validate_values_between \
  | tar -xf - -C models/validate_values_between
```

Then import it from there:

```python
import rebase as rb
from models.validate_values_between import ValidateValuesBetween

chain = rb.ModelChain([ValidateValuesBetween(max_value=30)], quantity="wind-speed")
outcomes = chain.run(series)
```

## Is my copy still the original?

Every release has a fingerprint, made from the files in its folder. An unchanged copy has the same one, in any
repository:

```console
$ python rebase-models/tools/models.py status models/validate_values_between
supported: validate-values-between 1.0.0, unchanged
```

| Answer | Meaning |
| --- | --- |
| `supported` | One of our releases, unchanged, though maybe not the latest |
| `outdated` | One of our releases, unchanged, but too old to support |
| `modified` | Started as ours, and was changed |
| `custom` | Not one of our models |

Any change counts, reformatting included, so leave the folder out of your automatic formatting. To keep a copy
supported, give settings where you use the model, or build on its class in a file of your own.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Licensed under [Apache 2.0](LICENSE).
