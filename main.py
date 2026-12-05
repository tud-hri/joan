import argparse
import sys
from pathlib import Path

from PyQt5 import QtWidgets

from core import HQManager
from modules.joanmodules import JOANModules

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Start JOAN.')
    parser.add_argument('--experiment', metavar='FILE', type=Path, help='Load the saved experiment and apply its base settings.')
    options, qt_arguments = parser.parse_known_args()
    if options.experiment is not None and not options.experiment.is_file():
        parser.error('experiment file does not exist: {}'.format(options.experiment))

    APP = QtWidgets.QApplication([sys.argv[0], *qt_arguments])

    JOANHQACTION = HQManager()

    # adding modules (instantiates them too)
    # JOANHQACTION.add_module(JOANModules.TEMPLATE, time_step_in_ms=100)
    JOANHQACTION.add_module(JOANModules.HARDWARE_MANAGER, time_step_in_ms=10)
    JOANHQACTION.add_module(JOANModules.CARLA_INTERFACE, time_step_in_ms=10)
    JOANHQACTION.add_module(JOANModules.DATA_PLOTTER, time_step_in_ms=10)
    # JOANHQACTION.add_module(JOANModules.HAPTIC_CONTROLLER_MANAGER, time_step_in_ms=10)
    # JOANHQACTION.add_module(JOANModules.CONTROLLER_PLOTTER, time_step_in_ms=500)
    JOANHQACTION.add_module(JOANModules.NPC_CONTROLLER_MANAGER, time_step_in_ms=10)
    JOANHQACTION.add_module(JOANModules.DATA_RECORDER, time_step_in_ms=10)
    experiment_manager = JOANHQACTION.add_module(JOANModules.EXPERIMENT_MANAGER, time_step_in_ms=500)

    if options.experiment is not None:
        try:
            experiment_manager.load_experiment(options.experiment, apply_base_settings=True)
        except (OSError, KeyError, TypeError, ValueError) as error:
            parser.error('cannot load experiment {}: {}'.format(options.experiment, error))

    APP.exec_()
