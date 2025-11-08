"""
This example shows how to use the Python SDK to control a virtual KUKA KR16 R2010 robot.

This demonstrates:
- Setting up a virtual robot controller
- Connecting to the robot
- Planning and executing basic movements
- Using joint and point-to-point motion types

Key robotics concepts:
- Motion groups: Controllable robot parts (usually the arm)
- TCP (Tool Center Point): The point you control on the robot
- Joint movement (jnt): Move by specifying joint angles in radians
- Point-to-point movement (ptp): Move to a specific position/orientation (x,y,z, rotation angle in radians)
- Pose: Position (x,y,z) and orientation (rx,ry,rz) in 3D space
"""

import directions3
import nova
import asyncio
from nova import api
from nova.actions import cartesian_ptp, circular, joint_ptp, linear
from nova.cell import virtual_controller
from nova.core.nova import Nova
from nova.events import Cycle
from nova.program import ProgramPreconditions
from nova.types import MotionSettings, Pose


# Configure the robot program
@nova.program(
    id="start_here",  # Unique identifier of the program. If not provided, the function name will be used.
    name="Start Here",  # Readable name of the program
    # viewer=nova.viewers.Rerun(),  # add this line for a 3D visualization
    preconditions=ProgramPreconditions(
        controllers=[
            virtual_controller(
                name="mythos",
                manufacturer=api.models.Manufacturer.UNIVERSALROBOTS,
                type=api.models.VirtualControllerTypes.UNIVERSALROBOTS_MINUS_UR10E,
            )
        ],
        cleanup_controllers=False,
    ),
)

async def start():
    """Main robot control function."""
    async with Nova() as nova:
        cell = nova.cell()
        controller = await cell.controller("mythos")

        slow = MotionSettings(tcp_velocity_limit=50)

        async with controller[0] as motion_group:
            home_joints = await motion_group.joints()
            tcp_names = await motion_group.tcp_names()
            tcp = tcp_names[0]

            # Get current TCP pose and create target poses
            current_pose = await motion_group.tcp_pose(tcp)
            # Define the target pose based on the current pose with an offset of 100 mm on the x-axis
            target_pose_left = current_pose @ Pose((200, 0, 0, 0, 0, 0))
            target_pose_right = current_pose @ Pose((-200, 0, 0, 0, 0, 0))
            target_pose_up = current_pose @ Pose((0, 0, -200, 0, 0, 0))
            target_pose_down = current_pose @ Pose((0, 0, 100, 0, 0, 0))

            offset = 200

            # Actions define the sequence of movements and other actions to be executed by the robot
            actions_left = [
                joint_ptp(home_joints, settings=slow),  # Move to home position slowly
                cartesian_ptp(target_pose_left),  # Move to target pose
                joint_ptp(home_joints),
            ]

            actions_right = [
                joint_ptp(home_joints, settings=slow),  # Move to home position slowly
                cartesian_ptp(target_pose_right),  # Move to target pose
                joint_ptp(home_joints),
            ]

            actions_up = [
                joint_ptp(home_joints, settings=slow),  # Move to home position slowly
                cartesian_ptp(target_pose_up),  # Move to target pose
                joint_ptp(home_joints),
            ]

            actions_down = [
                joint_ptp(home_joints, settings=slow),  # Move to home position slowly
                cartesian_ptp(target_pose_down),  # Move to target pose
                joint_ptp(home_joints),
            ]

            # actions = [
            #     joint_ptp(home_joints, settings=slow),  # Move to home position slowly
            #     cartesian_ptp(target_pose),  # Move to target pose
            #     joint_ptp(home_joints),  # Return to home
            #     cartesian_ptp(
            #         target_pose @ [offset, 0, 0, 0, 0, 0]
            #     ),  # Move 200mm in target pose's local x-axis
            #     joint_ptp(home_joints),
            #     linear(
            #         target_pose @ (offset, offset, 0, 0, 0, 0)
            #     ),  # Move 200mm in local x and y axes
            #     joint_ptp(home_joints, settings=slow),
            #     cartesian_ptp(target_pose @ Pose((0, offset, 0, 0, 0, 0))),
            #     joint_ptp(home_joints),
            #     circular(
            #         target_pose @ Pose((0, 200, 0, 0, 0, 0)),
            #         intermediate=target_pose @ Pose((200, 0, 0, 0, 0, 0)),
            #     ),
            #     joint_ptp(home_joints),
            # ]

            # Plan the movements (shows in 3D viewer or creates an rrd file)
            joint_trajectory_left = await motion_group.plan(actions_left, tcp)
            joint_trajectory_right = await motion_group.plan(actions_right, tcp)
            joint_trajectory_up = await motion_group.plan(actions_up, tcp)
            joint_trajectory_down = await motion_group.plan(actions_down, tcp)


            # OPTIONAL: Execute the planned movements
            # You can comment out the lines below to only see the plan in Rerun
            print("Executing planned movements...")

            while True:
                swipe = directions3.get_swipe()
                hand_code = directions3.get_hand_state()
                if hand_code == 5:
                    await controller.write("tool_out[0]", False)
                    await controller.write("tool_out[1]", True)
                    
                if hand_code == 4:
                    await controller.write("tool_out[1]", False)
                    await controller.write("tool_out[0]", True)
                if swipe == 0:  # Right swipe
                    print("Right swipe detected - moving right")
                    await motion_group.execute(joint_trajectory_right, tcp, actions=actions_right)
                    
                elif swipe == 1:  # Left swipe
                    print("Left swipe detected - moving left")
                    await motion_group.execute(joint_trajectory_left, tcp, actions=actions_left)

                elif swipe == 2:  # Up swipe
                    print("Up swipe detected - moving up")
                    await motion_group.execute(joint_trajectory_up, tcp, actions=actions_up)

                elif swipe == 3:  # Down swipe
                    print("Down swipe detected - moving down")
                    await motion_group.execute(joint_trajectory_down, tcp, actions=actions_down)
               

            # # Finish the cycle
            # print("Movement execution completed!")


if __name__ == "__main__":
    asyncio.run(start())
    directions3.cleanup()


