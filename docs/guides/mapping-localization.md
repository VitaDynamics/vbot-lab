# Mapping and localization

<p align="center">English | <a href="mapping-localization.zh-CN.md">中文</a></p>

For Python/C++ read-only examples, see the [slam Recipe](../../recipes/slam/README.md), including Bazel builds, offline previews, and explicit device reads.

Use the device's Aorta CLI to check odometry or try the built-in indoor mapping and
localization reference workflow. This guide covers the current `foot_quadruped` EDU / DEV
interface set. Confirm the installed
[software scope](../compatibility.md) and live interfaces before proceeding.
This CLI workflow does not require Python SDK installation.

Understand these boundaries before use:

- **Reference example:** the current built-in spatial intelligence workflow, including
  mapping, localization and navigation, is provided as a reference example.
- **Map compatibility:** suitability depends on sensor configuration and calibration,
  coordinate conventions, and the map representation required by the algorithms. This
  version does not provide a unified map model and adaptation contract across different
  sensor and algorithm combinations.
- **Self-collected maps:** maps you collect yourself or generate with other tools are
  likely to need adaptation; otherwise built-in map loading, localization or navigation
  may fail.
- **Validation:** maps produced by this workflow also need validation in the intended
  environment. Displaying or saving a map does not establish its suitability for localization
  or navigation.

How mapping, localization and navigation fit together:

- **Mapping and localization:** they must use compatible map data; a localization map
  supports pose estimation.
- **Independent navigation:** a navigation map can use a different format to describe
  obstacles, traversability and planning costs, but its coordinate relationship to the
  localization map must be known and maintained.

Choose the scope you want to reuse:

| Development path | Reuse from the robot | Developer responsibilities |
| --- | --- | --- |
| Explore the built-in reference workflow | Mapping, localization and the relevant built-in navigation operations | Validate sensor/map compatibility and each operation's readiness and completion conditions |
| Keep built-in mapping/localization; develop navigation | The matching mapping/localization workflow, its map assets and pose/status outputs | Navigation-map adaptation and frame alignment, obstacle processing, planning, path following, motion-interface integration and failure recovery |
| Reuse odometry; develop the rest | Odometry and required sensor outputs | A compatible mapping/localization/navigation solution, including map storage/loading, frame relationships and failure recovery |

Development recommendations:

- **Start from odometry:** for EDU development, consider reusing odometry and building your
  own solution around it.
- **Focus on navigation:** if built-in mapping/localization already meets your needs,
  concentrate on navigation while retaining the robot's low-level motion control.

Independent navigation is an application responsibility boundary; it does not require an
off-robot computer. The steps below describe the built-in SLAM workflow; application
integration is covered in step 8, and the scope of map asset management in step 9.

## 1. Connect and prepare

1. Complete [public-key SSH login](../robots/quadruped-common/connection.md), then load the
   [vbot shell environment](../getting-started/device-environment.md). Run all commands below
   in that device shell, not in the development container.
2. Keep the robot stationary for initial checks. Ensure the LiDAR and IMU are unobstructed
   and working. Camera and GNSS streams are not prerequisites for this indoor walkthrough.
3. Before changing modes, confirm no other application is mapping, localizing, or navigating.
   A mode change affects the shared SLAM session. Choose a new map name to avoid overwriting
   a map you need; use only letters, digits, underscores, and hyphens, for example
   `edu_lab_1f`. Use the same chosen name throughout the commands below.
4. Mapping requires supervised movement through a safe area. Use the normal controller,
   keep the stopping control available, and stop motion if pose updates become stale or
   tracking is lost. These instructions do not authorize autonomous movement.

## 2. Check the required interfaces

The following native interfaces are included in the EDU / DEV interface set. Discovery alone
does not prove that a producer is running or that the data is usable.

| Data / operation | Aorta CLI route | Primitive and message type | Use |
| --- | --- | --- | --- |
| SLAM state | `/slam/status` | pub/sub; `aorta.topic.slam.SlamStatus` | Mode, odometry/localization/map state, selected map, keyframe count; relocalization identity `(reloc_instance_id, reloc_generation)`, where generation 0 means no active relocalization |
| Odometry and dynamic poses | `/odometry` | pub/sub; `aorta.topic.navigation.Odometry` | Pose, velocity, covariance, timestamps, and composite body/head poses |
| Map preview | `/slam/grid_map/compressed` | pub/sub; `foxglove.CompressedImage` | Compressed grid image for a mapping UI |
| Static coordinate transforms | `/slam/static_transforms` | pub/sub; `aorta.topic.slam.TransformArray` | Frame relationships and sensor extrinsics |
| Change mode / save map / relocalize | `/slam/set_slam_mode` | service; `aorta.services.slam.SetSlamModeRequest` / `aorta.services.slam.SetSlamModeResponse` | Control the SLAM workflow |

