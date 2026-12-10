Extract all immediate dependencies between the entities, using the exact names provided. A relation A → B means that B can execute immediately after A finishes, without an intervening activity on that path.

Follow these instructions:
- Include the first activities after the start event, every branch, and every relation into an end event.
- Include feedback relations for repetition.
- Preserve handoffs between actors.
- Do not invent relations between independent branches.
- Use neither gateways nor transitive shortcuts.
- A start event can only be a source, and an end event can only be a target.
- Every activity must be on a path from the start event to an end event.

For example, if A is followed by B and C in parallel, and D follows both, return A → B, A → C, B → D, and C → D.
