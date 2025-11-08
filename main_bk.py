import asyncio
from asyncio import sleep
from typing import List

from nova.actions import ptp
from nova.core.exceptions import PlanTrajectoryFailed
from nova.core.nova import Nova
from nova.types import Pose, MotionSettings

# --- LED / I/O names ---------------------------------------------------------
start_button_name = "digital_in[0]"
stop_button_name = "digital_in[1]"

green_led = "digital_out[0]"
red_led = "digital_out[1]"
available_output = "digital_out[3]"

# If this output is set on the teachpendant, the main program loop will break.
# This is checked only when the system is in the stop state.
stop_completely_name = "digital_out[2]"


class RobotPoses:
    def __init__(self):
        self.hold = Pose(314.5, -436.9, 245.8, 0.0274, 3.1117, 0.0085)
        self.pickup = Pose(314.5, -438.7, 64.2, 0.0271, 3.1113, 0.0074) #(310.6, -436.7, 64.2, 0.0269, 3.1113, 0.0074)
        self.pickup_safe_bottom = Pose(314.4, -436.5, 97.3, 0.0269, 3.1116, 0.0082)
        self.pickup_safe_right = Pose(365.1, -436.5, 97.4, 0.0272, 3.1116, 0.0082)
        self.transport_start = Pose(365, -436.5, 294.4, 0.0273, 3.1117, 0.0082)
        self.transport_end = Pose(-352.5, -158.3, 383.6, 0.1203, 3.1215, 0.0313)  # changed
        self.dropoff_safe = Pose(-274.4, -136.5, 197.6, -0.0193, 3.1271, -0.0134)  # changed
        # self.dropoff = Pose(-190, -368.6, 77.8, 2.2479, 2.1589, -0.0267) #Drop from a small distance
        self.dropoff = Pose(-331.5, -135.9, 54.5, -0.019, 3.1262, 0.0188)  # changed

        self.new_horn_pickup_safe = Pose(-69.6, -692.7, 238.5, 2.2485, 2.16, -0.0267)
        self.new_horn_pickup = Pose(-71.9, -691.9, 36.3, 2.2486, 2.1598, -0.0275)
        self.new_horn_dropoff = Pose(273.8, -438.4, 72, 0.027, 3.1117, 0.0081)
        self.new_horn_dropoff_offset = Pose(273.8, -438.4, 92, 0.027, 3.1117, 0.0081)

        self.plate_pickup_safe = Pose(184.8, -682.1, 243, 0.0272, 3.1101, 0.009)
        self.plate_pickup = Pose(184.7, -706.1, 0.3, 0.0274, 3.1143, 0.0081)
        self.plate_dropoff = Pose(310.9, -438.4, 71.8, 0.0278, 3.1147, 0.0012)

        self.return_plate_pickup = Pose(310.9, -438.4, 64.7, 0.0279, 3.1147, 0.0014)
        self.return_new_horn_pickup = Pose(273.8, -438.4, 60, 0.0271, 3.1118, 0.0081)

        self.return_pickup = Pose(-316.5, -136, 37.5, -0.0191, 3.1263, 0.0186)
        self.return_drop = Pose(298.9, -438.7, 98.5, 0.0273, 3.1028, -0.0323)


class StopLatch:
    """
    Level-latched stop:
      - When the button reads True, latch stop and stay latched.
      - While stopped, higher-level code should not start new motions.
      - resume_stop() clears the latch when you're ready.
    """

    def __init__(self, controller, pin: str = "digital_in[1]"):
        self.controller = controller
        self.pin = pin
        self.event = asyncio.Event()  # latched flag

    def resume_stop(self):
        self.event.clear()


