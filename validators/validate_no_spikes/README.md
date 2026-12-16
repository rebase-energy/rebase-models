# ValidateNoSpikes

Removes single values that jump away from both their neighbours, and flags them.

## When to use it

For a wrong value that is physically possible, so that a limit does not catch it: 24 m/s in the middle of a calm
morning. A storm is left alone, because the wind stays up.

It looks at one value at a time, so it does not catch two wrong values in a row.

## Example

```python
import rebase as rb
from models.validate_no_spikes import ValidateNoSpikes

chain = rb.ModelChain([ValidateNoSpikes(max_jump=8)], quantity="wind-speed")
outcomes = chain.run(series)
```

| Time | Before | After | Reason |
| --- | --- | --- | --- |
| 00:00 | 8.1 | 8.1 | |
| 00:10 | 24.0 | *empty* | 24.00 between 8.10 and 8.40 |
| 00:20 | 8.4 | 8.4 | |
| 00:30 | 18.0 | 18.0 | |
| 00:40 | 19.0 | 19.0 | |

The step up to 18 is kept, because the values after it stay there.

## Settings

| Setting | Type | Default | Meaning |
| --- | --- | --- | --- |
| `max_jump` | number | Has to be given | How far a value may be from both its neighbours, in the unit of the series |

The closest values count as neighbours, also across a gap. The series has to be in time order.
