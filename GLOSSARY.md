# Petrica

Petrica turns natural language descriptions of business processes into BPMN models.

## Language

**Process description**:
The original natural language account of a business process supplied by the user.

**Reformulated description**:
A structured account of the business process based on the **Process description**, which the user can review and edit before generation.

**Dependency graph**:
The activities and start and end events of a business process, connected by directed relations that say what can follow each step immediately.

**Branching relation**:
The relationship between two immediate successors of the same step in a **Dependency graph**. It says whether they can run in parallel or are exclusive alternatives.

**BPMN model**:
A representation of a business process in BPMN 2.0. It is the output of text-to-BPMN generation and the input to a future BPMN-to-CPN conversion.

**Partial diagram**:
A diagram the user can inspect after generation fails, showing as much of the process as could be drawn. It may contain missing or invalid elements.
