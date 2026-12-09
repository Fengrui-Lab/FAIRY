"""New actions must not disappear behind the same-timestamp no-op guard."""
from fairy.scenarios.registry import get_scenario_class
from fairy.physics import ManagementAction, ManagementActionType, TreatmentApplication, TreatmentType


def farm_at_start():
    scenario = get_scenario_class('scenario_full_season_hb_staggered_wetjune_canopy_disease')()
    scenario.setup()
    farm = next(a for a in scenario.apps if a.__class__.__name__ == 'FarmWorldApp')
    farm.advance_physics_time(scenario.start_time)
    return farm, scenario.start_time


def test_two_treatments_at_same_tick_are_each_consumed():
    farm, now = farm_at_start()
    physics = farm.physics
    for ridge in (0, 1):
        physics.queue_treatment(ridge, TreatmentApplication(treatment_type=TreatmentType.INSECTICIDE))
        physics.queue_management_action(ridge, ManagementAction(action_type=ManagementActionType.INSECTICIDE, amount=1.0))
        result = farm.advance_physics_time(now)
        assert result['status'] == 'advanced'
        assert result['day_ticks_run'] == 0
        assert not physics.pending_treatments_by_ridge
        assert not physics.pending_management_actions_by_ridge
    # No new write: a repeated read must remain idempotent.
    assert farm.advance_physics_time(now)['status'] == 'noop'
    assert physics.last_physics_sim_time == now


def test_backwards_clock_does_not_consume_pending_write():
    farm, now = farm_at_start()
    farm.physics.queue_treatment(0, TreatmentApplication(treatment_type=TreatmentType.INSECTICIDE))
    assert farm.advance_physics_time(now - 1)['status'] == 'noop'
    assert 0 in farm.physics.pending_treatments_by_ridge
    assert farm.physics.last_physics_sim_time == now
