import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

from modules.experimentmanager.condition import Condition
from modules.experimentmanager.experiment import Experiment
from modules.experimentmanager.experimentmanager_manager import ExperimentManager
from modules.joanmodules import JOANModules


class ConditionActivationTests(unittest.TestCase):
    def test_condition_can_set_values_to_false_and_zero(self):
        module = JOANModules.HAPTIC_CONTROLLER_MANAGER
        base = {'use_custom_spawn_point': True, 'k_y': 0.2, 'gamma': 1, 'agents': {'car': {'set_velocity': True}}}
        changed = {'use_custom_spawn_point': False, 'k_y': 0.0, 'gamma': 0, 'agents': {'car': {'set_velocity': False}}}
        experiment = Experiment([module])
        experiment.base_settings[module] = base
        condition = Condition([module], 'off')
        condition.diff[module] = Condition._get_dict_diff(base, changed, {})
        experiment.all_conditions.append(condition)

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'experiment.json'
            experiment.save_to_file(path)
            loaded = Experiment.load_from_file(path)

        settings = Mock()
        manager = SimpleNamespace(
            current_experiment=loaded,
            singleton_settings=settings,
            signals=SimpleNamespace(all_signals={}),
            _recursively_copy_dict=ExperimentManager._recursively_copy_dict,
        )
        ExperimentManager.activate_selected_condition(manager, loaded.all_conditions[0], 0)

        applied = settings.get_settings.return_value.load_from_dict.call_args[0][0]
        self.assertEqual(applied[str(module)], changed)


if __name__ == '__main__':
    unittest.main()
