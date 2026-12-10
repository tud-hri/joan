import io
import runpy
import sys
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from PyQt5 import QtCore, QtWidgets

import core
from core.settings import Settings
from modules.datarecorder.datarecorder_settings import DataRecorderSettings
from modules.experimentmanager.experiment import Experiment
from modules.experimentmanager.experimentmanager_manager import ExperimentManager
from modules.joanmodules import JOANModules


MAIN_SCRIPT = Path(__file__).resolve().parents[1] / 'main.py'


class StartupExperimentTest(unittest.TestCase):
    def test_main_applies_a_saved_experiment_before_the_event_loop(self):
        module = JOANModules.DATA_RECORDER
        settings = DataRecorderSettings()
        central_settings = Settings()
        central_settings.update_settings(module, settings)

        # Use the real experiment loader with lightweight startup dependencies.
        experiment_manager = ExperimentManager.__new__(ExperimentManager)
        QtCore.QObject.__init__(experiment_manager)
        experiment_manager.current_experiment = None
        experiment_manager.active_condition = None
        experiment_manager.singleton_settings = central_settings
        experiment_manager.signals = SimpleNamespace(all_signals={module: Mock()})
        experiment_manager.module_dialog = Mock()
        headquarters = Mock()
        headquarters.add_module.return_value = experiment_manager

        experiment = Experiment([module])
        recording_path = 'configured output.csv'
        experiment.base_settings[module] = {'path_to_save_file': recording_path}
        app = Mock()
        app.exec_.side_effect = lambda: self.assertEqual(settings.path_to_save_file, recording_path)

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'saved experiment.json'
            experiment.save_to_file(path)
            with patch.object(sys, 'argv', ['main.py', '--experiment', str(path), '-platform', 'offscreen']), \
                    patch.object(core, 'HQManager', return_value=headquarters), \
                    patch.object(QtWidgets, 'QApplication', return_value=app) as application:
                runpy.run_path(str(MAIN_SCRIPT), run_name='__main__')

        application.assert_called_once_with([str(MAIN_SCRIPT), '-platform', 'offscreen'])
        self.assertEqual(experiment_manager.current_experiment.base_settings, experiment.base_settings)
        self.assertIsNone(experiment_manager.active_condition)
        experiment_manager.signals.all_signals[module].emit.assert_called_once()

    def test_main_without_experiment_retains_default_launch(self):
        headquarters = Mock()
        app = Mock()
        with patch.object(sys, 'argv', ['main.py']), patch.object(core, 'HQManager', return_value=headquarters), \
                patch.object(QtWidgets, 'QApplication', return_value=app):
            runpy.run_path(str(MAIN_SCRIPT), run_name='__main__')

        headquarters.add_module.return_value.load_experiment.assert_not_called()
        app.exec_.assert_called_once()

    def test_main_rejects_a_missing_experiment_before_starting_qt(self):
        with tempfile.TemporaryDirectory() as directory:
            missing = Path(directory) / 'missing.json'
            stderr = io.StringIO()
            with patch.object(sys, 'argv', ['main.py', '--experiment', str(missing)]), \
                    patch.object(QtWidgets, 'QApplication') as application, redirect_stderr(stderr):
                with self.assertRaises(SystemExit) as error:
                    runpy.run_path(str(MAIN_SCRIPT), run_name='__main__')

        self.assertEqual(error.exception.code, 2)
        self.assertIn('experiment file does not exist', stderr.getvalue())
        application.assert_not_called()
