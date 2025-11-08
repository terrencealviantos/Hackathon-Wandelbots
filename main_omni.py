import asyncio
from asyncio import sleep
from typing import List

from nova.actions import ptp
from nova.core.exceptions import PlanTrajectoryFailed
from nova.core.nova import Nova
from nova.types import Pose, MotionSettings

# --- LED / I/O names ---------------------------------------------------------
available_output = "tool_out[3]"


class RobotPoses:
    def __init__(self):
        self.hold = Pose(314.5, -436.9, 245.8, 0.0274, 3.1117, 0.0085)
        self.pickup = Pose(282.1, -435.6, 75.4, 0.0271, 3.1113, 0.0074) #(314.5, -438.7, 64.2, 0.0271, 3.1113, 0.0074)
        self.pickup_safe_bottom = Pose(314.4, -436.5, 97.3, 0.0269, 3.1116, 0.0082)
        self.pickup_safe_right = Pose(365.1, -436.5, 97.4, 0.0272, 3.1116, 0.0082)
        self.transport_start = Pose(365, -436.5, 294.4, 0.0273, 3.1117, 0.0082)
        self.transport_end = Pose(-352.5, -158.3, 383.6, 0.1203, 3.1215, 0.0313)
        self.dropoff_safe = Pose(-114.2, 435.1, 227.1, 2.2786, 2.1303, -0.0028)
        self.dropoff = Pose(-42.5, 650.9, -178.3, 2.2786, 2.13, -0.0031) #(-220.9, 411.5, -204.2, 2.2786, 2.13, -0.0031)

        self.new_horn_pickup_safe = Pose(-69.6, -692.7, 238.5, 2.2485, 2.16, -0.0267)
        self.new_horn_pickup = Pose(-71.9, -691.9, 36.3, 2.2486, 2.1598, -0.0275)
        self.new_horn_dropoff = Pose(273.8, -438.4, 72, 0.027, 3.1117, 0.0081)
        self.new_horn_dropoff_offset = Pose(273.8, -438.4, 92, 0.027, 3.1117, 0.0081)

        self.plate_pickup_safe = Pose(184.8, -682.1, 243, 0.0272, 3.1101, 0.009)
        self.plate_pickup = Pose(184.7, -706.1, 0.3, 0.0274, 3.1143, 0.0081)
        self.plate_dropoff = Pose(310.9, -438.4, 71.8, 0.0278, 3.1147, 0.0012)

        self.return_plate_pickup = Pose(310.9, -438.4, 64.7, 0.0279, 3.1147, 0.0014)
        self.return_new_horn_pickup = Pose(273.8, -438.4, 60, 0.0271, 3.1118, 0.0081)

        self.return_pickup = Pose(-220.6, 408, -207.1, 2.1716, 2.2331, 0.0051)
        self.return_drop = Pose(298.9, -438.7, 98.5, 0.0273, 3.1028, -0.0323)