For sensor checks, the public topics include `/imu_raw`, `/lidar_imu`, and `/lidar_points`.
See [Aorta / ROS 2 interfaces](../interfaces/aorta-ros2.md) for supported ROS mappings.
This walkthrough uses Aorta throughout; do not substitute ROS route names or request syntax.

Run the following read-only checks one at a time:

```bash
timeout 15s aorta topic list
timeout 15s aorta service list
timeout 15s aorta service info /slam/set_slam_mode
timeout 15s aorta topic echo /slam/status --count 3
timeout 15s aorta topic echo /lidar_imu --count 1
timeout 5s aorta topic hz /lidar_points
```

Check that the required routes are discoverable, status timestamps advance, and the input
streams arrive. The frequency command intentionally ends at its deadline; exit 124 only
means the deadline expired, not that reception passed. Odometry and map preview may require
the corresponding mode before they produce data. If discovery, decoding, or sensor reception
fails, resolve that issue before changing modes; do not change permissions or restart services
as part of these checks.

## 3. Understand replies and completion

Service requests below use JSON. Read the response's `status`, `accepted`, and `message`:
`accepted=true` acknowledges a queued request, not completed mapping or localization.
A successful CLI exit also does not imply that the service accepted the request.
The reported `operation_mode` may already name the requested mode before the transition
finishes. Wait for subsequent fresh status and odometry samples, not just the first reply.

| Status field | Values used by this workflow |
| --- | --- |
| `operation_mode` | `ODOMETRY=1`, `MAPPING=2`, `LOCALIZATION=3` |
| `odom_status` | `TRACKING=2`; `DEGRADED=3`, `LOST=4`, `RESETTING=5` need attention |
| `map_status` | `MAPPING=1`, `SAVING=3`, `READY=4`, `SAVE_FAILED=5` |
| `loc_status` | `TRACKING=3`, `LOST=4`, `RELOC=5`, `RELOC_FAILED=6` |
| `current_map_name` | Must match the requested map for saving/localization checks |
| `sensor_timestamp_ns`, `odom_status_seq`, `num_keyframes`, `context` | Freshness, odometry state transitions, mapping coverage, and diagnostic context |

These numeric meanings apply to this documented interface set. Check the delivered contract
when using a different version; unknown values must not be interpreted as success.

## 4. Enter odometry mode

This changes SLAM state and can abandon an unsaved mapping session. Only run it after the
preconditions above are met:

```bash
timeout 15s aorta service call /slam/set_slam_mode '{"mode":1,"map_name":""}' --timeout 5
```

After the service accepts the request, inspect several samples:

```bash
timeout 15s aorta topic echo /slam/status --count 3
timeout 15s aorta topic echo /odometry --count 3
```

Proceed when `operation_mode=1`, `odom_status=2`, and odometry timestamps keep advancing.
A single unchanged pose is normal while stationary; stale timestamps are not.

If you only reuse odometry:

- **Integration path:** follow the data conventions in step 8 for your own
  mapping/localization/navigation solution; steps 5–7 are optional reference operations.
- **Data limitations:** odometry remains dependent on sensor health and can accumulate
  drift or change its initialization reference. Your application must handle localization
  correction and recovery; odometry tracking alone does not establish a pose in a persistent map.

## 5. Build a map

Start with an empty map name:

```bash
timeout 15s aorta service call /slam/set_slam_mode '{"mode":2,"map_name":""}' --timeout 5
```

Wait for `operation_mode=2`, `map_status=1`, `odom_status=2`, and fresh odometry before moving.
In a separate device terminal, observe status during the supervised mapping session:

```bash
timeout 60s aorta topic echo /slam/status
```

The observation window does not limit or stop mapping. Deliberately continue monitoring if
more time is needed. Cover stable features such as doorways, corners, and corridors; watch
`num_keyframes` grow. A keyframe count alone does not establish sufficient map quality.
Inspect one map preview when needed, rather than continuously dumping image bytes:

```bash
timeout 15s aorta topic echo /slam/grid_map/compressed --count 1
```

If odometry resets and the mode returns to odometry, treat the current mapping attempt as
aborted. Stop moving, wait for stable tracking, and start a new mapping attempt explicitly.

## 6. Save and verify the map

Stop motion at a safe position within the mapped area. While mapping is active, use the
chosen map name with mode 2:

```bash
timeout 15s aorta service call /slam/set_slam_mode '{"mode":2,"map_name":"edu_lab_1f"}' --timeout 5
```

