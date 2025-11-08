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

import asyncio

import nova
from nova.actions import jnt, ptp, lin, wait
from nova.cell import virtual_controller
from nova.core.nova import Nova
from nova.program import ProgramPreconditions
from nova.types import MotionSettings, Pose
from wandelbots_api_client import models as wbmodels



async def start():
    """Main robot control function."""
    async with Nova() as nova:
        cell = nova.cell()
        controller = await cell.controller("mythos")

        async with controller[0] as motion_group:
            home_joints = await motion_group.joints()
            tcp_names = await motion_group.tcp_names()
            tcp = tcp_names[0]

            # Get current TCP pose and create target poses
            current_pose = await motion_group.tcp_pose(tcp)
            pick_pose = current_pose @ Pose((0, 0, 289, 0, 0, 0))

            # Define movement sequence
            actions = [
                jnt(home_joints),  # Move to home position
                lin(pick_pose),
            ]

            # Set motion velocity for all actions
            for action in actions:
                action.settings = MotionSettings(tcp_velocity_limit=50)

            # Plan the movements (shows in 3D viewer or creates an rrd file)
            joint_trajectory = await motion_group.plan(actions, tcp)

            # OPTIONAL: Execute the planned movements
            # You can comment out the lines below to only see the plan in Rerun
            print("Executing planned movements...")
            await motion_group.execute(joint_trajectory, tcp, actions=actions)
            print("Movement execution completed!")

            await controller.write("tool_out[0]", False)
            await controller.write("tool_out[1]", True)
            await asyncio.sleep(1.0)

            # Get current TCP pose and create target poses
            current_pose = await motion_group.tcp_pose(tcp)
            pick_pose = current_pose @ Pose((0, 0, -289, 0, 0, 0))

            # Define movement sequence
            actions = [
                jnt(home_joints),  # Move to home position
                lin(pick_pose),
            ]

            # Set motion velocity for all actions
            for action in actions:
                action.settings = MotionSettings(tcp_velocity_limit=50)

            # Plan the movements (shows in 3D viewer or creates an rrd file)
            joint_trajectory = await motion_group.plan(actions, tcp)

            # OPTIONAL: Execute the planned movements
            # You can comment out the lines below to only see the plan in Rerun
            print("Executing planned movements...")
            await motion_group.execute(joint_trajectory, tcp, actions=actions)
            print("Movement execution completed!")

            await controller.write("tool_out[1]", False)
            await controller.write("tool_out[0]", True)
            await asyncio.sleep(1.0)





if __name__ == "__main__":
    asyncio.run(start())
