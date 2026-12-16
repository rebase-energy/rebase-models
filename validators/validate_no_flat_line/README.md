# ValidateNoFlatLine

Removes the values of a sensor that is stuck, and flags them.

## When to use it

For a measurement that always moves a little, such as wind speed. A stuck sensor gives values that look right
one by one, so a limit does not catch it.

It does not suit a series that is often still for good reasons, such as solar power at night.

## Example

```python
import rebase as rb
from models.validate_no_flat_line import ValidateNoFlatLine

chain = rb.ModelChain([ValidateNoFlatLine(minutes=30)], quantity="wind-speed")
outcomes = chain.run(series)
```

| Time | Before | After | Reason |
| --- | --- | --- | --- |
| 00:00 | 7.1 | 7.1 | |
| 00:10 | 7.4 | 7.4 | |
| 00:20 | 7.4 | *empty* | 7.4 unchanged since 00:10 |
| 00:30 | 7.4 | *empty* | 7.4 unchanged since 00:10 |
| 00:40 | 7.4 | *empty* | 7.4 unchanged since 00:10 |
| 00:50 | 7.9 | 7.9 | |

The first 7.4 is kept: it was measured before the sensor got stuck.

## Settings

| Setting | Type | Default | Meaning |
| --- | --- | --- | --- |
| `minutes` | number | 30 | How long a value may stay exactly the same before it counts as stuck |

The time is from the first of the equal values to the last. The series has to be in time order.
