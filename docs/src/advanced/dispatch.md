# Custom Dispatch Algorithms

DTUMOS supports pluggable dispatch algorithms.

## Built-in Algorithms

### in_order (FIFO)

Simple first-in-first-out matching.

```bash
dtumos run --dispatch in_order
```

- **Pros**: Fast, simple
- **Cons**: Not optimal

### ortools (MIP)

Mixed Integer Programming optimization using Google OR-Tools.

```bash
dtumos run --dispatch ortools
```

- **Pros**: Optimal matching
- **Cons**: Slower for large fleets

## Custom Implementation

(Documentation coming soon)

```python
from dtumos.core.base import BaseDispatcher

class MyDispatcher(BaseDispatcher):
    def dispatch(self, passengers, vehicles, cost_matrix):
        # Your custom logic here
        pass
```
