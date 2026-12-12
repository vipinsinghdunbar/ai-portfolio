"""``aigate`` command line: policy lint, check and eval.

Exit codes: 0 pass (including advisory failures), 1 blocking failure, 2 usage or input error,
3 no evaluator registered for the use case yet (``aigate eval`` only).
"""

from __future__ import annotations

import os
from importlib.metadata import entry_points
from pathlib import Path
from typing import Annotated

import typer
from portfolio_core.errors import ValidationFailed

from portfolio_evidence.models import Outcome
from portfolio_evidence.policy import evaluate, load_bundle, load_policy
from portfolio_evidence.report import decision_markdown

NO_EVALUATOR = 3

app = typer.Typer(
    help="AI release gate: evaluate results against policy as code.", no_args_is_help=True
)
policy_app = typer.Typer(help="Policy file commands.", no_args_is_help=True)
app.add_typer(policy_app, name="policy")


@policy_app.command("lint")
def policy_lint(files: Annotated[list[Path], typer.Argument(help="Policy YAML files")]) -> None:
    """Validate policy files against the schema."""
    bad = 0
    for f in files:
        try:
            p = load_policy(f)
            typer.echo(f"ok   {f} ({p.use_case_id} v{p.version}, {len(p.rules)} rules)")
        except ValidationFailed as exc:
            bad += 1
            typer.echo(f"FAIL {exc.detail}", err=True)
    raise typer.Exit(2 if bad else 0)


@app.command()
def check(
    use_case: Annotated[str, typer.Option("--use-case", help="Use case ID")],
    policy: Annotated[Path, typer.Option(help="Policy YAML")],
    results: Annotated[Path, typer.Option(help="Results bundle or its directory")] = Path(
        "eval-out"
    ),
    previous: Annotated[Path | None, typer.Option(help="Bundle of the last release")] = None,
    comment_pr: Annotated[
        bool, typer.Option("--comment-pr", help="Write the summary to the CI job summary")
    ] = False,
) -> None:
    """Evaluate a results bundle against a policy and exit non-zero on a blocking failure."""
    try:
        pol = load_policy(policy)
        if pol.use_case_id != use_case:
            raise ValidationFailed(f"policy is for {pol.use_case_id!r}, not {use_case!r}")
        decision = evaluate(pol, load_bundle(results), load_bundle(previous) if previous else None)
    except ValidationFailed as exc:
        typer.echo(f"aigate: {exc.detail}", err=True)
        raise typer.Exit(2) from exc
    md = decision_markdown(decision)
    typer.echo(md)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if comment_pr and summary:
        with Path(summary).open("a", encoding="utf-8") as fh:
            fh.write(md)
    raise typer.Exit(1 if decision.outcome is Outcome.FAIL else 0)


@app.command("eval")
def run_eval(
    use_case: Annotated[str, typer.Option("--use-case", help="Use case ID")],
    split: Annotated[str, typer.Option(help="dev or test (heldout needs the release process)")],
    out: Annotated[Path, typer.Option(help="Output directory")] = Path("eval-out"),
) -> None:
    """Run the evaluator a product registered for ``use_case`` (entry point group
    ``aigate.evaluators``) and write its results bundle to ``out``."""
    if split == "heldout":
        typer.echo("aigate: held-out evaluation is not available from the CLI", err=True)
        raise typer.Exit(2)
    found = [ep for ep in entry_points(group="aigate.evaluators") if ep.name == use_case]
    if not found:
        typer.echo(f"aigate: no evaluator registered for {use_case!r} yet", err=True)
        raise typer.Exit(NO_EVALUATOR)
    evaluator = found[0].load()
    evaluator(split=split, out=out)
    typer.echo(f"wrote {out / 'bundle.json'}")


def main() -> None:
    """Console-script entry point."""
    app()
