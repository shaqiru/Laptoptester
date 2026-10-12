# endurance-testing Specification

## Purpose
Provides continuous offline endurance workload simulation (up to 24 hours), display wake-lock enforcement, real-time stability telemetry, session heartbeat persistence, and automatic crash dump diagnostics upon unexpected system shutdown or reboot.

## Requirements

### Requirement: Synthetic YouTube-Profile Endurance Workload
The system SHALL provide an offline synthetic workload simulating video playback resource consumption (~15-25% CPU and continuous GPU rendering animation at 60 FPS) without requiring external video files or internet connection, with pause and resume controls and a unified start/stop button.

#### Scenario: Start synthetic endurance test
- **WHEN** the technician selects a duration preset (default 24 Hours) and clicks "Start Test 24 Jam"
- **THEN** the animated canvas renders dynamic 60 FPS visuals with regular pacing, system wake-lock is activated, the countdown timer begins, the primary button changes to "Stop Test", and the secondary "Pause Test" button is enabled.

#### Scenario: Manual test stop with confirmation
- **WHEN** the technician clicks "Stop Test" while a test is actively running
- **THEN** the system displays a confirmation dialog asking to confirm stopping the endurance test, and only stops the workload and wake-lock if confirmed by the user.

#### Scenario: Pause and resume test
- **WHEN** the technician clicks "Pause Test" during an active run
- **THEN** the countdown timer pauses, the canvas animation is suspended, the checkpoint records status "PAUSED", and the button changes to "Resume Test".
- **WHEN** the technician subsequently clicks "Resume Test"
- **THEN** the countdown timer and canvas animation resume from the exact previous elapsed second.

### Requirement: Large Digital Countdown Display
The system SHALL present a prominent digital countdown timer showing remaining test time in HH:MM:SS format and a test progress status bar.

#### Scenario: Real-time countdown progression
- **WHEN** the test is actively running
- **THEN** the remaining time decrements every second, and the progress bar updates its percentage toward 100%.

#### Scenario: Normal test completion
- **WHEN** the countdown reaches 00:00:00 without interruption
- **THEN** the test automatically stops, plays a completion tone or visual alert, updates state to PASSED, and releases power execution locks.

### Requirement: Display and System Sleep Prevention
The system SHALL keep the laptop display active and prevent Windows from sleeping, suspending, or throttling background timer execution when the application is minimized or multitasking.

#### Scenario: Wake-lock acquisition on test start
- **WHEN** an endurance test session starts
- **THEN** the system invokes Windows power execution state flags (`ES_CONTINUOUS | ES_SYSTEM_REQUIRED | ES_DISPLAY_REQUIRED | ES_AWAYMODE_REQUIRED`) to prevent display blanking, system idle sleep, and background timer throttling.

#### Scenario: Wake-lock release on test stop or finish
- **WHEN** the test is stopped manually by the technician or finishes normally
- **THEN** the system resets the Windows execution state flags to default system behavior.

### Requirement: Periodic Session Heartbeat Persistence
The system SHALL record session progress and latest telemetry to local persistent storage at periodic intervals (every 5 seconds) to survive abrupt power loss.

#### Scenario: Periodic checkpoint write
- **WHEN** the endurance test is active
- **THEN** every 5 seconds the system writes current timestamp, elapsed duration, remaining duration, CPU/GPU temperatures, and status "RUNNING" into a session checkpoint file.

#### Scenario: Clean stop state update
- **WHEN** the technician explicitly clicks "Stop Test"
- **THEN** the system updates the checkpoint status to "STOPPED_NORMAL" and commits to disk before terminating the workload.

### Requirement: Crash and Interruption Detection
Upon application launch or tab entry, the system SHALL inspect previous session checkpoints and Windows crash records to identify unexpected reboots or BSOD crashes.

#### Scenario: Sudden shutdown or BSOD detection
- **WHEN** the system discovers a prior checkpoint marked "RUNNING" whose timestamp is older than current system boot time
- **THEN** the system marks the previous session as INTERRUPTED/FAILED, displays the exact elapsed time when failure occurred, and inspects Windows Minidump files (`C:\Windows\Minidump\*.dmp`) and Event Log (Event ID 41/1001) for BugCheck codes and offending driver modules.

#### Scenario: No prior abnormal termination
- **WHEN** the prior checkpoint indicates "STOPPED_NORMAL" or "COMPLETED_PASSED" or no prior checkpoint exists
- **THEN** the system opens the test tab in ready state without displaying crash alerts.

### Requirement: Real-Time CPU Thermal Monitoring
The system SHALL display real-time CPU core temperature readings using the active thermal sensor within the endurance telemetry HUD.

#### Scenario: Active temperature reading
- **WHEN** the endurance test tab is open or running
- **THEN** the telemetry bar retrieves temperature from the thermal reader and displays the numeric value in Celsius.
