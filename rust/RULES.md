# Port rules

1. Record original behavior before modifying a unit. Keep source hash and fixture evidence.
2. A behavior-preserving port must not silently fix or remove a feature. Record any proposed difference; require approval before accepting it.
3. No fake gate report or pass count: recording original responses is not a Rust pass. Do not replace missing native behavior with a success stub.
4. Preserve cancellation, permissions, confirmation, pointer takeover and exact target checks. Use fake providers and synthetic test data for recordings; no real actions in test harnesses.
5. Never put real keys, screenshots, or audio from a user's desktop in fixtures. Local endpoints remain loopback-only and credential-free.
6. Keep the original runnable until independent verification permits switching each boundary. Do not declare a desktop lift on pure-function evidence.
7. Treat source inventory and JSONL recording as evidence of scope, not proof of completeness. Record new held-out seeds and investigate failures.
