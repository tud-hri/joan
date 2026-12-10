import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import Mock, patch

from PyQt5.QtWidgets import QApplication


class VehicleConditionTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
        cls.application = QApplication.instance() or QApplication([])

    def test_vehicle_dialog_edits_are_saved_after_reloading_a_condition(self):
        # The dialogs and experiment code work without a running CARLA server.
        carla_importer = ModuleType('tools.carlaimporter')
        carla_importer.carla = ModuleType('carla')
        with patch.dict(sys.modules, {'tools.carlaimporter': carla_importer}):
            self._check_experiment_round_trip()

    def _check_experiment_round_trip(self):
        from core.settings import Settings
        from modules.carlainterface.carlainterface_agenttypes import AgentTypes
        from modules.carlainterface.carlainterface_dialog import CarlaInterfaceDialog
        from modules.carlainterface.carlainterface_settings import CarlaInterfaceSettings
        from modules.experimentmanager.condition import Condition
        from modules.experimentmanager.experiment import Experiment
        from modules.experimentmanager.experimentmanager_manager import ExperimentManager
        from modules.joanmodules import JOANModules

        module = JOANModules.CARLA_INTERFACE
        settings = CarlaInterfaceSettings()
        central_settings = Settings()
        central_settings.update_settings(module, settings)
        central_settings.update_settings(JOANModules.HARDWARE_MANAGER, SimpleNamespace(inputs={}))
        central_settings.update_settings(JOANModules.HAPTIC_CONTROLLER_MANAGER, SimpleNamespace(haptic_controllers={}))
        central_settings.update_settings(JOANModules.NPC_CONTROLLER_MANAGER, SimpleNamespace(controllers={}))
        identifiers = [settings.add_agent(agent_type).identifier for agent_type in AgentTypes]
        for identifier in identifiers:
            settings.agents[identifier].selected_spawnpoint = 'None'

        carla_manager = SimpleNamespace(
            module_settings=settings,
            central_settings=central_settings,
            vehicle_tags=['hapticslab.audi', 'test.sedan', 'test.van'],
            spawn_points=[],
            use_state_machine_and_process=False,
        )
        dialog = CarlaInterfaceDialog(carla_manager)
        self.addCleanup(dialog.close)
        dialog.update_dialog()

        experiment = Experiment([module])
        experiment.set_from_current_settings(central_settings)
        first = Condition.set_from_current_settings('Base condition', experiment, central_settings)
        experiment.all_conditions.append(first)

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'experiment.json'
            experiment.save_to_file(path)
            loaded = Experiment.load_from_file(path)
            changed = Mock()
            changed.emit.side_effect = dialog.update_dialog
            experiment_manager = SimpleNamespace(
                current_experiment=loaded,
                singleton_settings=central_settings,
                signals=SimpleNamespace(all_signals={module: changed}),
                _recursively_copy_dict=ExperimentManager._recursively_copy_dict,
            )
            self.assertTrue(ExperimentManager.activate_selected_condition(
                experiment_manager, loaded.all_conditions[0], 0
            ))

            for identifier, car_type in zip(identifiers, ['test.sedan', 'test.van']):
                vehicle_dialog = dialog._agent_dialogs_dict[identifier]
                vehicle_dialog.combo_car_type.setCurrentText(car_type)
                vehicle_dialog.update_parameters()

            edited = Condition.set_from_current_settings('Changed cars', loaded, central_settings)
            loaded.all_conditions.append(edited)
            loaded.save_to_file(path)
            data = json.loads(path.read_text(encoding='utf-8'))
            experiment_manager.current_experiment = Experiment.load_from_file(path)

        expected_selections = dict(zip(identifiers, ['test.sedan', 'test.van']))
        saved_car_settings = data['conditions']['Changed cars'][str(module)]['agents']
        for identifier, car_type in expected_selections.items():
            with self.subTest(agent=identifier):
                self.assertEqual(saved_car_settings[identifier].get('selected_car'), car_type)

        reopened = experiment_manager.current_experiment.all_conditions[1]
        self.assertTrue(ExperimentManager.activate_selected_condition(experiment_manager, reopened, 1))
        for identifier, car_type in expected_selections.items():
            with self.subTest(reopened_agent=identifier):
                vehicle_dialog = dialog._agent_dialogs_dict[identifier]
                vehicle_dialog.show()
                self.assertEqual(vehicle_dialog.combo_car_type.currentText(), car_type)
                vehicle_dialog.close()
