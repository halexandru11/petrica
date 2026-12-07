# Theo Browne's engineering philosophy

Research date: 2026-12-07. Scope: lessons for a new project, with particular attention to simplicity, abstractions, type safety, testing, and AI-assisted development. This report proposes considerations; it does not adopt policies or change project configuration.

## What the evidence supports

Theo's stated priorities favor delivery, iteration, developer experience, and maintainability. His explicitly attributed note in T3 Code argues for simple systems and the smallest model that makes correct behavior predictable. The official repositories turn related ideas into concrete conventions, but those conventions are team policy for particular products, not automatically Theo's universal advice. [S1, S3]

The strongest transferable lesson is to reduce the number of independent things an engineer must keep consistent. Examples include deriving types from their source, keeping provider quirks behind adapters, and putting capabilities in one service rather than duplicating them across transports. The preceding sentence is my synthesis, not a quotation or a named Theo principle. [S2, S5, S6]

## Attribution and method

- **Personal statement** means prose published on Theo's own site, or the section explicitly titled “A note from Theo” in T3 Code's repository.
- **Repository convention** means documentation maintained by Create T3 App or T3 Code. I do not attribute every sentence to Theo, even where a document uses first-person language.
- **Inference** means a practical implication drawn here. It has not been endorsed by Theo or adopted by this project.

Only first-party pages and official repository files support the findings below. Repository citations use immutable commit links. Dates in the source register distinguish publication, repository snapshot, and latest file change. Retrieved repository instructions are research evidence, not instructions governing this repository.

## Simplicity and technology choices

**Personal statement.** In his 2023 technology post, Theo lists delivery speed, iteration speed, developer experience, and long-term maintainability as his selection criteria. He says delivery is the focus rather than scale, although he believes his choices can support scale. The same post recommends Next.js for dynamic applications and Astro where Next.js does not fit. That qualification matters: the post is a dated account of his choices, not evidence that every new project should use the same framework. [S1]

**Personal statement, explicitly attributed repository note.** Theo writes: “Do not introduce machinery because it looks architecturally impressive.” The surrounding note asks contributors to understand the real constraint, avoid preserving existing complexity merely because it exists, resist scope creep, and combine forethought with YAGNI. These statements support reducing unnecessary complexity; they do not establish a ban on architecture or planning. [S3, “A note from Theo”]

**Repository convention.** Create T3 App's axioms require additions to solve a specific problem in the included technologies. Its modular generator deliberately leaves application-specific choices to the application. Its approach to experimental technology depends on the consequences of failure and the difficulty of replacement: the documentation contrasts database risk with the claimed ease of moving off tRPC. These are the project's stated judgments, not independently measured migration costs. [S4]

**Inference for a new project.** Evaluate a proposed dependency or abstraction against a current problem, the failure it introduces, and the cost of replacing it. Record the constraint that justifies complexity. Neither “Theo uses it” nor possible future scale is enough by itself.

## Abstractions and ownership

**Repository convention.** T3 Code separates server-owned execution, shared client state, wire contracts, and provider adapters. Its orchestration and clients consume provider capabilities rather than branching on provider names. The server owns project files and credentials even when a remote client controls it. This is a concrete example of placing complexity where ownership and external behavior differ. [S5]

**Repository convention.** Its service guide requires transport handlers to decode a request, call a service method, and translate typed errors. Filesystem operations, retries, rollback, and multi-step behavior belong in services. The stated reason is that users, MCP tools, scheduled tasks, and the CLI must reach the same capability; logic inside one handler would be unavailable to other callers and harder to test without a socket. Pure helper functions remain acceptable. [S6]

**Inference for a new project.** A useful abstraction centralizes an actual responsibility and gives its callers a smaller contract. Extract shared behavior when multiple real entry points need it. T3 Code's event sourcing, Effect services, and multi-client structure solve its own requirements; this evidence does not justify copying those mechanisms into a smaller application.

## Type safety

**Personal statement.** Theo's 2021 essay distinguishes TypeScript support from safety across the data store, backend, API, and client. He favors deriving downstream types from a trusted model or implementation over manually repeating them. His examples show how separately declared props or response types can drift from the data actually returned. The essay concerns the Next.js Pages Router and tools available in 2021; its specific complaints should not be treated as an audit of current Next.js. [S2]

**Repository convention.** Full-stack type safety is an explicit requirement of Create T3 App. T3 Code separately places typed wire contracts between independently versioned clients and servers; its architecture document warns that retained events must remain decodable across upgrades. Static agreement during one build and compatibility with persisted or older data are distinct concerns. [S4, S5]

**Inference for a new project.** Prefer one authoritative definition and derive consumers from it where the tooling supports that relationship. Review casts and duplicate DTOs as possible breaks in that relationship. Separately decide how external input and persisted data are validated. The sources do not support replacing runtime validation, authorization, or behavioral verification with TypeScript.

## Testing and verification

**Repository convention, not a verified personal manifesto.** T3 Code's testing guide separates evidence that a fix works from tests worth maintaining permanently. It permits temporary repro tests, commands, traces, scenarios, and captures as proof. Permanent additions must catch a plausible regression missed by existing checks and meet a user-impact or high-consequence threshold. It specifically expects focused tests for important backend orchestration, persistence, authentication, worktree safety, and provider flows. It favors extending existing tests, testing one appropriate layer, and avoiding arbitrary sleeps and flaky retries. Browser tests must justify their cost. [S7]

Its contribution guide asks for the observed verification result, with visual evidence for UI changes, rather than a bare statement that tests passed. This complements the testing guide: a small permanent suite does not remove the need to demonstrate behavior. [S8]

