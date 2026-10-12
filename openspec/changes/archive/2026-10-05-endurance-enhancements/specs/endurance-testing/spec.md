# Spec Delta: endurance-testing

## MODIFIED Requirements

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

### Requirement: Display and System Sleep Prevention
The system SHALL keep the laptop display active and prevent Windows from sleeping, suspending, or throttling background timer execution when the application is minimized or multitasking.

#### Scenario: Wake-lock acquisition on test start
- **WHEN** an endurance test session starts
- **THEN** the system invokes Windows power execution state flags (`ES_CONTINUOUS | ES_SYSTEM_REQUIRED | ES_DISPLAY_REQUIRED | ES_AWAYMODE_REQUIRED`) to prevent display blanking, system idle sleep, and background timer throttling.

#### Scenario: Wake-lock release on test stop or finish
- **WHEN** the test is stopped manually by the technician or finishes normally
- **THEN** the system resets the Windows execution state flags to default system behavior.

## ADDED Requirements

### Requirement: Real-Time CPU Thermal Monitoring
The system SHALL display real-time CPU core temperature readings using the active thermal sensor within the endurance telemetry HUD.

#### Scenario: Active temperature reading
- **WHEN** the endurance test tab is open or running
- **THEN** the telemetry bar retrieves temperature from the thermal reader and displays the numeric value in Celsius.