class RobotController:
    def __init__(
        self, motion_group, controller, tcp: str, stop: StopLatch, velocity_limit: int = 75
    ):
        self.motion_group = motion_group
        self.controller = controller
        self.tcp = tcp
        self.velocity_limit = velocity_limit
        self.poses = RobotPoses()
        self.stop = stop
        # You can change this if your "initial state" should be different:
        self.initial_pose = self.poses.hold

    async def read_io(self, io_name):
        N = 1
        value = None
        for i in range(N):
            try:
                value = await self.controller.read(io_name)
            except Exception as e:
                print("Failed to read io - {i}/{N}. Exception:", e)

            # await asyncio.sleep(1)

        if value is None:
            print("Reading io failed after {N} times. Returning False.")
            value = False
        return value

    # ---------- Low-level helpers ----------
    async def _execute_action(self, action, check_stop: bool = True) -> None:
        """Plan & execute a single action, optionally checking the stop input around it."""
        if check_stop and await self.read_io(self.stop.pin):
            self.stop.event.set()
            return

        action.settings = MotionSettings(tcp_velocity_limit=self.velocity_limit)
        traj = await self.motion_group.plan([action], self.tcp)

        if check_stop and await self.read_io(self.stop.pin):
            self.stop.event.set()
            return

        await self.motion_group.execute(traj, self.tcp, actions=[action])

    async def _return_to_initial_state(self) -> None:
        """Best-effort return to initial pose without honoring stop (so we can retreat)."""
        try:
            print("Returning to initial state (hold).")
            await self._execute_action(ptp(self.initial_pose), check_stop=False)
        except Exception as e:
            print(f"Failed to return to initial state: {e!r}")

    async def _indicate_stop_leds(self) -> None:
        """LEDs: red solid, green off on stop."""
        try:
            await self.controller.write(green_led, False)
            await asyncio.sleep(0.05)
            await self.controller.write(red_led, True)
        except Exception:
            pass

    # ---------- Toggle the Avalability I/O state between on and off. ----------
    async def set_available_on(self) -> None:
        try:
            await self.controller.write(available_output, True)
            print("I/O set to ON")
        except Exception:
            pass

    async def set_available_off(self) -> None:
        try:
            await self.controller.write(available_output, False)
            print("I/O set to OFF")
        except Exception:
            pass

    # ---------- Public motion API ----------
    async def move(self, poses: List[Pose]) -> None:
        """
        Execute a sequence of PTP moves. Stop button is sampled before and after each
        trajectory. If pressed:
          - Latch stop
          - Finish the current action (already done)
          - Return to initial pose
          - Update LEDs (red on, green off)
          - Exit back to caller
        """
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

    async def check_gripper(self) -> bool:
        gripper_state = await self.controller.read("tool_in[1]")
        if not gripper_state:
            await self.open_gripper()
            raise RuntimeError("Failed to grip new horn")
        return True

    # ---------- High-level routines ----------
    async def remove_finished_horn(self) -> None:
        await self.move([self.poses.hold, self.poses.pickup])
        await self.close_gripper()
        await self.check_gripper()
        await self.move(
            [
                self.poses.pickup_safe_bottom,
                self.poses.pickup_safe_right,
                self.poses.transport_start,
                self.poses.transport_end,
                self.poses.dropoff_safe,
                self.poses.dropoff,
            ]
        )
        await self.open_gripper()
        await self.set_available_off()
        await self.move([self.poses.transport_end])

    async def pickup_new_horn(self):  # Tell G1 the box is in use
        await self.move([self.poses.new_horn_pickup_safe, self.poses.new_horn_pickup])
        await self.close_gripper()
        await self.check_gripper()
        await self.move(
            [
                self.poses.new_horn_pickup_safe,
                self.poses.hold,
                self.poses.pickup_safe_right,
                self.poses.pickup_safe_bottom,
                self.poses.new_horn_dropoff,
            ]
        )
        await self.open_gripper()
        await self.set_available_on()
        await self.move(
            [self.poses.new_horn_dropoff_offset, self.poses.pickup_safe_bottom, self.poses.hold]
        )

    async def pickup_plate(self):
        await self.move([self.poses.plate_pickup_safe, self.poses.plate_pickup])
        await self.close_gripper()
        await self.check_gripper()
        await self.move(
            [
                self.poses.plate_pickup_safe,
                self.poses.hold,
                self.poses.pickup_safe_right,
                self.poses.pickup_safe_bottom,
                self.poses.plate_dropoff,
            ]
        )
        await self.open_gripper()
        await self.move([self.poses.pickup_safe_bottom, self.poses.hold])

    async def replace_plate(self):
        await self.move([self.poses.hold, self.poses.return_plate_pickup])
        await self.close_gripper()
        await self.check_gripper()
        await self.move(
            [
                self.poses.pickup_safe_bottom,
                self.poses.pickup_safe_right,
                self.poses.hold,
                self.poses.plate_pickup_safe,
                self.poses.plate_pickup,
            ]
        )
        await self.open_gripper()
        await self.move([self.poses.plate_pickup_safe])

    async def replace_new_horn(self):
        await self.set_available_off()
        await self.move(
            [self.poses.hold, self.poses.new_horn_dropoff, self.poses.return_new_horn_pickup]
        )
        await self.close_gripper()
        await self.check_gripper()
        await self.move(
            [
                self.poses.pickup_safe_bottom,
                self.poses.pickup_safe_right,
                self.poses.hold,
                self.poses.new_horn_pickup_safe,
                self.poses.new_horn_pickup,
            ]
        )
        await self.open_gripper()
        await self.move([self.poses.new_horn_pickup_safe])

    async def replace_finifshed_horn(self):
        await self.move([self.poses.dropoff_safe, self.poses.return_pickup])
        await self.close_gripper()
        await self.check_gripper()
        await self.move(
            [
                self.poses.dropoff_safe,
                self.poses.transport_end,
                self.poses.transport_start,
                self.poses.pickup_safe_right,
                self.poses.pickup_safe_bottom,
                self.poses.return_drop,
            ]
        )
        await self.open_gripper()
        await self.move([self.poses.transport_start])


