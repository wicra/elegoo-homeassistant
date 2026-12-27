"""Tests for the automation blueprints of this repository."""

from __future__ import annotations

from pathlib import Path

import pytest
from homeassistant.components.automation.config import AUTOMATION_BLUEPRINT_SCHEMA
from homeassistant.util.yaml import load_yaml_dict

from custom_components.elegoo_printer.cc2.diagnosis import CC2Stage

# Only this test needs it: hassfest would take an import statement for a
# dependency of the integration
Blueprint = pytest.importorskip("homeassistant.components.blueprint.models").Blueprint

FOLDER = Path(__file__).parents[3] / "blueprints" / "automation" / "elegoo_printer"


@pytest.mark.parametrize("path", sorted(FOLDER.glob("*.yaml")), ids=lambda p: p.stem)
def test_home_assistant_accepts_the_blueprint(path: Path) -> None:
    """Every input that is used is declared, and the other way round."""
    blueprint = Blueprint(
        load_yaml_dict(str(path)),
        expected_domain="automation",
        schema=AUTOMATION_BLUEPRINT_SCHEMA,
    )

    assert blueprint.validate() is None


def test_steps_that_can_drag_on_exist() -> None:
    """A renamed step would never be reported."""
    text = (FOLDER / "elegoo_cc2_needs_you.yaml").read_text("utf-8")
    steps = text.split("trigger.to_state.state in [", 1)[1].split("]", 1)[0]
    names = {step.strip().strip("'") for step in steps.split(",")}

    assert len(names) > 10
    assert names <= {stage.value for stage in CC2Stage}
