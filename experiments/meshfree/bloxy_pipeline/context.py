"""Per-job execution context.

A JobContext owns everything one pipeline run touches:
  work_dir   /tmp/jobs/<job_id>/ (refs/, ortho/, art/final/meta/, out/ ... exactly the research layout, but per job)
  out_dir    <work_dir>/output/  final deliverables (model.json, model.schem, model.litematic)
  settings   immutable JobSettings
  ledger     per-job cost ledger with a hard cap
  emit       progress callback emit(event: dict)

The pipeline modules resolve every relative path ("art/final/x.json") through `p()`, which joins it onto the work_dir of
the context active in the CURRENT thread / task (contextvars). Nothing calls os.chdir, so any number of jobs can run in
one process; worker threads started inside a job must be launched through `submit()` / `run_in()` so they inherit it."""
from __future__ import annotations

import contextlib
import contextvars
import os
import time
import uuid
from concurrent.futures import Executor, Future
from pathlib import Path
from typing import Any, Callable, Optional

from .config import JobSettings
from .ledger import Ledger

JOB_ROOT = os.environ.get("BLOXY_JOB_ROOT", "/tmp/jobs")
SUBDIRS = ("refs", "ortho", "art/final/meta", "art/final/schematics", "out/v2", "out/combined", "out/cache",
           "out/features", "out/glass", "output")

_current: contextvars.ContextVar[Optional["JobContext"]] = contextvars.ContextVar("bloxy_job", default=None)


class NoActiveJob(RuntimeError):
    pass


class JobContext:
    def __init__(self, job_id: Optional[str] = None, work_dir: Optional[str] = None,
                 settings: Optional[JobSettings] = None, ledger: Optional[Ledger] = None,
                 emit: Optional[Callable[[dict], Any]] = None, subject: str = "input"):
        self.job_id = job_id or uuid.uuid4().hex[:16]
        self.work_dir = Path(work_dir or os.path.join(JOB_ROOT, self.job_id)).resolve()
        self.settings = settings or JobSettings.from_env()
        self.subject = subject
        self.ledger = ledger or Ledger(self.settings.cost_cap_usd, str(self.work_dir / "out" / "ledger.json"))
        self._emit = emit
        self.events: list[dict] = []
        for d in SUBDIRS:
            (self.work_dir / d).mkdir(parents=True, exist_ok=True)

    # ---- paths ----
    @property
    def out_dir(self) -> Path:
        return self.work_dir / "output"

    def path(self, rel: str | os.PathLike) -> str:
        """absolute path inside this job's work_dir; absolute inputs are returned unchanged, escapes are rejected"""
        rel = os.fspath(rel)
        if os.path.isabs(rel):
            return rel
        full = os.path.normpath(os.path.join(self.work_dir, rel))
        if full != str(self.work_dir) and not full.startswith(str(self.work_dir) + os.sep):
            raise ValueError(f"path escapes the job directory: {rel}")
        if rel.endswith("/"):
            full += "/"
        return full

    # ---- progress ----
    def emit(self, stage: str, status: str = "running", **data) -> dict:
        ev = {"job_id": self.job_id, "stage": stage, "status": status, "t": round(time.time(), 3),
              "cost_usd": self.ledger.total_usd, **data}
        self.events.append(ev)
        if self._emit:
            try:
                self._emit(ev)
            except Exception:  # a broken progress sink must never kill the job
                pass
        return ev

    # ---- activation ----
    @contextlib.contextmanager
    def activate(self):
        token = _current.set(self)
        try:
            yield self
        finally:
            _current.reset(token)

    def __repr__(self) -> str:
        return f"JobContext(job_id={self.job_id!r}, work_dir={str(self.work_dir)!r})"


def current() -> JobContext:
    ctx = _current.get()
    if ctx is None:
        raise NoActiveJob("no active JobContext: wrap the call in `with ctx.activate():`")
    return ctx


def settings() -> JobSettings:
    return current().settings


def p(rel: str | os.PathLike) -> str:
    """resolve a research-layout relative path ("art/final/x.json") inside the active job"""
    return current().path(rel)


def run_in(fn: Callable, *args, **kwargs):
    """a callable that runs `fn` in a copy of the caller's context (for threads)"""
    cv = contextvars.copy_context()
    return lambda: cv.run(fn, *args, **kwargs)


def submit(ex: Executor, fn: Callable, *args, **kwargs) -> Future:
    """Executor.submit that carries the active JobContext into the worker thread"""
    cv = contextvars.copy_context()
    return ex.submit(cv.run, fn, *args, **kwargs)


def cmap(ex: Executor, fn: Callable, items):
    """Executor.map with the active JobContext carried into every call"""
    futs = [submit(ex, fn, it) for it in items]
    return [f.result() for f in futs]


class PipelineError(RuntimeError):
    """a stage failed in a way the job should report (replaces the research scripts' SystemExit)"""


def subject_label(n: str) -> str:
    """human words for the subject in prompts: the job's subject_hint, else the subject name"""
    try:
        hint = current().settings.subject_hint
    except NoActiveJob:
        hint = None
    if hint:
        return hint
    return "the main building or object in the photo" if n in ("input", "subject") else n.replace("_", " ")
