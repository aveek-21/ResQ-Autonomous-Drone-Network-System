# Compatible Technology Matrix

| Component | Recommended target | Verified in this repository |
|---|---|---|
| Host application | Windows 11 / Python 3.14 | Verified |
| Robotics host | Ubuntu 24.04, ROS 2 Jazzy | Not executable on this Windows host |
| Physics | Gazebo Harmonic | Not installed/executed |
| Flight controller | Compatible PX4 SITL release | Not installed/executed |
| DDS | Micro XRCE-DDS Agent | Not installed/executed |
| PX4 message package | Release-matched `px4_msgs` | Version not selected |

PX4 and Gazebo versions must be selected from a documented compatible release
pair. Message definitions must be verified against that exact release rather
than assumed.
