import tempfile
import time
import unittest
from pathlib import Path

from core.module_process import ProcessEvents
from core.news import News
from core.statesenum import State
from modules.carlainterface.carlainterface_sharedvariables import CarlaInterfaceSharedVariables, VehicleSharedVariables
from modules.joanmodules import JOANModules
from modules.npccontrollermanager.npccontrollermanager_process import NPCControllerManagerProcess
from modules.npccontrollermanager.npccontrollermanager_settings import NPCControllerManagerSettings
from modules.npccontrollermanager.npccontrollermanager_sharedvariables import (
    NPCControllerManagerSharedVariables, NPCControllerSharedVariables,
)
from modules.npccontrollermanager.npccontrollertypes import NPCControllerTypes


class PurePursuitTest(unittest.TestCase):
    def wait_for(self, condition, message):
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline:
            if condition():
                return
            time.sleep(0.01)
        self.fail(message)

    def test_worker_stops_after_running_out_of_lookahead_points(self):
        with tempfile.TemporaryDirectory() as directory:
            trajectory = Path(directory) / 'short.csv'
            trajectory.write_text('1,1,2,0,0,0,0,2,-1\n2,6,2,0,0,0,0,2,-1\n3,11,2,0,0,0,0,2,-1\n4,21,2,0,0,0,0,2,-1\n')
            module = JOANModules.NPC_CONTROLLER_MANAGER
            settings = NPCControllerManagerSettings()
            key, controller_settings = settings.add_new_controller(NPCControllerTypes.PURE_PURSUIT)
            controller_settings.vehicle_id = 'NPC Vehicle_1'
            controller_settings.reference_trajectory_name = str(trajectory)
            controller_settings.use_dynamic_look_ahead_distance = False
            controller_settings.static_look_ahead_distance = 8
            controller_settings.kp = 0.25
            controller_settings.kd = 0

            controller = NPCControllerSharedVariables()
            manager = NPCControllerManagerSharedVariables()
            manager.controllers[key] = controller
            vehicle = VehicleSharedVariables()
            vehicle.max_steering_angle = 1
            vehicle.velocities_in_vehicle_frame = (1, 0, 0)
            vehicle.rear_axle_position = (13, 2, 0)  # The last waypoint is on the lookahead circle.
            carla = CarlaInterfaceSharedVariables()
            carla.agents[controller_settings.vehicle_id] = vehicle
            carla.time = 10_000_000
            news = News()
            news.write_news(module, manager)
            news.write_news(JOANModules.CARLA_INTERFACE, carla)

            events = ProcessEvents()
            worker = NPCControllerManagerProcess(module, time_step_in_ms=10, news=news, settings=settings, events=events,
                                                 settings_singleton=None, pipe_comm=None)
            worker.start()
            try:
                self.assertTrue(events.process_is_ready.wait(5), 'The worker did not initialize.')
                self.assertFalse(events.exception.is_set())
                manager.state = State.RUNNING.value
                events.start.set()
                self.wait_for(lambda: controller.desired_velocity == 2, 'The worker did not follow the trajectory.')
                self.assertAlmostEqual(controller.throttle, 0.25)
                self.assertEqual(controller.brake, 0)

                vehicle.rear_axle_position = (18, 2, 0)
                carla.time = 20_000_000
                self.wait_for(lambda: controller.brake == 1, 'The worker did not brake at the end of the trajectory.')
                self.assertEqual(controller.throttle, 0)
                self.assertEqual(controller.steering_angle, 0)
                self.assertEqual(controller.desired_velocity, 0)

                # Check that the worker keeps running while the NPC brakes.
                vehicle.rear_axle_position = (31, 2, 0)
                carla.time = 30_000_000
                last_tick = manager.time
                self.wait_for(lambda: manager.time - last_tick > 10_000_000, 'The worker stalled after braking.')
                self.assertEqual(controller.brake, 1)

                manager.state = State.STOPPED.value
                worker.join(timeout=3)
                self.assertFalse(worker.is_alive(), 'The worker ignored the stop request.')
                self.assertEqual(worker.exitcode, 0)
            finally:
                if worker.is_alive():
                    worker.terminate()
                    worker.join(timeout=3)
                worker.close()
