## Project scope and engineering principles

This is a university project maintained by one developer with coding agents.
Optimize for completing the required workflow and keeping the code easy for one person to understand and maintain.

- Prefer the smallest clear implementation that fulfills the requirement. Minimize code, dependencies, configuration, and indirection while keeping responsibilities clear and dependencies understandable. Favor readability over clever compression.
- Build for current requirements. Add abstractions, architectural layers, and extension points when they simplify existing behavior or enforce a meaningful boundary. Each addition should solve a concrete problem in this project.
- Implement the happy path for expected inputs. Fail clearly for unsupported cases; add recovery and broader compatibility when a demonstrated requirement needs them.
- Keep one authoritative definition of each fact. Derive types and validation from shared schemas where practical, and compute derived values instead of maintaining duplicate state.
- Give shared behavior one owner. When multiple entry points need the same operation, use one implementation. Start with ordinary functions and introduce more structure when it simplifies actual callers.
- Keep each agent task and change focused on one clear outcome. Separate unrelated cleanup to keep review manageable.
- Verify changed behavior and report the checks run and their results. Add permanent tests for meaningful regressions, especially model transformations, persistence, and data loss.
- Preserve model semantics when simplifying implementations. Support correctness claims and experimental results with reproducible evidence.

## Agent skills

### Issue tracker

Track issues and specs in GitHub Issues for halexandru11/petrica.
See docs/agents/issue-tracker.md.

### Triage labels

Use the five default triage labels.
See docs/agents/triage-labels.md.

### Domain docs

Use one root GLOSSARY.md and docs/adr/.
See docs/agents/domain.md.
