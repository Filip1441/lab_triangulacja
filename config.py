"""
Configuration file for the Triangulation Rangefinder Desktop App.
"""

# --- Mode Settings ---
# Set to True to run on a PC without physical hardware (mocks servo, ADC, and camera spot).
# Set to False to run on Raspberry Pi with physical pins.
SIMULATION_MODE = False

# --- UI & Application Settings ---
APP_NAME = "Triangulate App"
WINDOW_SIZE = (1280, 660) # Fits comfortably on 1280x720 desktop with taskbar
FPS_TARGET = 30 # Target Frames Per Second for UI updates and camera

# --- Hardware Configuration (Used if SIMULATION_MODE = False) ---
SERVO_PIN = 18  # BCM pin number for Servo PWM
ADC_I2C_ADDRESS = 0x48
CAMERA_INDEX = 1  # Default USB camera index

# --- Calibration Defaults ---
# Default parameters for Analytical Modeling
DEFAULT_BASE_DISTANCE_MM = 72.0   # Smallest base: camera and laser housings touching (72 mm); students move the laser along the profile
DEFAULT_FOCAL_LENGTH_MM = 3.6     # Camera lens focal length
DEFAULT_SENSOR_WIDTH_MM = 3.6     # Physical width of the camera sensor
DEFAULT_IMAGE_WIDTH_PX = 640      # Default capture width
DEFAULT_IMAGE_HEIGHT_PX = 480     # Default capture height (4:3 = the whole sensor)
CAMERA_SENSOR_MODE = (1296, 972)  # Picamera2 raw mode covering the full sensor area (2x2 binned, 46 fps)
DEFAULT_OFFSET_ANGLE_DEG = 90.0   # Reference angle: 90.0 deg is parallel to camera optical axis

# Camera configuration
DEFAULT_FOV_DEG = 7.94            # Horizontal FOV in degrees, full-sensor 640x480 frame (measured; re-measure after changing the lens)
DEFAULT_EXPOSURE_MS = 10.0        # Default camera exposure time in milliseconds (10.0 ms)

# Servo calibration & limits (wire safety protections)
# In GUI and mathematical model, 90.0 deg represents the beam being parallel to camera optical axis.
# Measured on this rig (laser right of camera, wall 1020 mm): spot centered at physical 77.53 deg,
# so parallel is at 81.45 deg and hardware offset is -8.55 deg.
# Re-measure with the auto-calibration in the hidden settings dialog (Cmd+, / Ctrl+,).
DEFAULT_SERVO_BASE_ANGLE = 90.0   # Calibrated base angle in GUI (90.0 deg = parallel to camera optical axis)
SERVO_HARDWARE_OFFSET = -8.14     # Offset added to logical angle: physical_angle = logical_angle + offset
SERVO_MIN_LOGICAL_ANGLE = 0.0     # Lower logical limit (no protection: 0 deg can be set)
SERVO_MAX_LOGICAL_ANGLE = 180.0   # Upper logical limit
SERVO_SLIDER_RANGE_DEG = 10.0     # Stage 1 'Servo Angle' slider spans base angle +/- this many degrees (fine adjustment)
SERVO_MIN_ANGLE = 0.0              # Physical lower limit (the servo scale starts at 0; with the offset, logical 0 is sent as physical 0)
SERVO_MAX_ANGLE = 180.0            # Physical upper limit
SERVO_MIN_PULSE = 500             # microseconds (legacy pigpio)
SERVO_MAX_PULSE = 2500            # microseconds (legacy pigpio)

# PID Settings & Sweep Protection
PID_UPDATE_RATE_HZ = 15           # Update frequency in Hz (15 Hz is smooth and saves Raspberry Pi CPU)
DEFAULT_SWEEP_ENABLED = False     # Disabled by default so servo won't unexpectedly jerk when spot is lost
DEFAULT_SWEEP_TIMEOUT_SEC = 5.0   # Time in seconds before sweep triggers when spot is lost
DEFAULT_SWEEP_DURATION_SEC = 28.0 # Duration in seconds for a sweep (~2.5 deg/s over 70 deg: the spot is only ~8 deg wide in the image)
SWEEP_SERVO_SPEED = 500           # ST3215 speed during sweep moves (steps/s, ~44 deg/s); normal moves use 1200
SWEEP_START_DEG = 0.0             # Sweep runs one way from this logical angle ...
SWEEP_END_DEG = 110.0             # ... to this one (clamped to SERVO_MIN/MAX_LOGICAL_ANGLE)

# --- Auto-calibration ---
DEFAULT_WALL_DISTANCE_MM = 1000.0  # Wall distance measured from the lens main plane, used by auto-calibration

# Stage 0 window after every start: 'blocks' (visual editor) or 'python' (code editor). The admin switch lasts until restart.
STAGE0_DEFAULT_MODE = "blocks"

# Lesson slots (start times) and length. Editable in admin > System; only used as a label, never to name or delete files.
LESSON_SLOTS = ["08:15", "11:15", "14:15"]
LESSON_MINUTES = 180

# --- Admin access ---
# Password for the small 'admin' button (hidden settings, calibration, shutdown). Not a secret: it only keeps
# students out of the instructor tools on a lab station.
ADMIN_PASSWORD = "pi_admin"

# --- Student results export ---
RESULTS_DIR = "~/lab_results"      # Result ZIPs created by 'Finish & Export'
RESULTS_KEEP_DAYS = 7             # Packages older than this are deleted (SD card is small)
RESULTS_MIN_FREE_MB = 500         # Oldest packages are also deleted when free space drops below this
SHARE_PORT = 8000                 # Download page port on the Pi

# Station-specific calibration (written by the hidden settings dialog, not tracked by git)
import json as _json
import os as _os

CALIBRATION_FILE = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "calibration.json")


def _load_calibration():
    global SERVO_HARDWARE_OFFSET, DEFAULT_FOV_DEG
    try:
        with open(CALIBRATION_FILE, "r") as f:
            data = _json.load(f)
        SERVO_HARDWARE_OFFSET = float(data.get("servo_hardware_offset", SERVO_HARDWARE_OFFSET))
        DEFAULT_FOV_DEG = float(data.get("camera_fov_deg", DEFAULT_FOV_DEG))
    except (OSError, ValueError):
        pass


def save_calibration(servo_hardware_offset: float, camera_fov_deg: float):
    """Applies calibration to the running app and persists it to calibration.json."""
    global SERVO_HARDWARE_OFFSET, DEFAULT_FOV_DEG
    SERVO_HARDWARE_OFFSET = float(servo_hardware_offset)
    DEFAULT_FOV_DEG = float(camera_fov_deg)
    with open(CALIBRATION_FILE, "w") as f:
        _json.dump({"servo_hardware_offset": SERVO_HARDWARE_OFFSET, "camera_fov_deg": DEFAULT_FOV_DEG}, f, indent=2)


def reset_calibration():
    """Removes the saved calibration; defaults apply again after restart."""
    try:
        _os.remove(CALIBRATION_FILE)
    except OSError:
        pass


_load_calibration()
