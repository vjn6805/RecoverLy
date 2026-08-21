# Architectural Decisions

## 1. Mock Mode by Default
**Date**: 2025-08-20
**Decision**: AI_MODE defaults to "mock" in .env.example
**Rationale**: Allows full system demonstration without API costs. Live mode can be enabled by setting AI_MODE=live and providing ANTHROPIC_API_KEY.

## 2. SQLite for Development
**Date**: 2025-08-20
**Decision**: Use SQLite as default database
**Rationale**: Zero-configuration for hackathon demo. Schema designed for PostgreSQL migration (using standard SQLAlchemy types).

## 3. Ground Truth in Synthetic Data
**Date**: 2025-08-20
**Decision**: Include hidden ground truth fields in Case model (ground_truth_diagnosis, ground_truth_outcome, etc.)
**Rationale**: Enables honest accuracy measurement. Ground truth is NEVER exposed to agents - only used for evaluation.

## 4. Deterministic Simulation with Seeded Randomness
**Date**: 2025-08-20
**Decision**: Outcome simulation uses deterministic randomness based on case_id + action + seed
**Rationale**: Reproducible demos and tests. Same inputs always produce same simulation results.

## 5. Event Sourcing for Audit Trail
**Date**: 2025-08-20
**Decision**: Every significant action creates an immutable Event record
**Rationale**: Complete traceability for compliance and debugging. Events are append-only - never updated or deleted.

## 6. Policy Engine is Pure Code (No AI)
**Date**: 2025-08-20
**Decision**: Policy mapping, stopping rules, and limits are deterministic Python code
**Rationale**: Safety-critical rules must be predictable and auditable. AI only used for diagnosis and verification.

## 7. Three Specialist Agents
**Date**: 2025-08-20
**Decision**: Bank/Network, Customer Behavior, UX/Funnel agents with different prompts
**Rationale**: Different evidence sources require different reasoning perspectives. Mirrors real-world specialist review.

## 8. Controller Convergence Logic
**Date**: 2025-08-20
**Decision**: 3/3 agreement = AGREED, 2/3 = PARTIAL_AGREEMENT, 1/1/1 = DISAGREED
**Rationale**: Clear thresholds for automatic vs. human review. Disagreement is a valid outcome, not an error.

## 9. Quorum for High-Risk Actions
**Date**: 2025-08-20
**Decision**: 2-of-3 verifiers must approve risky actions (configurable)
**Rationale**: No single AI can authorize risky actions. Inspired by distributed systems consensus.

## 10. Saga State Machine
**Date**: 2025-08-20
**Decision**: Explicit states with valid transitions, compensation support
**Rationale**: Prevents undefined states. Compensation handles partial failures gracefully.

## 11. Correlation IDs for Tracing
**Date**: 2025-08-20
**Decision**: All logs and events include correlation_id
**Rationale**: End-to-end traceability across batch runs, cases, and API calls.

## 12. Pydantic v2 for Validation
**Date**: 2025-08-20
**Decision**: Use Pydantic v2 for all request/response schemas
**Rationale**: Fast validation, automatic OpenAPI docs, type safety.

## 13. No LangGraph/CrewAI
**Date**: 2025-08-20
**Decision**: Custom lightweight orchestration instead of agent frameworks
**Rationale**: Full control, transparency for judges, simpler debugging, fewer dependencies.