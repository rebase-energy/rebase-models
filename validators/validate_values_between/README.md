# ValidateValuesBetween

Removes values below a minimum or above a maximum, and flags them.

## When to use it

First in a chain, to remove what is physically impossible, such as a negative wind speed. Add a second one
with tighter limits for what is possible at one site.

It does not catch a wrong value that lies inside the limits, such as a stuck sensor.

## Example

```python
import rebase as rb
from models.validate_values_between import ValidateValuesBetween

chain = rb.ModelChain(
    [
        ValidateValuesBetween(name="physical"),
        ValidateValuesBetween(name="site", max_value=30),
    ],
    name="clean-wind-speed",
    quantity="wind-speed",
)
outcomes = chain.run(series)
```

With `quantity="wind-speed"` and no limits of its own, the first step uses 0 to 70 m/s:

| Time | Before | After | Reason |
| --- | --- | --- | --- |
| 00:00 | 8.1 | 8.1 | |
| 00:10 | -1.0 | *empty* | -1.0 is below the minimum 0.0 m/s |
| 00:20 | 95.4 | *empty* | 95.4 is above the maximum 70.0 m/s |
| 00:30 | *empty* | *empty* | |

## Settings

| Setting | Type | Default | Meaning |
| --- | --- | --- | --- |
| `min_value` | number | The quantity's own minimum | Values below it are removed |
| `max_value` | number | The quantity's own maximum | Values above it are removed |

Both limits are inclusive, and in the unit of the series. A minimum above the maximum fails the step.
