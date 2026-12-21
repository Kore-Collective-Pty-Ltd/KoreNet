"""Parallel-worker content packs for module whitepaper authoring.

Each `w<NN>.py` file contributes bespoke content for ~4 module slugs under
the 20-way partition in `../workers_partition.md`. The files are discovered
and merged by `expand.py` at import time so that independent worker branches
can land into one integration PR without colliding on dict keys.
"""