class RobotController:
    def __init__(self, motion_group, controller, tcp: str, velocity_limit: int = 75):
        self.motion_group = motion_group
        self.controller = controller
        self.tcp = tcp
        self.velocity_limit = velocity_limit
        self.poses = RobotPoses()
        self.initial_pose = self.poses.hold

    async def read_io(self, io_name):
        try:
            return await self.controller.read(io_name)
        except Exception as e:
            print(f"Failed to read IO '{io_name}': {e}")
            return False

    async def _execute_action(self, action) -> None:
        action.settings = MotionSettings(tcp_velocity_limit=self.velocity_limit)
        traj = await self.motion_group.plan([action], self.tcp)
        await self.motion_group.execute(traj, self.tcp, actions=[action])

    async def _return_to_initial_state(self) -> None:
        try:
            print("Returning to initial state (hold).")
            await self._execute_action(ptp(self.initial_pose))
        except Exception as e:
            print(f"Failed to return to initial state: {e!r}")

    async def set_available_on(self) -> None:
        try:
            await self.controller.write(available_output, True)
            print("I/O set to ON")
        except Exception as e:
            print(f"Failed to set I/O ON: {e}")

    async def set_available_off(self) -> None:
        try:
            await self.controller.write(available_output, False)
            print("I/O set to OFF")
        except Exception as e:
            print(f"Failed to set I/O OFF: {e}")

    async def move(self, poses: List[Pose]) -> None:
        actions = [ptp(pose) for pose in poses]
        try:
            for action in actions:
                action.settings = MotionSettings(tcp_velocity_limit=self.velocity_limit)
            trajectory = await self.motion_group.plan(actions, self.tcp)
            await self.motion_group.execute(trajectory, self.tcp, actions=actions)
        except PlanTrajectoryFailed as e:
            raise e

    # ---------- Gripper API ----------
    async def open_gripper(self) -> None:
        await self._set_gripper(False)

    async def close_gripper(self) -> None:
        await self._set_gripper(True)

    async def _set_gripper(self, state: bool) -> None:
        if not state:
            await self.controller.write("tool_out[0]", True)
        await self.controller.write("tool_out[1]", state)
        await sleep(1)
        await self.controller.write("tool_out[0]", False)

    # ---------- High-level routines ----------
    async def remove_finished_horn(self) -> None:
        await self.move([self.poses.hold, self.poses.pickup])
        await self.close_gripper()
        await self.move([
            self.poses.pickup_safe_bottom,
            self.poses.pickup_safe_right,
            self.poses.transport_start,
            self.poses.transport_end,
            self.poses.dropoff_safe,
            self.poses.dropoff,
        ])
        await self.open_gripper()
        await self.set_available_off()
        await self.move([self.poses.transport_end])

    async def pickup_new_horn(self):
        await self.move([self.poses.new_horn_pickup_safe, self.poses.new_horn_pickup])
        await self.close_gripper()
        await self.move([
            self.poses.new_horn_pickup_safe,
            self.poses.hold,
            self.poses.pickup_safe_right,
            self.poses.pickup_safe_bottom,
            self.poses.new_horn_dropoff,
        ])
        await self.open_gripper()
        await self.set_available_on()
        await self.move([
            self.poses.new_horn_dropoff_offset,
            self.poses.pickup_safe_bottom,
            self.poses.hold,
        ])

    async def pickup_plate(self):
        await self.move([self.poses.plate_pickup_safe, self.poses.plate_pickup])
        await self.close_gripper()
        await self.move([
            self.poses.plate_pickup_safe,
            self.poses.hold,
            self.poses.pickup_safe_right,
            self.poses.pickup_safe_bottom,
            self.poses.plate_dropoff,
        ])
        await self.open_gripper()
        await self.move([self.poses.pickup_safe_bottom, self.poses.hold])

    async def replace_plate(self):
        await self.move([self.poses.hold, self.poses.return_plate_pickup])
        await self.close_gripper()
        await self.move([
            self.poses.pickup_safe_bottom,
            self.poses.pickup_safe_right,
            self.poses.hold,
            self.poses.plate_pickup_safe,
            self.poses.plate_pickup,
        ])
        await self.open_gripper()
        await self.move([self.poses.plate_pickup_safe])

    async def replace_new_horn(self):
        await self.set_available_off()
        await self.move([
            self.poses.hold,
            self.poses.new_horn_dropoff,
            self.poses.return_new_horn_pickup,
        ])
        await self.close_gripper()
        await self.move([
            self.poses.pickup_safe_bottom,
            self.poses.pickup_safe_right,
            self.poses.hold,
            self.poses.new_horn_pickup_safe,
            self.poses.new_horn_pickup,
        ])
        await self.open_gripper()
        await self.move([self.poses.new_horn_pickup_safe])

    async def replace_finished_horn(self):
        await self.move([self.poses.dropoff_safe, self.poses.return_pickup])
        await self.close_gripper()
        await self.move([
            self.poses.dropoff_safe,
            self.poses.transport_end,
            self.poses.transport_start,
            self.poses.pickup_safe_right,
            self.poses.pickup_safe_bottom,
            self.poses.return_drop,
        ])
        await self.open_gripper()
        await self.move([self.poses.transport_start])


async def run():
    async with Nova() as nova:
        cell = nova.cell()
        controller = await cell.controller("mythos-clone")

        async with controller[0] as motion_group:
            tcp = "EOA_SHZ_043"
            tcp_names = await motion_group.tcp_names()
            if tcp not in tcp_names:
                raise RuntimeError(f"TCP '{tcp}' not found. Available: {tcp_names}")

            robot = RobotController(motion_group, controller, tcp, velocity_limit=70)

            while True:
                print("Beginning of the main program loop.")
                actions = [
                    robot.remove_finished_horn,
                    #robot.pickup_new_horn,
                    #robot.pickup_plate,
                    #robot.replace_plate,
                    #robot.replace_new_horn,
                    robot.replace_finished_horn,
                ]
                for action in actions:
                    await action()


if __name__ == "__main__":
    asyncio.run(run())
