# ValidateNoGaps

Flags where values are missing. Removes nothing, as there is nothing to remove.

## When to use it

First in a chain, to see what was missing in the data as it came. Later in a chain it also counts the values the
steps before it removed.

## Example

```python
import rebase as rb
from models.validate_no_gaps import ValidateNoGaps

chain = rb.ModelChain([ValidateNoGaps()], quantity="wind-speed")
outcomes = chain.run(series)
```

| Time | Value | Reason |
| --- | --- | --- |
| 00:00 | 8.1 | |
| 00:10 | 8.3 | |
| 00:20 | *not there* | 3 values missing, the last at 00:40 |
| 00:30 | *not there* | |
| 00:40 | *empty* | |
| 00:50 | 8.0 | |
| 01:00 | *empty* | 1 value missing |
| 01:10 | 7.9 | |

There is one flag per gap, at its first missing time.

## Settings

| Setting | Type | Default | Meaning |
| --- | --- | --- | --- |
| `minutes` | number | The most common in the series | The time between two values |

Values are expected at the first timestamp and at every step after it, up to the last one. The series has to be in
time order.