The system saves the map and automatically transitions to localization verification.
Do not immediately send another localization or save request. Observe subsequent status:

```bash
timeout 60s aorta topic echo /slam/status
```

- While `map_status=3`, show “Saving” and prevent duplicate requests.
- Confirm `map_status=4` and `current_map_name="edu_lab_1f"` for map readiness; then also
  require `operation_mode=3`, `loc_status=3`, `odom_status=2`, and fresh odometry for localization readiness.
- `map_status=5` is a save failure. A timeout or missing reply is an unknown outcome:
  inspect fresh status before deciding whether to retry. Ending the CLI command does not
  cancel an already accepted operation.

## 7. Load an existing map or request relocalization

For a later session, select a map already saved on this device:

```bash
timeout 15s aorta service call /slam/set_slam_mode '{"mode":3,"request_reloc":true,"map_name":"edu_lab_1f"}' --timeout 5
```

Wait for the same localization readiness conditions as above. When already in localization
mode with a selected map, an empty name reuses that map:

```bash
timeout 15s aorta service call /slam/set_slam_mode '{"mode":3,"request_reloc":true,"map_name":""}' --timeout 5
```

Do not use the empty-name form to select a map from odometry mode. If localization fails,
check the chosen map, sensor input, and whether the robot is inside the mapped area.
Any small repositioning must remain supervised with a safe stopping method; do not start
navigation merely because the mode-switch request was accepted.

## 8. Use the output in an application

- Keep a single pending mode/save request. Track local receipt time and advancing sensor
  timestamps; choose explicit freshness and completion deadlines for the application.
  A missing, stale, failed, or unknown state must not enable navigation. Record the request,
  reply, and subsequent state changes; `context` is diagnostic text, not a stable enum.
- Group native [SLAM status](../../schemas/aorta/schemas/topic/slam/slam_status.fbs) samples by
  `(device, reloc_instance_id, reloc_generation)`. The instance changes when SLAM restarts or the localizer
  is rebuilt. Compare generations (uint64) only within one instance. A missing or empty instance ID prevents
  correlation. Generation `0` means no active relocalization. Check `operation_mode` and `loc_status` for the result.
  The [status example](../../recipes/slam/README.md) prints both identifiers. ROS 2 omits them.

- Odometry carries `frame_id` / `child_frame_id`. Its primary pose is not automatically the
  body pose. Use the paired `body_position_in_map` and `body_orientation_in_map` fields for
  the reported body pose, and `head_position_in_body` with `head_orientation_in_body` for
  the head relative to the body; each position/orientation pair must be present. Translation
  is in meters and quaternions use x/y/z/w components. Do not mix fields from different
  samples. Verify the installed version's frame and origin semantics before comparing
  body poses across mapping, localization, or process initialization.
- Odometry coordinates are relative to their initialization reference. After an origin
  change, convert poses into a common reference frame before combining them with stored
  positions. A `frame_id` of `map` alone is not a persistent map identifier; do not treat
  switching to odometry mode as an origin-reset command.
- Static transforms contain parent `frame_id`, `child_frame_id`, translation, and rotation.
  Subscribe to `/slam/static_transforms` and wait for its periodic publication; a new
  subscriber need not receive an immediate snapshot. The ROS bridge exposes these transforms
  on `/tf_static`; use reliable, transient-local QoS for the retained static snapshot.
  Dynamic `/tf` is derived separately from odometry. Read-only subscription commands are in
  the [interface reference](../interfaces/aorta-ros2.md).
- Grid preview bytes are a PNG image. The `format` string also carries
  `png;resolution=...;x_min=...;y_min=...`; preserve the resolution and origin metadata when
  displaying it. A thumbnail is not proof that saving or localization has completed.
- Maintain map display names, rooms, areas, and named destinations in the application as
  needed. Store a map name as an identifier, not a device filesystem path. This workflow
  selects known maps; use the map-asset services below to discover saved maps.

When retaining built-in mapping/localization and implementing your own navigation:

1. **Check localization and frames:** verify the localization-ready conditions in steps 6–7,
   then interpret pose and status samples using the conventions above. Keep the selected localization map and the
   navigation map aligned; map switches, relocalization or origin changes require checking
   that relationship again before using stored goals.
2. **Prepare the navigation environment:** build or adapt the representation your planner
   needs using suitable map data and the required [sensor streams](../interfaces/sensors.md). The grid preview is a
   display image, not a documented occupancy/cost-map contract for an external planner.
   Define traversability, obstacle updates, robot footprint and planning margins for your
   navigation solution, and maintain any derived navigation maps separately as needed.
