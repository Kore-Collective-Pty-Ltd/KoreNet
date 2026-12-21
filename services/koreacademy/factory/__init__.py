"""Kore Academy Curriculum Factory.

Reusable pipeline that turns the discovered KoreNet estate into governed
learning material: module registry, schools/levels/certifications, generated
courses + lessons + labs, question bank, exam engine, coverage relation and
credential verification.  See :mod:`factory.pipeline`.
"""

from .pipeline import DATA_FILES, run_pipeline  # noqa: F401

__all__ = ["DATA_FILES", "run_pipeline"]
