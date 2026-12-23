# Task Allocation

`GreedyTaskAllocator` produces deterministic allocations by sorting missions
by priority and drone identifiers. Its cost combines distance, battery risk,
priority compatibility, and operational risk. The allocator checks fleet
availability, battery threshold, duplicate assignment, and safety evaluation.