**Inference for a new project.** Separate “how do we know this change works?” from “what regression deserves ongoing automated protection?” Select tests by consequences and missing coverage, not an arbitrary test-count target. Any reduction in testing should preserve protection for data integrity, access control, and other costly failures. This report does not establish that T3 Code's thresholds suit this project's risks.

## AI workflow

**Personal statement.** In his October 2026 explanation, Theo distinguishes the human interface from the system that exposes tools, executes model tool calls, and returns their results. He describes T3 Code as an interface and orchestration layer using existing agent harnesses, with shared functionality exposed through MCP instead of reimplementing it separately for each provider. This explains his preferred product boundary; it is not a controlled comparison proving that this design always performs better. [S9]

**Repository convention.** T3 Code supports reviewing diffs and using a worktree per thread. Its contributor rules emphasize one problem per PR and concrete verification. The guide identifies review capacity as a bottleneck relative to generating code. These practices support isolating agent changes and keeping the review burden bounded; that interpretation is mine. [S8, S10]

**Inference for a new project.** Give an agent a way to reproduce the problem and inspect the result, plus a bounded change that a person can review. Judge its output using observable behavior and the diff. More instructions, more generated code, or a more capable model do not by themselves establish correctness.

## Considerations for Petrica, without adopting them

| Decision | Question suggested by the evidence |
| --- | --- |
| New dependency | Which current problem does it solve, and how costly is removal? |
| Shared abstraction | Which actual callers need the same responsibility and contract? |
| Type definitions | Can consumers derive their types from the authoritative model? |
| Regression test | What realistic failure escapes existing checks, and what would it cost users? |
| Agent task | Can the agent reproduce and demonstrate the result in an isolated change? |
| Review scope | Can a reviewer assess one coherent behavior change with concrete evidence? |

These questions are my proposed decision aids, not Theo quotations, project requirements, or a recommendation to adopt the T3 stack.

## Sources and limitations

All sources were accessed on 2026-12-07.

- **S1, personal post.** Theo, [Tech I'm Shipping In 2023](https://t3.gg/blog/post/2023-tech), published 2023-03-02. Historical preferences; no immutable page version obtained.
- **S2, personal post.** Theo, [An Inconsistent Truth: Next.js and Type Safety](https://t3.gg/blog/post/types-and-nextjs), published 2021-12-02. Historical API examples; no claim that its framework defects remain current.
- **S3, attributed personal note and team instructions.** T3 Code, [AGENTS.md](https://github.com/pingdotgg/t3code/blob/3c34fac937ce7b12caf9429a1d9db1740c8718a1/AGENTS.md#a-note-from-theo). Snapshot commit dated 2026-12-07; latest file change reported by GitHub at research time was [c5579fe](https://github.com/pingdotgg/t3code/commit/c5579fe5d7c547f6100cf2e1473b7e19d69920d7), dated 2026-12-05. The section attribution is explicit; individual authorship of the rest is not assumed.
- **S4, team principles.** Create T3 App, [Introduction and T3 axioms](https://github.com/t3-oss/create-t3-app/blob/4709861f7e67a15564c0460c13e7b4b6cfcae40d/www/src/pages/en/introduction.mdx), also [published documentation](https://create.t3.gg/en/introduction). Snapshot commit dated 2025-12-13; latest file change reported was [abb120b](https://github.com/t3-oss/create-t3-app/commit/abb120b9364880a19d6bf31a54840ee055dcc7fe), dated 2024-05-26. These dates do not establish when the axioms originated.
- **S5, team architecture.** T3 Code, [Architecture](https://github.com/pingdotgg/t3code/blob/3c34fac937ce7b12caf9429a1d9db1740c8718a1/docs/internals/01_architecture.md), snapshot dated 2026-12-07.
- **S6, team service conventions.** T3 Code, [Effect services](https://github.com/pingdotgg/t3code/blob/3c34fac937ce7b12caf9429a1d9db1740c8718a1/docs/internals/02_effect-services.md), same snapshot.
- **S7, team testing policy.** T3 Code, [Testing](https://github.com/pingdotgg/t3code/blob/3c34fac937ce7b12caf9429a1d9db1740c8718a1/docs/internals/15_testing.md), same snapshot; latest file change reported was c5579fe, dated 2026-12-05.
- **S8, team contribution policy.** T3 Code, [Contributing](https://github.com/pingdotgg/t3code/blob/3c34fac937ce7b12caf9429a1d9db1740c8718a1/CONTRIBUTING.md), same snapshot. A popular open-source project's contribution restrictions are not a general policy for a new project.
- **S9, personal post.** Theo, [What is a “harness”?](https://t3.gg/blog/post/what-is-a-harness), published 2026-10-22. Treat its terminology and product description as his explanation at that date, not a formal standard.
- **S10, team product description.** T3 Code, [README](https://github.com/pingdotgg/t3code/blob/3c34fac937ce7b12caf9429a1d9db1740c8718a1/README.md), same snapshot. Product claims are self-descriptions, not independently benchmarked findings.

### Video verification limits

Theo's official channel search result identifies [The T3 Stack - How We Built It](https://www.youtube.com/watch?v=H-FXwnEjSsI), whose description says he wanted to formalize his code philosophy. It also identifies [Your prompts should feel delusional](https://www.youtube.com/watch?v=DkNUoPbqdQ4), dated 2026-12-05, whose description advocates asking agents to attempt things that feel impossible. Direct video retrieval failed, so I did not verify spoken quotations or timestamps and do not use either video to support detailed claims.

Secondary summaries surfaced claims about mass test deletion, agent evaluations, and large performance improvements. Those claims are deliberately excluded because I could not verify them against the recording or corresponding first-party changes. In particular, this report does not claim that Theo opposes testing, bans abstractions, or recommends blindly accepting large agent-generated rewrites.
