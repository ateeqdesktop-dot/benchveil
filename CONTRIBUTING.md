# Contributing

Benchveil values small contracts, deterministic behavior, and explicit limitations. Before opening a pull request, add or update a focused fixture, run `PYTHONPATH=src python -m pytest`, and update the relevant documentation. New fields in the bundle format require a schema note and a compatibility test.

Please keep the core dependency-light and offline by default. Integrations belong behind optional adapters. A pull request should explain its privacy impact and failure behavior.