async def run():
    """
    README !!!

    start button (Green) starts the process cycle - all the motions of picking up and exchanging
    the part constitute a cycle.

    stop button (red) stops the running of the process after the current action ends. Then the
    program returns to initial state (hold) and waits for the next start button signal.

    Stopping the program completely - the back door to do that is to set the stop_completely
    (d-output 2) on the UR teach pendant. This completely exits this python program,
    checked only while waiting for start.

    LED meaning:
    - blinking green: waiting for start button (to start the process cycle)
    - solid green: process cycle running
    - solid red: stop was pressed, will stop after the current action ends (then hold).
    """
    async with Nova() as nova:
        cell = nova.cell()
        controller = await cell.controller("mythos")

        async with controller[0] as motion_group:
            tcp = "EOA_SHZ_043"
            tcp_names = await motion_group.tcp_names()
            if tcp not in tcp_names:
                raise RuntimeError(f"TCP '{tcp}' not found. Available: {tcp_names}")

            # Create stop latch (no background polling needed now)
            stop = StopLatch(controller, pin=stop_button_name)

            robot = RobotController(motion_group, controller, tcp, stop, velocity_limit=70)

            # ===============================================================================
            # The main loop:
            while True:
                print("Beginning of the main program loop.")
                print("Waiting for start button to be pressed...")

                # Blink config (manual timer inside the loop)
                blink_period = 0.5  # seconds per half-toggle
                blink_elapsed = 0.0
                dt = 0.15
                green_state = False

                # LED init: red off, green off
                await asyncio.sleep(0.1)
                await controller.write(red_led, False)
                await asyncio.sleep(0.1)
                await controller.write(green_led, False)
                await asyncio.sleep(0.1)

                # stop_the_loop_severity = 0
                # while not stop_the_loop_severity:
                #     # Blink green at idle
                #     if blink_elapsed >= blink_period:
                #         green_state = not green_state
                #         await controller.write(green_led, green_state)
                #         blink_elapsed = 0.0

                #     # Read buttons
                #     if await controller.read(stop_completely_name):
                #         print("Stop completely input set.")
                #         stop_the_loop_severity = 2
                #     elif await controller.read(start_button_name):
                #         stop_the_loop_severity = 1

                #     await asyncio.sleep(dt)
                #     blink_elapsed += dt

                # if stop_the_loop_severity == 2:
                #     # Stop blinking
                #     await controller.write(green_led, False)
                #     await asyncio.sleep(0.1)
                #     print("Exiting program due to stop completely signal.")
                #     break

                print("Start button skipped, starting the process cycle loop.")
                # solid green while running; red off
                await controller.write(red_led, False)
                await asyncio.sleep(0.05)
                await controller.write(green_led, True)
                await asyncio.sleep(0.05)

                stop.resume_stop()  # clear any latched state from prior runs

                # ------------------------------------------
                # Process cycle while loop
                while True:
                    print("Executing the process cycle.")

                    actions = [
                        #robot.remove_finished_horn,
                        #robot.pickup_new_horn,
                        robot.pickup_plate,
                        robot.replace_plate,
                        #robot.replace_new_horn,  # add OFF in remove finished horn
                        #robot.replace_finifshed_horn,
                    ]

                    for action in actions:
                        await action()
                        if stop.event.is_set():
                            # On stop: LED state is set inside RobotController, we just break
                            break

                    if stop.event.is_set():
                        print("breaking the process cycle loop.")
                        break

                print("Process cycle while loop stopped.")

            # ===============================================================================
            print("Main loop was broken, program will stop.")


if __name__ == "__main__":
    asyncio.run(run())
