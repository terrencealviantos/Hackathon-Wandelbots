# Visual Studio Code (Beta)

This VS Code environment is ready for industrial robot programming using the Wandelbots Nova Python SDK. All dependencies are installed and configured.

## Getting Started

1. Open [`start_here.py`](../workspace/start_here.py)
2. Run the code to connect to the local Nova instance
3. View robot movements in the integrated 3D viewer

_No credentials needed - this environment connects directly to the local Nova instance._

If you need another robot than the included run `uv run download-models` to download all available robot models.

## What's Available

- Wandelbots Nova Python SDK
- Rerun 3D visualization
- Robot models for ABB, FANUC, KUKA, Universal Robots
- Python language server with autocomplete

## About Nova

Wandelbots Nova provides a unified API for controlling different robot brands. You can:

- Control ABB, FANUC, KUKA, and Universal Robots with the same code
- Plan collision-free paths automatically
- Visualize robot movements before execution
- Coordinate multiple robots in shared workspaces

## Requirements

This environment runs on an IPC with Nova installed locally. No additional setup required.

## Connecting to Nova

The environment automatically connects to the local Nova instance:

```python
from nova import Nova

async def main():
    async with Nova() as nova:  # Connects to local instance
        cell = nova.cell()
        # your robot code here
```

## Code Examples

### Creating a Virtual Robot

```python
from nova import Nova
from nova import api

async def setup_robot():
    async with Nova() as nova:
        cell = nova.cell()

        controller = await cell.ensure_virtual_robot_controller(
            "ur10",
            api.models.VirtualControllerTypes.UNIVERSALROBOTS_MINUS_UR10E,
            api.models.Manufacturer.UNIVERSALROBOTS,
        )

        return controller
```

### Moving the Robot

```python
from nova.actions import joint_ptp, cartesian_ptp
from nova.types import Pose

async def move_robot():
    # ... setup code ...

    async with controller[0] as motion_group:
        tcp = "Flange"

        # Get current position
        home_joints = await motion_group.joints()
        current_pose = await motion_group.tcp_pose(tcp)

        # Define movements
        actions = [
            joint_ptp(home_joints),                                    # Return to home
            cartesian_ptp(current_pose @ Pose((100, 0, 0, 0, 0, 0))), # Move 100mm in X
            joint_ptp(home_joints)                                     # Return to home
        ]

        # Execute
        trajectory = await motion_group.plan(actions, tcp)
        await motion_group.execute(trajectory)
```

### Collision-Free Planning

```python
from nova.actions import collision_free
from nova.types import Pose, MotionSettings
from math import pi

# Move to a target while avoiding obstacles
actions = [
    collision_free(
        target=Pose((-500, -400, 200, pi, 0, 0)),
        collision_scene=collision_scene,
        settings=MotionSettings(tcp_velocity_limit=30)
    )
]

trajectory = await motion_group.plan(actions, tcp)
```

## 3D Visualization

View robot movements in real-time:

```python
from nova_rerun_bridge import NovaRerunBridge
import rerun as rr

async def visualize_robot():
    async with Nova() as nova:
        bridge = NovaRerunBridge(nova)
        await bridge.setup_blueprint()

        # ... robot setup and movement code ...

        # Log the planned trajectory
        await bridge.log_trajectory(trajectory, tcp, motion_group)

        # Add custom 3D elements
        rr.log("world/target", rr.Points3D([target_position]))
```

The Rerun viewer will open automatically showing your robot and planned paths.

## Advanced Usage

### Custom Tool Center Points

Define a custom tool offset:

```python
tcp_config = {
    "id": "vacuum_gripper",
    "readable_name": "Vacuum Gripper",
    "position": {"x": 0, "y": 0, "z": 100},  # 100mm offset in Z
    "rotation": {"angles": [0, 0, 0], "type": "EULER_ANGLES_EXTRINSIC_XYZ"}
}

# Add to robot
await nova._api_client.virtual_robot_setup_api.add_virtual_robot_tcp(
    cell.cell_id, controller.controller_id, 0, tcp_config_obj
)
```

### Digital I/O Control

Control external devices:

```python
from nova.actions import io_write, joint_ptp

actions = [
    joint_ptp(home_joints),
    io_write(key="digital_out[0]", value=True),   # Turn on gripper
    cartesian_ptp(pick_pose),
    io_write(key="digital_out[0]", value=False),  # Turn off gripper
]
```

### Wandelscript

Alternative syntax for robot programming:

```python
robot = get_controller("controller")[0]
tcp("Flange")
home = read(robot, "pose")

velocity(200)  # Set speed to 200 mm/s

for i in range(3):
    move_via_ptp_to(home)
    move_via_line_to((50, 20, 30, 0, 0, 0) @ home)
    move_via_ptp_to(home)
```

## Common Issues

**Connection problems:**

- Verify the local Nova service is running
- Check that the IPC network configuration is correct
- Restart the Nova service if needed

**Performance:**

- The container is optimized for robot programming workloads
- Large scenes with many robots may take longer to load

**VS Code:**

- Reload window if autocomplete stops working: `Ctrl+Shift+P` → "Developer: Reload Window"

## Documentation

- [Official Nova Documentation](https://docs.wandelbots.io/)
- [Python API Reference](https://wandelbotsgmbh.github.io/wandelbots-nova/)
- [GitHub Repository](https://github.com/wandelbotsgmbh/wandelbots-nova)

## Next Steps

1. Open [`start_here.py`](../start_here.py) and run it
2. Run the examples to learn the basics
3. Use the 3D viewer to understand robot movements
4. Build your own automation programs
