# authz-demo

A deliberately tiny document service used as a Counterproof fixture target.

It exposes `DocumentStore.write(user, doc_id, content)` guarded by an
authorization decision, and declares its security properties in
`.counterproof/invariants.yaml`.

This repository is test machinery. It is not a real service.