3. **Integrate planning and motion control:** implement planning, obstacle avoidance, path
   following, arrival/cancellation and failure handling. Integrate velocity output through the documented
   [motion control inputs](../interfaces/locomotion.md#joystick-and-velocity), preserving
   their mode, ownership, limit and stopping requirements. Stop navigation motion when
   required pose or sensor data becomes invalid or stale; validate recovery before resuming.

Responsibilities for the two custom development paths:

- **Keep built-in mapping/localization:** retain those algorithms and low-level motion
  control while maintaining your navigation application and its data adapters.
- **Reuse only odometry:** navigation readiness must come from your own localization
  solution and its relationship to your maps; the built-in localization checks do not
  validate that solution.

## 9. Manage saved map assets

Map Asset Manager manages the map assets used by the built-in reference workflow:

- **Keep built-in mapping/localization; develop navigation:** these services can still
  manage the original localization maps. You manage any separate navigation-map formats
  and storage. Changing a navigation map's storage path alone does not change how the
  original localization map is managed.
- **Replace mapping/localization and manage your own maps:** your solution does not need
  these services.
- **Verify asset usability:** listing or selecting an asset does not adapt its contents to
  a localization or navigation algorithm. Use compatible maps and verify the consuming
  workflow's state.

These **services** manage saved assets, not the live mapping/localization mode. They
use the same names in Aorta and ROS 2. Native requests include the SDK `aorta_header`;
the table lists business fields, not a serialized envelope.

| Service | Request fields | Response / use |
| --- | --- | --- |
| `/slam/map_asset/list` | `scope=LOCAL` (1), `include_artifacts` (default true) | `ListMapsResponse`: `status`, `maps`, `message`; discover names before selecting one |
| `/slam/map_asset/get_metadata` | `map_name`, optional `version_id`, `scope=LOCAL` | `GetMapMetadataResponse`: `status`, `metadata`, `message`; inspect one returned name/version |
| `/slam/map_asset/set_active_map` | `map_name`, optional `version_id` | `SetActiveMapResponse`: `status`, `message`, selected `map_name` / `version_id`, `map_id`, `frame_id`, `revision` |
| `/slam/map_asset/remove` | `map_name`, optional `version_id`, `scope=LOCAL`, `remove_artifacts` (default true) | `RemoveMapResponse`: `status`, `message`; destructive removal of stored data |
| `/slam/map_asset/move` | `from_map_name`, `to_map_name`, `scope=LOCAL`, `overwrite_policy=REJECT` (1) | `MoveMapResponse`: `status`, `metadata`, `message`; rename/move a stored map |

Read and select definitions are in
[map_asset_service.fbs](../../schemas/aorta/schemas/service/slam/map_asset_service.fbs);
remove/move definitions are in
[map_asset_admin_service.fbs](../../schemas/aorta/schemas/service/slam/map_asset_admin_service.fbs).
ROS uses `aorta_msgs/srv/ListMaps`, `GetMapMetadata`, `SetActiveMap`, `RemoveMap` and
`MoveMap`, respectively. Both native and ROS replies use `status`
(`ServiceStatus.SUCCESS=0`), not a ROS boolean `success` field.

`MapAssetMetadata` describes `map_name`, `version_id`, `has_global_map`, `size_bytes`,
`checksum`, creation/update/upload times in Unix milliseconds and `tags`.
`local_map_dir` and `artifact_paths` are descriptive server-side locations, not permission
to read arbitrary files or names to submit in place of `map_name`.
Use LOCAL for device assets; the presence of REMOTE/BOTH enum values alone does not
establish cloud storage availability. For a first read, list without expanding artifacts:

```bash
timeout 15s aorta service call /slam/map_asset/list '{"scope":"LOCAL","include_artifacts":false}' --timeout 5
```

Use an actual returned name for a metadata query. Check `status` before using `maps`
or `metadata`; empty results and failed queries are different outcomes.
`set_active_map` changes the active/default selection; it is not proof of localization
or permission to move. Recheck SLAM status and use the mode flow above when appropriate.
Before remove/move, back up the map, confirm no task uses it and confirm the exact name.
Keep `overwrite_policy=REJECT`; REPLACE=2 can destroy existing target data and
KEEP_EXISTING=3 must not be interpreted as successful replacement. Do not use mutations
as discovery probes or automatically retry an unknown outcome.
These services do not constitute a map-upload/download workflow.

## Stop and recover

Stopping a terminal command does not stop the robot or SLAM. Stop robot movement using the
normal controller first. To deliberately abandon mapping or leave localization, confirm
that no save/transition is pending and that losing unsaved mapping work is acceptable, then
use the odometry-mode command in step 4 and verify fresh status. It is not an emergency-stop
command. Do not automatically switch modes when another application owns the session.
