import pygame
import time
import random
import csv
import json
import threading
from datetime import datetime
from pathlib import Path

# TOGGLE: Set to False to completely disable AI analysis
ENABLE_AI_ANALYSIS = False

try:
    from openai import OpenAI
    OPENAI_AVAILABLE = True
except ImportError:
    OPENAI_AVAILABLE = False
    print("OpenAI not installed. Run: pip install openai")

# Configuration file for API key
CONFIG_FILE = Path(__file__).parent / "config.json"

def load_config():
    """Load configuration from config.json"""
    if CONFIG_FILE.exists():
        with open(CONFIG_FILE, "r") as f:
            return json.load(f)
    return {}

def save_config(config):
    """Save configuration to config.json"""
    with open(CONFIG_FILE, "w") as f:
        json.dump(config, f, indent=2)

# Your calibration values
AXIS_CALIBRATION = {
    0: {'min': -0.835, 'max': 0.835},
    1: {'min': -0.835, 'max': 0.835},
}

def calibrated_percentage(axis_num, raw_value):
    """Convert raw axis value to 0-100% using calibration"""
    cal = AXIS_CALIBRATION[axis_num]
    clamped = max(cal['min'], min(cal['max'], raw_value))
    percentage = ((clamped - cal['min']) / (cal['max'] - cal['min'])) * 100
    return percentage

class RCReactionGame:
    def __init__(self):
        pygame.init()
        pygame.joystick.init()

        # Setup display - larger window to show more AI text
        self.screen = pygame.display.set_mode((1230, 922))
        pygame.display.set_caption("RC Reaction Trainer")
        self.font_large = pygame.font.Font(None, 86)
        self.font_medium = pygame.font.Font(None, 58)
        self.font_small = pygame.font.Font(None, 43)
        self.clock = pygame.time.Clock()

        # Setup joystick
        if pygame.joystick.get_count() == 0:
            print("No controller detected!")
            exit()
        self.joystick = pygame.joystick.Joystick(0)
        self.joystick.init()

        # Game settings
        self.mode = None  # Will be 0 for steering, 1 for throttle, 2 for brake, 3 for hold-value
        self.test_time = 3.0  # Time to hit the target

        # Game state
        self.state = "menu"  # menu, calibration, settings, playing, results, final_results, hold_submenu, hold_playing, hold_results
        self.target_value = None
        self.round_start_time = None
        self.round_num = 0
        self.total_rounds = 10
        self.results = []  # Store (target, actual, difference, control_type) for each round

        # Menu selection
        self.menu_selection = 0  # 0=calibration, 1=steering, 2=throttle, 3=brake, 4=hold-value
        self.settings_selection = 0  # For hold time adjustment
        self.manual_menu_selection = False  # Track if user manually selected menu item

        # Hold-value mode settings
        self.hold_submenu_selection = 0  # 0=left, 1=right, 2=throttle, 3=brake, 4=combined
        self.hold_input_type = None  # Will store selected input type
        self.hold_target = None  # Target value for hold mode
        self.hold_start_time = None  # When user first entered the tolerance zone
        self.hold_duration = 5.0  # Required hold time in seconds
        self.hold_tolerance = 5.0  # ±5% tolerance
        self.in_tolerance_zone = False  # Track if currently in zone

        # Time tracking for hold mode
        self.hold_round_start_time = None  # When the current segment started
        self.hold_round_time_accumulated = 0.0  # Accumulated time from previous attempts in this round
        self.hold_round_time = 0.0  # Total time for current round (for display)
        self.hold_pause_time = None  # Track when we paused timing (entered zone)
        self.hold_cumulative_time = 0.0  # Total time across all completed rounds
        self.hold_round_times = []  # List of individual round times

        # Button press tracking for calibration
        self.last_button_pressed = None

        # Live calibration tracking
        self.calibration_active = False
        self.calibration_data = {
            0: {'min': None, 'max': None},
            1: {'min': None, 'max': None}
        }

        # CSV logging
        self.session_start = None
        self.round_details = []  # Store detailed info per round

        # AI Analysis
        self.ai_analysis = None
        self.ai_analysis_loading = False
        self.ai_analysis_error = None
        self.config = load_config()

    def update_calibration_data(self):
        """Update live calibration min/max tracking"""
        if not self.calibration_active:
            return

        raw_axis_0 = self.joystick.get_axis(0)
        raw_axis_1 = self.joystick.get_axis(1)

        # Track min/max for axis 0
        if self.calibration_data[0]['min'] is None or raw_axis_0 < self.calibration_data[0]['min']:
            self.calibration_data[0]['min'] = raw_axis_0
        if self.calibration_data[0]['max'] is None or raw_axis_0 > self.calibration_data[0]['max']:
            self.calibration_data[0]['max'] = raw_axis_0

        # Track min/max for axis 1
        if self.calibration_data[1]['min'] is None or raw_axis_1 < self.calibration_data[1]['min']:
            self.calibration_data[1]['min'] = raw_axis_1
        if self.calibration_data[1]['max'] is None or raw_axis_1 > self.calibration_data[1]['max']:
            self.calibration_data[1]['max'] = raw_axis_1

    def reset_calibration_capture(self):
        """Reset calibration data and start fresh capture"""
        self.calibration_active = True
        self.calibration_data = {
            0: {'min': None, 'max': None},
            1: {'min': None, 'max': None}
        }

    def save_calibration_to_global(self):
        """Save captured calibration data to the global AXIS_CALIBRATION"""
        global AXIS_CALIBRATION
        if self.calibration_data[0]['min'] is not None and self.calibration_data[0]['max'] is not None:
            AXIS_CALIBRATION[0] = {
                'min': self.calibration_data[0]['min'],
                'max': self.calibration_data[0]['max']
            }
        if self.calibration_data[1]['min'] is not None and self.calibration_data[1]['max'] is not None:
            AXIS_CALIBRATION[1] = {
                'min': self.calibration_data[1]['min'],
                'max': self.calibration_data[1]['max']
            }
        self.calibration_active = False

    def get_current_values(self):
        """Get calibrated percentage for both axes"""
        pygame.event.pump()

        # Update calibration data if actively calibrating
        if self.calibration_active:
            self.update_calibration_data()

        steering = calibrated_percentage(0, self.joystick.get_axis(0))
        # Get raw throttle/brake axis (0-100% of calibrated range)
        throttle_brake_raw = calibrated_percentage(1, self.joystick.get_axis(1))

        # Single trigger with two directions on same axis:
        # - Calibrated 0% = Full forward (BRAKE)
        # - Calibrated 50% = Neutral (center)
        # - Calibrated 100% = Full backward (THROTTLE)
        #
        # We need to split at 50% (neutral point):
        # - Below 50%: Brake (0-50% maps to 100-0% brake)
        # - Above 50%: Throttle (50-100% maps to 0-100% throttle)

        if throttle_brake_raw < 50:
            # Forward position = BRAKE
            # Map 0-50% to 100-0% brake (inverted)
            brake = (50 - throttle_brake_raw) * 2
            brake = max(0, min(100, brake))
            throttle = 0
        else:
            # Backward position = THROTTLE
            # Map 50-100% to 0-100% throttle
            throttle = (throttle_brake_raw - 50) * 2
            throttle = max(0, min(100, throttle))
            brake = 0

        return steering, brake, throttle

    def start_new_round(self):
        """Start a new round with random target"""
        self.round_num += 1
        self.target_value = random.randint(10, 90)
        self.round_start_time = time.time()

        # Track session start time
        if self.session_start is None:
            self.session_start = datetime.now()

    def start_hold_round(self):
        """Start a new hold-value round with random target"""
        self.round_num += 1
        self.hold_target = random.randint(5, 95)
        self.hold_start_time = None  # Will be set when entering tolerance zone
        self.in_tolerance_zone = False

        # Start timing for this round - accumulates across multiple attempts
        self.hold_round_start_time = time.time()
        self.hold_round_time_accumulated = 0.0  # Reset accumulated time for new round
        self.hold_round_time = 0.0  # Reset display time
        self.hold_pause_time = None

        # Track session start time
        if self.session_start is None:
            self.session_start = datetime.now()

    def save_results_to_csv(self):
        """Save session results to CSV file for analysis"""
        if not self.round_details:
            return

        # Create results directory if it doesn't exist
        results_dir = Path(__file__).parent / "results"
        results_dir.mkdir(exist_ok=True)

        # Generate filename with timestamp
        timestamp = self.session_start.strftime("%Y%m%d_%H%M%S")
        if self.mode == 0:
            mode_name = "steering"
        elif self.mode == 1:
            mode_name = "throttle"
        elif self.mode == 2:
            mode_name = "brake"
        else:  # mode == 3 (hold-value)
            mode_name = "hold_value"
        filename = results_dir / f"session_{mode_name}_{timestamp}.csv"

        # CSV columns for AI analysis
        fieldnames = [
            "session_timestamp",
            "round_number",
            "mode",
            "control_type",
            "target_percent",
            "actual_percent",
            "difference",
            "accuracy_percent",
            "time_allowed_sec",
            "time_to_zone_sec",
            "cumulative_time_sec",
            "over_or_under",
            "error_direction",
            "target_range"
        ]

        with open(filename, "w", newline="") as csvfile:
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            writer.writeheader()

            for detail in self.round_details:
                writer.writerow(detail)

        print(f"Results saved to: {filename}")
        return filename

    def save_ai_analysis_to_file(self):
        """Save AI analysis to text file with session name"""
        if not self.ai_analysis or not self.session_start:
            return

        # Create results directory if it doesn't exist
        results_dir = Path(__file__).parent / "results"
        results_dir.mkdir(exist_ok=True)

        # Generate filename with same timestamp as CSV
        timestamp = self.session_start.strftime("%Y%m%d_%H%M%S")
        if self.mode == 0:
            mode_name = "steering"
        elif self.mode == 1:
            mode_name = "throttle"
        elif self.mode == 2:
            mode_name = "brake"
        else:  # mode == 3 (hold-value)
            mode_name = "hold_value"
        filename = results_dir / f"session_{mode_name}_{timestamp}.txt"

        # Write AI analysis to text file
        with open(filename, "w") as f:
            f.write("=" * 80 + "\n")
            f.write(f"RC CONTROLLER TRAINING SESSION - AI ANALYSIS\n")
            f.write(f"Session: {mode_name.replace('_', ' ').title()}\n")
            f.write(f"Date: {self.session_start.strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write("=" * 80 + "\n\n")
            f.write(self.ai_analysis)
            f.write("\n\n" + "=" * 80 + "\n")

        print(f"AI analysis saved to: {filename}")

    def calculate_accuracy(self, target, actual, difference):
        """Calculate normalized accuracy score as percentage miss"""
        # Check if user didn't attempt the control (no input)
        # For throttle/brake mode: 0% actual means no input was given
        no_attempt = False
        if (self.mode == 1 or self.mode == 2) and actual < 1:  # Throttle/brake with essentially no input
            no_attempt = True

        # Calculate accuracy - penalize no attempts as 0% accuracy (100% miss)
        if no_attempt:
            return 0
        else:
            # Percentage miss: how far off are we from the target as a percentage of the full scale
            # Full scale is 0-100%, so a miss of X% means (difference / 100) * 100 = difference% miss
            # For example: target=50%, actual=0% -> difference=50% -> 50% miss -> 50% accuracy
            # For example: target=50%, actual=50% -> difference=0% -> 0% miss -> 100% accuracy
            percentage_miss = difference  # difference is already in percentage points
            accuracy = max(0, 100 - percentage_miss)
            return accuracy

    def _get_hold_control_type(self):
        """Get control type string for hold mode"""
        if self.hold_input_type == 0:
            return "Steering Left"
        elif self.hold_input_type == 1:
            return "Steering Right"
        elif self.hold_input_type == 2:
            return "Throttle"
        elif self.hold_input_type == 3:
            return "Brake"
        else:  # Combined
            if hasattr(self, '_current_combined_type'):
                if self._current_combined_type == 'steering_left':
                    return "Steering Left"
                elif self._current_combined_type == 'steering_right':
                    return "Steering Right"
                elif self._current_combined_type == 'throttle':
                    return "Throttle"
                elif self._current_combined_type == 'brake':
                    return "Brake"
            return "Combined"

    def record_hold_detail(self, target, actual, difference, success, round_time):
        """Record detailed hold-value round information for CSV export"""
        control_type = self._get_hold_control_type()
        control_type_csv = control_type.lower().replace(" ", "_").replace("&", "and")

        # Determine if over or under target
        if actual > target:
            over_or_under = "over"
            error_direction = "too_much"
        elif actual < target:
            over_or_under = "under"
            error_direction = "too_little"
        else:
            over_or_under = "exact"
            error_direction = "none"

        # Categorize target range for pattern analysis
        if target < 30:
            target_range = "low"
        elif target < 70:
            target_range = "mid"
        else:
            target_range = "high"

        # For hold mode, accuracy is based on staying within tolerance
        accuracy = 100 if success else max(0, 100 - (difference / self.hold_tolerance) * 100)

        detail = {
            "session_timestamp": self.session_start.strftime("%Y-%m-%d %H:%M:%S"),
            "round_number": self.round_num,
            "mode": "hold_value",
            "control_type": control_type_csv,
            "target_percent": target,
            "actual_percent": round(actual, 2),
            "difference": round(difference, 2),
            "accuracy_percent": round(accuracy, 2),
            "time_allowed_sec": self.hold_duration,
            "time_to_zone_sec": round(round_time, 2),
            "cumulative_time_sec": round(self.hold_cumulative_time, 2),
            "over_or_under": over_or_under,
            "error_direction": error_direction,
            "target_range": target_range
        }

        self.round_details.append(detail)

    def record_round_detail(self, target, actual, difference):
        """Record detailed round information for CSV export"""
        # Determine control type
        if self.mode == 0:
            control_type = "steering_left" if target < 50 else "steering_right"
        elif self.mode == 1:
            control_type = "throttle"
        else:  # mode == 2
            control_type = "brake"

        # Determine if over or under target
        if actual > target:
            over_or_under = "over"
            error_direction = "too_much"
        elif actual < target:
            over_or_under = "under"
            error_direction = "too_little"
        else:
            over_or_under = "exact"
            error_direction = "none"

        # Categorize target range for pattern analysis
        if target < 30:
            target_range = "low"
        elif target < 70:
            target_range = "mid"
        else:
            target_range = "high"

        accuracy = self.calculate_accuracy(target, actual, difference)

        mode_names = {0: "steering", 1: "throttle", 2: "brake"}
        detail = {
            "session_timestamp": self.session_start.strftime("%Y-%m-%d %H:%M:%S"),
            "round_number": self.round_num,
            "mode": mode_names[self.mode],
            "control_type": control_type,
            "target_percent": target,
            "actual_percent": round(actual, 2),
            "difference": round(difference, 2),
            "accuracy_percent": round(accuracy, 2),
            "time_allowed_sec": self.test_time,
            "over_or_under": over_or_under,
            "error_direction": error_direction,
            "target_range": target_range
        }

        self.round_details.append(detail)

    def get_ai_analysis(self):
        """Get AI analysis of the session results using OpenAI"""
        if not OPENAI_AVAILABLE:
            self.ai_analysis_error = "OpenAI not installed. Run: pip install openai"
            self.ai_analysis_loading = False
            return

        api_key = self.config.get("openai_api_key")
        if not api_key:
            self.ai_analysis_error = "No API key. Add to config.json"
            self.ai_analysis_loading = False
            return

        try:
            client = OpenAI(api_key=api_key)

            # Build CSV data as string with accuracy included
            csv_lines = ["round,control_type,target,actual,difference,accuracy,over_or_under,target_range"]
            for d in self.round_details:
                csv_lines.append(
                    f"{d['round_number']},{d['control_type']},{d['target_percent']},"
                    f"{d['actual_percent']},{d['difference']},{d['accuracy_percent']},{d['over_or_under']},{d['target_range']}"
                )
            csv_data = "\n".join(csv_lines)

            # Calculate average accuracy for context
            avg_accuracy = sum(d['accuracy_percent'] for d in self.round_details) / len(self.round_details)

            prompt = f"""You are an RC driving coach AND Flysky Noble NB4 radio setup coach.

Analyze this RC controller training session data from a Flysky Noble NB4 transmitter.

Definitions:
- Accuracy = 100% - percentage_miss (90%+ excellent, 70–90 good, <70 needs work)
- "Over" = user input exceeded target (overshoot)
- "Under" = user input did not reach target (undershoot)

Session Data:
{csv_data}

Overall Average Accuracy: {avg_accuracy:.1f}%

TASK 1 — Compute these for EACH axis (Brake, Throttle, Steering Left, Steering Right):
- avg_accuracy_% (mean of accuracy)
- bias: OVER / UNDER / MIXED
  - OVER if overshoot count >= 60% of attempts
  - UNDER if undershoot count >= 60% of attempts
  - MIXED otherwise
- where_errors_peak: LOW (0–20%), MID (20–80%), HIGH (80–100%)
  - Determine by which target/input band contains the largest average miss
- largest_error_% (max miss as a % of target range or max absolute miss % from the data)

TASK 2 — Choose exactly ONE “Top Priority” NB4 setting change based strictly on the biggest weakness axis.
Use ONLY this whitelist (do not invent menu items):
- Steering: CH1 > D/R, CH1 > Expo, CH1 > End Point (EPA L/R), CH1 > Subtrim, CH1 > Servo Speed/Steering Speed
- Throttle: CH2 > D/R, CH2 > Expo, CH2 > Throttle Curve, CH2 > End Point (EPA)
- Brake: CH2 > Brake Curve, CH2 > ABS, CH2 > Brake EPA, CH2 > Expo
- General: Deadband (if available), Rate/Response (if available)

Mapping rules (pick the FIRST rule that matches the biggest-weakness axis):
1) If avg_accuracy >= 90% overall AND all axes avg_accuracy >= 90%:
   - Do NOT recommend radio changes. Recommend training difficulty increase: “Excellent control! Try reducing hold time or shrinking target window.”
2) If bias is OVER and errors peak in LOW or MID:
   - Recommend adding MORE Expo (soften initial response): Expo magnitude increases in the direction that gives finer control around center.
3) If bias is UNDER and errors peak in LOW or MID:
   - Recommend reducing Expo or using a curve to make early response stronger (Throttle/Brake Curve).
4) If errors peak in HIGH (near extremes) OR largest errors occur at/near 0% or 100%:
   - Recommend End Point (EPA) or D/R adjustment (reduce if overshooting extremes; increase if never reaching target).
5) If MIXED bias with “hunting/oscillation” signature (many sign changes around target, large spread):
   - Recommend reducing Servo Speed/Steering Speed (or Response) and/or adding a small amount of Expo.
6) If Steering Left avg_accuracy is materially worse than Steering Right (>= 5% difference):
   - Recommend CH1 > End Point (EPA) L/R balancing (and mention mechanical centering check briefly).
7) If Brake control is weakest AND misses are spiky/jerky:
   - Recommend CH2 > ABS (mild) OR Brake Curve to smooth initial bite.

Recommendation constraints:
- Output ONE setting change only (no laundry list).
- Include: exact menu path, recommended direction AND a safe starting value/range (e.g., “set to +20% to +30%” or “reduce to 85–90%”).
- Tie the recommendation to the detected pattern in ONE short “because …” clause.
- If data is insufficient to decide a rule confidently, default to Expo for the weakest axis (small change) and say so.

Output in this EXACT format (no extra lines, no bullets):

BRAKE: [One line - avg accuracy %, OVER/UNDER/MIXED, where_errors_peak, largest error in %]
THROTTLE: [One line - avg accuracy %, OVER/UNDER/MIXED, where_errors_peak, largest error in %]
STEERING LEFT: [One line - avg accuracy %, OVER/UNDER/MIXED, where_errors_peak, largest error in %]
STEERING RIGHT: [One line - avg accuracy %, OVER/UNDER/MIXED, where_errors_peak, largest error in %]

TOP PRIORITY SETTING:
[Single best NB4 setting change. Include menu path + suggested range + direction, and end with: “because …”]
"""


#             prompt = f"""Analyze this RC controller training session data from a Flysky Noble NB4 transmitter.

# Session Data (Accuracy = 100% - percentage_miss, where 90%+ is excellent, 70-90% is good, <70% needs work):
# {csv_data}

# Overall Average Accuracy: {avg_accuracy:.1f}%

# Provide a concise analysis in this exact format:

# BRAKE: [One line - avg accuracy %, over/under pattern, largest error in %]
# THROTTLE: [One line - avg accuracy %, over/under pattern, largest error in %]
# STEERING LEFT: [One line - avg accuracy %, over/under pattern, largest error in %]
# STEERING RIGHT: [One line - avg accuracy %, over/under pattern, largest error in %]

# TOP PRIORITY SETTING:
# [The single most important Flysky Noble NB4 setting change to improve their biggest weakness. Include specific menu path and recommended value/adjustment direction (e.g., "CH3 > Expo: Set to +30%" or "CH2 > Servo Speed: Reduce to 75"). If accuracy is 90%+, suggest "Excellent control! Try reducing hold time to increase difficulty"]

# Keep each line under 100 characters. Be specific and actionable."""

            response = client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[{"role": "user", "content": prompt}],
                max_tokens=400
            )

            self.ai_analysis = response.choices[0].message.content
            self.ai_analysis_loading = False

            # Save AI analysis to text file
            self.save_ai_analysis_to_file()

        except Exception as e:
            self.ai_analysis_error = f"API Error: {str(e)[:50]}"
            self.ai_analysis_loading = False

    def start_ai_analysis(self):
        """Start AI analysis in background thread"""
        if not ENABLE_AI_ANALYSIS:
            return
        self.ai_analysis_loading = True
        self.ai_analysis = None
        self.ai_analysis_error = None
        thread = threading.Thread(target=self.get_ai_analysis, daemon=True)
        thread.start()

    def draw_menu(self, steering, brake, throttle):
        """Draw mode selection menu"""
        self.screen.fill((20, 20, 40))

        # Title
        title = self.font_large.render("Select Training Mode", True, (200, 200, 200))
        self.screen.blit(title, (615 - title.get_width()//2, 96))

        # Instructions
        inst = self.font_small.render("Press button 1 to select or any other button to cycle", True, (150, 150, 150))
        self.screen.blit(inst, (615 - inst.get_width()//2, 216))

        # Options
        options = ["Calibration Mode", "Steering Training", "Throttle Training", "Brake Training", "Hold That Value"]

        for i, option in enumerate(options):
            color = (255, 255, 100) if i == self.menu_selection else (200, 200, 200)
            text = self.font_medium.render(option, True, color)
            y_pos = 276 + (i * 68)

            # Highlight selected
            if i == self.menu_selection:
                pygame.draw.rect(self.screen, (80, 80, 0),
                               (180, y_pos - 12, 870, 68), 3)

            self.screen.blit(text, (615 - text.get_width()//2, y_pos))

        # Current values for selection (convert steering to left/right)
        steering_left = (50 - steering) * 2
        steering_left = max(0, min(100, steering_left))
        steering_right = (steering - 50) * 2
        steering_right = max(0, min(100, steering_right))

        current_text = self.font_small.render(
            f"Current: Left={steering_left:.0f}% Right={steering_right:.0f}% Brake={brake:.0f}% Throttle={throttle:.0f}%",
            True, (150, 150, 150))
        self.screen.blit(current_text, (615 - current_text.get_width()//2, 780))

        # Auto-select based on movement only if user hasn't manually selected
        if not self.manual_menu_selection:
            if abs(steering - 50) > 20:
                self.menu_selection = 1
            elif throttle > 20:
                self.menu_selection = 2
            elif brake > 20:
                self.menu_selection = 3

    def draw_calibration(self, steering, brake, throttle):
        """Draw calibration screen showing real-time input values"""
        self.screen.fill((20, 20, 40))

        # Use smaller fonts for calibration
        font_title = pygame.font.Font(None, 60)
        font_label = pygame.font.Font(None, 36)
        font_value = pygame.font.Font(None, 40)
        font_info = pygame.font.Font(None, 28)

        # Title
        title = font_title.render("Calibration Mode", True, (100, 200, 255))
        self.screen.blit(title, (615 - title.get_width()//2, 24))

        # Instructions
        inst = font_info.render("Test your controller inputs - Move controls to see values", True, (150, 150, 150))
        self.screen.blit(inst, (615 - inst.get_width()//2, 84))

        # Get raw axis values
        raw_axis_0 = self.joystick.get_axis(0)
        raw_axis_1 = self.joystick.get_axis(1)

        # Convert steering to left/right values
        steering_left = (50 - steering) * 2
        steering_left = max(0, min(100, steering_left))
        steering_right = (steering - 50) * 2
        steering_right = max(0, min(100, steering_right))

        # Compact bar settings
        bar_width = 600
        bar_height = 32
        bar_x = 300
        label_x = 48
        value_x = 920

        # Steering Left section
        y_pos = 120
        left_label = font_label.render("STEERING LEFT", True, (200, 200, 200))
        self.screen.blit(left_label, (label_x, y_pos))

        left_value = font_value.render(f"{steering_left:.1f}%", True, (100, 200, 255))
        self.screen.blit(left_value, (value_x, y_pos))

        # Raw value display
        left_raw = font_info.render(f"Raw: {raw_axis_0:.3f}", True, (120, 120, 120))
        self.screen.blit(left_raw, (value_x + 120, y_pos + 8))

        bar_y = y_pos + 42
        pygame.draw.rect(self.screen, (60, 60, 60), (bar_x, bar_y, bar_width, bar_height))
        fill_width = int((steering_left / 100) * bar_width)
        pygame.draw.rect(self.screen, (100, 200, 255), (bar_x, bar_y, fill_width, bar_height))

        # Steering Right section
        y_pos = 190
        right_label = font_label.render("STEERING RIGHT", True, (200, 200, 200))
        self.screen.blit(right_label, (label_x, y_pos))

        right_value = font_value.render(f"{steering_right:.1f}%", True, (255, 200, 100))
        self.screen.blit(right_value, (value_x, y_pos))

        right_raw = font_info.render(f"Raw: {raw_axis_0:.3f}", True, (120, 120, 120))
        self.screen.blit(right_raw, (value_x + 120, y_pos + 8))

        bar_y = y_pos + 42
        pygame.draw.rect(self.screen, (60, 60, 60), (bar_x, bar_y, bar_width, bar_height))
        fill_width = int((steering_right / 100) * bar_width)
        pygame.draw.rect(self.screen, (255, 200, 100), (bar_x, bar_y, fill_width, bar_height))

        # Throttle section
        y_pos = 260
        throttle_label = font_label.render("THROTTLE", True, (200, 200, 200))
        self.screen.blit(throttle_label, (label_x, y_pos))

        throttle_value = font_value.render(f"{throttle:.1f}%", True, (100, 255, 100))
        self.screen.blit(throttle_value, (value_x, y_pos))

        throttle_raw = font_info.render(f"Raw: {raw_axis_1:.3f}", True, (120, 120, 120))
        self.screen.blit(throttle_raw, (value_x + 120, y_pos + 8))

        bar_y = y_pos + 42
        pygame.draw.rect(self.screen, (60, 60, 60), (bar_x, bar_y, bar_width, bar_height))
        fill_width = int((throttle / 100) * bar_width)
        pygame.draw.rect(self.screen, (100, 255, 100), (bar_x, bar_y, fill_width, bar_height))

        # Brake section
        y_pos = 330
        brake_label = font_label.render("BRAKE", True, (200, 200, 200))
        self.screen.blit(brake_label, (label_x, y_pos))

        brake_value = font_value.render(f"{brake:.1f}%", True, (255, 100, 100))
        self.screen.blit(brake_value, (value_x, y_pos))

        brake_raw = font_info.render(f"Raw: {raw_axis_1:.3f}", True, (120, 120, 120))
        self.screen.blit(brake_raw, (value_x + 120, y_pos + 8))

        bar_y = y_pos + 42
        pygame.draw.rect(self.screen, (60, 60, 60), (bar_x, bar_y, bar_width, bar_height))
        fill_width = int((brake / 100) * bar_width)
        pygame.draw.rect(self.screen, (255, 100, 100), (bar_x, bar_y, fill_width, bar_height))

        # Calibration explanation and analysis section
        y_pos = 410

        # Show current calibration ranges
        cal_title = font_label.render("Current Calibration Ranges:", True, (200, 200, 200))
        self.screen.blit(cal_title, (48, y_pos))

        cal_axis0 = font_info.render(
            f"Axis 0 (Steering): Min={AXIS_CALIBRATION[0]['min']:.3f}, Max={AXIS_CALIBRATION[0]['max']:.3f}",
            True, (150, 150, 150))
        self.screen.blit(cal_axis0, (60, y_pos + 32))

        cal_axis1 = font_info.render(
            f"Axis 1 (Throttle/Brake): Min={AXIS_CALIBRATION[1]['min']:.3f}, Max={AXIS_CALIBRATION[1]['max']:.3f}",
            True, (150, 150, 150))
        self.screen.blit(cal_axis1, (60, y_pos + 56))

        # Explanation of trigger mapping
        y_pos += 100
        explain_title = font_label.render("Understanding Throttle/Brake Mapping:", True, (200, 200, 200))
        self.screen.blit(explain_title, (48, y_pos))

        explain1 = font_info.render("- Single trigger with two directions on same axis", True, (180, 180, 180))
        self.screen.blit(explain1, (60, y_pos + 32))

        explain2 = font_info.render("- Pull BACKWARD (50-100% raw) = THROTTLE (0-100%)", True, (100, 255, 100))
        self.screen.blit(explain2, (60, y_pos + 56))

        explain3 = font_info.render("- Push FORWARD (0-50% raw) = BRAKE (100-0%)", True, (255, 100, 100))
        self.screen.blit(explain3, (60, y_pos + 80))

        explain4 = font_info.render("- Neutral at 50% = Both throttle and brake at 0%", True, (180, 180, 180))
        self.screen.blit(explain4, (60, y_pos + 104))

        # Button press indicator
        y_pos += 170
        if self.last_button_pressed is not None:
            button_text = font_info.render(
                f"Last Button Pressed: Button {self.last_button_pressed}",
                True, (255, 255, 100))
            self.screen.blit(button_text, (48, y_pos))

        # Calibration status and instructions
        y_pos = 760
        if self.calibration_active:
            cal_status = font_label.render("CALIBRATION RECORDING - Move all controls to extremes", True, (100, 255, 100))
            self.screen.blit(cal_status, (615 - cal_status.get_width()//2, y_pos))

            # Show captured ranges
            if self.calibration_data[0]['min'] is not None:
                axis0_range = font_info.render(
                    f"Axis0: {self.calibration_data[0]['min']:.3f} to {self.calibration_data[0]['max']:.3f}",
                    True, (150, 255, 150))
                self.screen.blit(axis0_range, (200, y_pos + 36))

            if self.calibration_data[1]['min'] is not None:
                axis1_range = font_info.render(
                    f"Axis1: {self.calibration_data[1]['min']:.3f} to {self.calibration_data[1]['max']:.3f}",
                    True, (150, 255, 150))
                self.screen.blit(axis1_range, (650, y_pos + 36))

        # Exit and calibration instructions
        if self.calibration_active:
            exit_text = font_info.render("Button 2/S: Save | Button 3/C: Cancel | R: Reset | Button 1: Menu", True, (150, 150, 150))
        else:
            exit_text = font_info.render("Button 2/R: Start calibration | Button 1/SPACE: Return to menu", True, (150, 150, 150))
        self.screen.blit(exit_text, (615 - exit_text.get_width()//2, 888))

    def draw_hold_submenu(self):
        """Draw submenu for Hold That Value input type selection"""
        self.screen.fill((20, 20, 40))

        # Title
        title = self.font_large.render("Hold That Value", True, (200, 200, 200))
        self.screen.blit(title, (615 - title.get_width()//2, 96))

        # Instructions
        inst = self.font_small.render("Select input type to focus on", True, (150, 150, 150))
        self.screen.blit(inst, (615 - inst.get_width()//2, 216))

        # Options
        options = ["Steering Left", "Steering Right", "Throttle", "Brake", "Combined (Random)"]

        for i, option in enumerate(options):
            color = (255, 255, 100) if i == self.hold_submenu_selection else (200, 200, 200)
            text = self.font_medium.render(option, True, color)
            y_pos = 276 + (i * 68)

            # Highlight selected
            if i == self.hold_submenu_selection:
                pygame.draw.rect(self.screen, (80, 80, 0),
                               (180, y_pos - 12, 870, 68), 3)

            self.screen.blit(text, (615 - text.get_width()//2, y_pos))

        # Game info
        info = self.font_small.render(
            f"Hold target \u00b1{self.hold_tolerance:.0f}% for {self.hold_duration:.0f} seconds | 10 rounds",
            True, (200, 200, 200))
        self.screen.blit(info, (615 - info.get_width()//2, 780))

    def draw_settings(self):
        """Draw settings screen for test time"""
        self.screen.fill((20, 20, 40))

        # Title
        title = self.font_large.render("Test Settings", True, (200, 200, 200))
        self.screen.blit(title, (615 - title.get_width()//2, 120))

        # Test time setting
        time_text = self.font_medium.render(
            f"Time per target: {self.test_time:.1f} seconds",
            True, (255, 255, 100))
        self.screen.blit(time_text, (615 - time_text.get_width()//2, 300))

        # Instructions
        inst1 = self.font_small.render("UP/DOWN arrows or Button 2/3 to adjust time", True, (150, 150, 150))
        inst2 = self.font_small.render("Press button 1 or SPACE to start test", True, (150, 150, 150))
        inst3 = self.font_small.render("You'll have the countdown time to hit each target", True, (150, 150, 150))
        self.screen.blit(inst1, (615 - inst1.get_width()//2, 444))
        self.screen.blit(inst2, (615 - inst2.get_width()//2, 516))
        self.screen.blit(inst3, (615 - inst3.get_width()//2, 588))

        # Game info
        mode_names = {0: "Steering", 1: "Throttle", 2: "Brake"}
        mode_name = mode_names[self.mode]
        info = self.font_small.render(
            f"Mode: {mode_name} | Rounds: {self.total_rounds}",
            True, (200, 200, 200))
        self.screen.blit(info, (615 - info.get_width()//2, 720))

    def draw_playing(self, steering, brake, throttle):
        """Draw the test screen with countdown"""
        # Determine which value to use based on mode
        if self.mode == 0:
            current_value = steering
        elif self.mode == 1:
            current_value = throttle
        else:  # mode == 2
            current_value = brake

        self.screen.fill((20, 20, 40))

        # Round counter
        round_text = self.font_small.render(
            f"Round {self.round_num}/{self.total_rounds}",
            True, (200, 200, 200))
        self.screen.blit(round_text, (72, 48))

        # Mode and target
        if self.mode == 0:
            # Steering mode: show LEFT or RIGHT
            if self.target_value < 50:
                mode_name = "STEERING LEFT"
            else:
                mode_name = "STEERING RIGHT"
        elif self.mode == 1:
            mode_name = "THROTTLE"
        else:  # mode == 2
            mode_name = "BRAKE"

        mode_text = self.font_medium.render(mode_name, True, (255, 200, 0))
        self.screen.blit(mode_text, (615 - mode_text.get_width()//2, 180))

        target_text = self.font_large.render(f"Target: {self.target_value}%", True, (255, 255, 255))
        self.screen.blit(target_text, (615 - target_text.get_width()//2, 336))

        # Countdown timer
        elapsed = time.time() - self.round_start_time
        remaining = max(0, self.test_time - elapsed)

        timer_text = self.font_large.render(f"{remaining:.2f}s", True, (255, 255, 100))
        self.screen.blit(timer_text, (615 - timer_text.get_width()//2, 540))

        # Progress bar
        progress = elapsed / self.test_time
        progress_width = int(900 * min(1.0, progress))
        pygame.draw.rect(self.screen, (100, 100, 100), (165, 720, 900, 48))
        pygame.draw.rect(self.screen, (255, 200, 0), (165, 720, progress_width, 48))

        return current_value

    def draw_hold_playing(self, steering, brake, throttle):
        """Draw the hold-value test screen with visual feedback"""
        self.screen.fill((20, 20, 40))

        # Determine which value to use based on hold_input_type
        # 0=left, 1=right, 2=throttle, 3=brake, 4=combined
        if self.hold_input_type == 4:
            # Combined mode: randomly pick steering, throttle, or brake (NOT combined throttle+brake)
            if not hasattr(self, '_current_combined_type'):
                # First time or new round - pick random type
                self._current_combined_type = random.choice(['steering_left', 'steering_right', 'throttle', 'brake'])

            if self._current_combined_type == 'steering_left':
                steering_left = (50 - steering) * 2
                current_value = max(0, min(100, steering_left))
                control_label = "STEERING LEFT"
                control_color = (100, 200, 255)
            elif self._current_combined_type == 'steering_right':
                steering_right = (steering - 50) * 2
                current_value = max(0, min(100, steering_right))
                control_label = "STEERING RIGHT"
                control_color = (255, 200, 100)
            elif self._current_combined_type == 'throttle':
                current_value = throttle
                control_label = "THROTTLE"
                control_color = (100, 255, 100)
            else:  # brake
                current_value = brake
                control_label = "BRAKE"
                control_color = (255, 100, 100)
        else:
            # Single input type
            if self.hold_input_type == 0:  # Steering Left
                steering_left = (50 - steering) * 2
                current_value = max(0, min(100, steering_left))
                control_label = "STEERING LEFT"
                control_color = (100, 200, 255)
            elif self.hold_input_type == 1:  # Steering Right
                steering_right = (steering - 50) * 2
                current_value = max(0, min(100, steering_right))
                control_label = "STEERING RIGHT"
                control_color = (255, 200, 100)
            elif self.hold_input_type == 2:  # Throttle
                current_value = throttle
                control_label = "THROTTLE"
                control_color = (100, 255, 100)
            else:  # Brake
                current_value = brake
                control_label = "BRAKE"
                control_color = (255, 100, 100)

        # Round counter
        round_text = self.font_small.render(
            f"Round {self.round_num}/{self.total_rounds}",
            True, (200, 200, 200))
        self.screen.blit(round_text, (72, 48))

        # Control type label
        mode_text = self.font_medium.render(control_label, True, control_color)
        self.screen.blit(mode_text, (615 - mode_text.get_width()//2, 120))

        # Target value
        target_text = self.font_large.render(f"Hold: {self.hold_target}%", True, (255, 255, 255))
        self.screen.blit(target_text, (615 - target_text.get_width()//2, 216))

        # Current value with color coding
        difference = abs(current_value - self.hold_target)
        if difference <= self.hold_tolerance:
            current_color = (100, 255, 100)  # Green - in zone
        else:
            current_color = (255, 100, 100)  # Red - out of zone

        current_text = self.font_large.render(f"Current: {current_value:.1f}%", True, current_color)
        self.screen.blit(current_text, (615 - current_text.get_width()//2, 336))

        # Deviation display
        deviation_text = self.font_medium.render(
            f"Deviation: {difference:.1f}% (tolerance: \u00b1{self.hold_tolerance:.0f}%)",
            True, (200, 200, 200))
        self.screen.blit(deviation_text, (615 - deviation_text.get_width()//2, 456))

        # Visual tolerance band
        band_y = 540
        band_height = 120
        band_x = 165
        band_width = 900

        # Draw tolerance band background
        pygame.draw.rect(self.screen, (40, 40, 60), (band_x, band_y, band_width, band_height))

        # Draw target line
        target_x = band_x + int((self.hold_target / 100) * band_width)
        pygame.draw.line(self.screen, (255, 255, 255), (target_x, band_y), (target_x, band_y + band_height), 3)

        # Draw tolerance zone (green band)
        lower_bound = max(0, self.hold_target - self.hold_tolerance)
        upper_bound = min(100, self.hold_target + self.hold_tolerance)
        zone_x = band_x + int((lower_bound / 100) * band_width)
        zone_width = int(((upper_bound - lower_bound) / 100) * band_width)
        pygame.draw.rect(self.screen, (50, 100, 50), (zone_x, band_y, zone_width, band_height))

        # Draw current value indicator
        current_x = band_x + int((min(100, max(0, current_value)) / 100) * band_width)
        pygame.draw.circle(self.screen, current_color, (current_x, band_y + band_height // 2), 12)

        # Hold timer / progress
        if self.hold_start_time is not None:
            elapsed = time.time() - self.hold_start_time
            remaining = max(0, self.hold_duration - elapsed)
            progress = elapsed / self.hold_duration

            timer_text = self.font_large.render(f"Hold: {remaining:.2f}s", True, (100, 255, 100))
            self.screen.blit(timer_text, (615 - timer_text.get_width()//2, 696))

            # Progress bar for hold duration
            progress_width = int(900 * min(1.0, progress))
            pygame.draw.rect(self.screen, (100, 100, 100), (165, 828, 900, 48))
            pygame.draw.rect(self.screen, (100, 255, 100), (165, 828, progress_width, 48))
        else:
            # Not in zone yet - display time accumulating outside zone
            status_text = self.font_medium.render("Enter tolerance zone to start timer", True, (255, 200, 100))
            self.screen.blit(status_text, (615 - status_text.get_width()//2, 720))

        # Display time stats
        time_y = 780
        round_time_text = self.font_small.render(
            f"Round Time: {self.hold_round_time:.2f}s",
            True, (200, 200, 255))
        self.screen.blit(round_time_text, (180, time_y))

        cumulative_time_text = self.font_small.render(
            f"Cumulative: {self.hold_cumulative_time:.2f}s",
            True, (255, 200, 200))
        self.screen.blit(cumulative_time_text, (615, time_y))

        if len(self.hold_round_times) > 0:
            avg_time = sum(self.hold_round_times) / len(self.hold_round_times)
            avg_time_text = self.font_small.render(
                f"Avg: {avg_time:.2f}s",
                True, (200, 255, 200))
            self.screen.blit(avg_time_text, (900, time_y))

        return current_value, difference

    def draw_results(self):
        """Draw result of the current round"""
        self.screen.fill((20, 40, 80))

        if not self.results:
            return

        target, actual, difference, control_type = self.results[-1]

        # Title
        title = self.font_large.render(f"Round {self.round_num} Result", True, (255, 255, 100))
        self.screen.blit(title, (615 - title.get_width()//2, 120))

        # Control type label
        control_label = self.font_medium.render(f"Control: {control_type}", True, (150, 200, 255))
        self.screen.blit(control_label, (615 - control_label.get_width()//2, 216))

        # Target vs Actual
        target_text = self.font_medium.render(f"Target: {target}%", True, (200, 200, 200))
        actual_text = self.font_medium.render(f"Your Value: {actual:.1f}%", True, (255, 255, 255))
        diff_text = self.font_medium.render(f"Difference: {difference:.1f}%", True, (255, 100, 100))

        self.screen.blit(target_text, (615 - target_text.get_width()//2, 312))
        self.screen.blit(actual_text, (615 - actual_text.get_width()//2, 408))
        self.screen.blit(diff_text, (615 - diff_text.get_width()//2, 504))

        # Accuracy percentage (use normalized calculation)
        accuracy = self.calculate_accuracy(target, actual, difference)
        accuracy_color = (100, 255, 100) if accuracy > 50 else (255, 100, 100)
        accuracy_text = self.font_large.render(f"Accuracy: {accuracy:.1f}%", True, accuracy_color)
        self.screen.blit(accuracy_text, (615 - accuracy_text.get_width()//2, 624))

        # Next round message
        if self.round_num < self.total_rounds:
            next_text = self.font_small.render("Next round starting...", True, (200, 200, 200))
            self.screen.blit(next_text, (615 - next_text.get_width()//2, 780))

    def draw_final_results(self):
        """Draw final results screen with all outcomes"""
        self.screen.fill((20, 20, 40))

        # Title
        title = self.font_large.render("Test Complete!", True, (255, 255, 100))
        self.screen.blit(title, (615 - title.get_width()//2, 18))

        # Calculate total accuracy score using normalized calculation
        total_score = sum(self.calculate_accuracy(t, a, d) for t, a, d, c in self.results)
        avg_score = total_score / len(self.results) if self.results else 0

        score_text = self.font_medium.render(f"Average Accuracy: {avg_score:.1f}%", True, (100, 255, 100))
        self.screen.blit(score_text, (615 - score_text.get_width()//2, 96))

        # For hold mode, show time statistics
        if self.mode == 3 and len(self.hold_round_times) > 0:
            avg_time = sum(self.hold_round_times) / len(self.hold_round_times)
            time_stats = self.font_medium.render(
                f"Total Time: {self.hold_cumulative_time:.2f}s | Avg: {avg_time:.2f}s/round",
                True, (200, 200, 255))
            self.screen.blit(time_stats, (615 - time_stats.get_width()//2, 126))

        # Show results table (compact) - now includes control type and time for hold mode
        y_start = 156 if self.mode != 3 else 168
        if self.mode == 3:
            # Hold mode includes time column
            header = self.font_small.render("Rnd|Control   |Target|Actual|Diff |Time", True, (150, 150, 150))
        else:
            header = self.font_small.render("Rnd|Control   |Target|Actual|Diff", True, (150, 150, 150))
        self.screen.blit(header, (36, y_start))

        for i, (target, actual, difference, control_type) in enumerate(self.results, 1):
            # Abbreviate control types to fit
            control_abbrev = control_type.replace("Steering ", "S-")[:9]
            if self.mode == 3 and i <= len(self.hold_round_times):
                # Hold mode with time
                result_line = f" {i:2d} | {control_abbrev:9s} | {target:3d}% | {actual:5.1f}%|{difference:4.1f}%|{self.hold_round_times[i-1]:5.2f}s"
            else:
                result_line = f" {i:2d} | {control_abbrev:9s} | {target:3d}% | {actual:5.1f}%|{difference:4.1f}%"
            color = (100, 255, 100) if difference < 5 else (255, 255, 100) if difference < 10 else (255, 150, 150)
            result_text = self.font_small.render(result_line, True, color)
            self.screen.blit(result_text, (36, y_start + 26 + i * 26))

        # AI Analysis section (right side) - now with much more space
        ai_x = 624
        ai_title = self.font_medium.render("AI Analysis", True, (100, 200, 255))
        self.screen.blit(ai_title, (ai_x, y_start))

        if self.ai_analysis_loading:
            loading_text = self.font_small.render("Analyzing...", True, (200, 200, 200))
            self.screen.blit(loading_text, (ai_x, y_start + 60))
        elif self.ai_analysis_error:
            error_text = self.font_small.render(self.ai_analysis_error, True, (255, 100, 100))
            self.screen.blit(error_text, (ai_x, y_start + 60))
        elif self.ai_analysis:
            # Word wrap the analysis - now with much more width and height
            self._draw_wrapped_text(self.ai_analysis, ai_x, y_start + 60, 564, (200, 200, 200))
        else:
            no_ai = self.font_small.render("No API key configured", True, (150, 150, 150))
            self.screen.blit(no_ai, (ai_x, y_start + 60))

        # Restart message
        restart = self.font_small.render("Button 1 or SPACE: restart | ESC: quit", True, (200, 200, 200))
        self.screen.blit(restart, (615 - restart.get_width()//2, 882))

    def _draw_wrapped_text(self, text, x, y, max_width, color):
        """Draw text with word wrapping"""
        font = pygame.font.Font(None, 29)  # Scaled from 24 by 1.2
        words = text.split()
        lines = []
        current_line = []

        for word in words:
            current_line.append(word)
            test_line = ' '.join(current_line)
            if font.size(test_line)[0] > max_width:
                current_line.pop()
                lines.append(' '.join(current_line))
                current_line = [word]
        lines.append(' '.join(current_line))

        # Now display up to 31 lines to fit on the larger screen (26 * 1.2 = 31.2)
        for i, line in enumerate(lines[:31]):
            text_surface = font.render(line, True, color)
            self.screen.blit(text_surface, (x, y + i * 26))

    def run(self):
        """Main game loop"""
        running = True
        result_display_time = None

        while running:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False

                # Handle joystick button press to cycle through menu
                if event.type == pygame.JOYBUTTONDOWN:
                    # Track which button was pressed for calibration display
                    self.last_button_pressed = event.button

                    # Button 1 acts as selection (like SPACE)
                    if event.button == 1:
                        if self.state == "menu":
                            if self.menu_selection == 0:
                                # Calibration mode selected
                                self.state = "calibration"
                            elif self.menu_selection == 4:
                                # Hold That Value mode selected - go to submenu
                                self.mode = 3
                                self.state = "hold_submenu"
                            else:
                                # Training mode selected (subtract 1 since calibration is at index 0)
                                self.mode = self.menu_selection - 1
                                self.state = "settings"
                            # Reset manual selection when leaving menu
                            self.manual_menu_selection = False

                        elif self.state == "calibration":
                            # Return to menu from calibration
                            self.state = "menu"
                            self.manual_menu_selection = False

                        elif self.state == "hold_submenu":
                            # Input type selected, start hold-value mode
                            self.hold_input_type = self.hold_submenu_selection
                            self.state = "hold_playing"
                            self.start_hold_round()

                        elif self.state == "settings":
                            self.state = "playing"
                            self.start_new_round()

                        elif self.state == "final_results":
                            # Restart test
                            self.results = []
                            self.round_num = 0
                            self.round_details = []
                            self.session_start = None
                            self.ai_analysis = None
                            self.ai_analysis_error = None
                            # Reset hold mode time tracking
                            self.hold_cumulative_time = 0.0
                            self.hold_round_times = []
                            self.hold_round_time = 0.0
                            self.hold_round_time_accumulated = 0.0
                            self.state = "menu"
                            self.manual_menu_selection = False

                    # Button 2 increases timer, Button 3 decreases timer (in settings)
                    # In calibration: Button 2 = start/reset capture, Button 3 = cancel
                    # In hold submenu/playing: Button 2 = escape back to menu
                    elif event.button == 2:
                        if self.state == "settings":
                            self.test_time = min(10.0, self.test_time + 0.5)
                        elif self.state == "calibration":
                            if self.calibration_active:
                                # Save the calibration
                                self.save_calibration_to_global()
                                print(f"Calibration saved! Axis0: [{AXIS_CALIBRATION[0]['min']:.3f}, {AXIS_CALIBRATION[0]['max']:.3f}], Axis1: [{AXIS_CALIBRATION[1]['min']:.3f}, {AXIS_CALIBRATION[1]['max']:.3f}]")
                            else:
                                # Start calibration capture
                                self.reset_calibration_capture()
                        elif self.state == "menu":
                            # In menu, cycle through options
                            self.menu_selection = (self.menu_selection + 1) % 5
                            self.manual_menu_selection = True
                        elif self.state == "hold_submenu":
                            # Escape back to main menu
                            self.state = "menu"
                            self.manual_menu_selection = False
                        elif self.state == "hold_playing":
                            # Escape back to main menu
                            self.results = []
                            self.round_num = 0
                            self.round_details = []
                            self.session_start = None
                            # Reset hold mode time tracking
                            self.hold_cumulative_time = 0.0
                            self.hold_round_times = []
                            self.hold_round_time = 0.0
                            self.state = "menu"
                            self.manual_menu_selection = False

                    elif event.button == 3:
                        if self.state == "settings":
                            self.test_time = max(1.0, self.test_time - 0.5)
                        elif self.state == "calibration":
                            if self.calibration_active:
                                # Cancel calibration
                                self.calibration_active = False
                                print("Calibration cancelled")
                        elif self.state == "menu":
                            # In menu, cycle through options
                            self.menu_selection = (self.menu_selection + 1) % 5
                            self.manual_menu_selection = True
                        elif self.state == "hold_submenu":
                            # In hold submenu, cycle through input types
                            self.hold_submenu_selection = (self.hold_submenu_selection + 1) % 5

                    # All other buttons cycle through menu options
                    else:
                        if self.state == "menu":
                            # Any other button press cycles through menu options
                            self.menu_selection = (self.menu_selection + 1) % 5  # 0, 1, 2, 3, 4 then back to 0
                            self.manual_menu_selection = True  # Mark as manually selected
                        elif self.state == "hold_submenu":
                            # In hold submenu, cycle through input types
                            self.hold_submenu_selection = (self.hold_submenu_selection + 1) % 5

                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        running = False

                    elif event.key == pygame.K_SPACE:
                        if self.state == "menu":
                            if self.menu_selection == 0:
                                # Calibration mode selected
                                self.state = "calibration"
                            elif self.menu_selection == 4:
                                # Hold That Value mode selected - go to submenu
                                self.mode = 3
                                self.state = "hold_submenu"
                            else:
                                # Training mode selected (subtract 1 since calibration is at index 0)
                                self.mode = self.menu_selection - 1
                                self.state = "settings"
                            # Reset manual selection when leaving menu
                            self.manual_menu_selection = False

                        elif self.state == "calibration":
                            # Return to menu from calibration
                            self.state = "menu"
                            self.manual_menu_selection = False

                        elif self.state == "hold_submenu":
                            # Input type selected, start hold-value mode
                            self.hold_input_type = self.hold_submenu_selection
                            self.state = "hold_playing"
                            self.start_hold_round()

                        elif self.state == "settings":
                            self.state = "playing"
                            self.start_new_round()

                        elif self.state == "final_results":
                            # Restart test
                            self.results = []
                            self.round_num = 0
                            self.round_details = []
                            self.session_start = None
                            self.ai_analysis = None
                            self.ai_analysis_error = None
                            # Reset hold mode time tracking
                            self.hold_cumulative_time = 0.0
                            self.hold_round_times = []
                            self.hold_round_time = 0.0
                            self.hold_round_time_accumulated = 0.0
                            self.state = "menu"
                            self.manual_menu_selection = False

                    elif event.key == pygame.K_UP:
                        if self.state == "settings":
                            self.test_time = min(10.0, self.test_time + 0.5)

                    elif event.key == pygame.K_DOWN:
                        if self.state == "settings":
                            self.test_time = max(1.0, self.test_time - 0.5)

                    elif event.key == pygame.K_r and self.state == "calibration":
                        # R key to reset/start calibration
                        if self.calibration_active:
                            # If already active, reset it
                            self.reset_calibration_capture()
                        else:
                            # Start calibration capture
                            self.reset_calibration_capture()

                    elif event.key == pygame.K_s and self.state == "calibration":
                        # S key to save calibration
                        if self.calibration_active:
                            self.save_calibration_to_global()
                            print(f"Calibration saved! Axis0: [{AXIS_CALIBRATION[0]['min']:.3f}, {AXIS_CALIBRATION[0]['max']:.3f}], Axis1: [{AXIS_CALIBRATION[1]['min']:.3f}, {AXIS_CALIBRATION[1]['max']:.3f}]")

                    elif event.key == pygame.K_c and self.state == "calibration":
                        # C key to cancel calibration
                        if self.calibration_active:
                            self.calibration_active = False
                            print("Calibration cancelled")

            steering, brake, throttle = self.get_current_values()

            # State machine
            if self.state == "menu":
                self.draw_menu(steering, brake, throttle)

            elif self.state == "calibration":
                self.draw_calibration(steering, brake, throttle)

            elif self.state == "hold_submenu":
                self.draw_hold_submenu()

            elif self.state == "settings":
                self.draw_settings()

            elif self.state == "hold_playing":
                current_value, difference = self.draw_hold_playing(steering, brake, throttle)

                # Update round time display while outside the zone
                if not self.in_tolerance_zone and self.hold_round_start_time is not None:
                    # Current segment time
                    current_segment = time.time() - self.hold_round_start_time
                    # Display = accumulated previous attempts + current segment
                    self.hold_round_time = self.hold_round_time_accumulated + current_segment

                # Check if in tolerance zone
                if difference <= self.hold_tolerance:
                    if not self.in_tolerance_zone:
                        # Just entered the zone - finalize the round time
                        if self.hold_round_start_time is not None:
                            final_segment = time.time() - self.hold_round_start_time
                            # Add this final segment to accumulated
                            self.hold_round_time_accumulated += final_segment
                            # Set final round time
                            self.hold_round_time = self.hold_round_time_accumulated

                        # Store the time it took to enter the zone for this round
                        self.hold_round_times.append(self.hold_round_time)
                        # Add to total cumulative across all rounds
                        self.hold_cumulative_time += self.hold_round_time

                        # Start hold timer
                        self.hold_start_time = time.time()
                        self.in_tolerance_zone = True
                        # Stop accumulating round time while in zone
                        self.hold_round_start_time = None
                    else:
                        # Already in zone - check if held long enough
                        if self.hold_start_time is not None:
                            elapsed = time.time() - self.hold_start_time
                            if elapsed >= self.hold_duration:
                                # Success! Held for required duration
                                # Record result (use target as both target and actual since it was held successfully)
                                control_type = self._get_hold_control_type()
                                self.results.append((self.hold_target, current_value, difference, control_type))
                                self.record_hold_detail(self.hold_target, current_value, difference, True, self.hold_round_time)

                                # Move to next round or finish
                                if self.round_num < self.total_rounds:
                                    # Reset for next round
                                    if self.hold_input_type == 4:
                                        # Combined mode - pick new random type
                                        delattr(self, '_current_combined_type')
                                    self.start_hold_round()
                                else:
                                    # All rounds complete
                                    self.save_results_to_csv()
                                    self.start_ai_analysis()
                                    self.state = "final_results"
                else:
                    # Out of tolerance zone
                    if self.in_tolerance_zone:
                        # Just left the zone - undo what we stored and resume timing
                        # Remove the round time we just added
                        last_round_time = self.hold_round_times.pop()
                        # Remove from cumulative
                        self.hold_cumulative_time -= last_round_time
                        # Keep the accumulated time for this round (don't reset it!)
                        # hold_round_time_accumulated stays as is

                        # Resume the round timer for next attempt
                        self.hold_round_start_time = time.time()
                        self.hold_start_time = None
                        self.in_tolerance_zone = False

            elif self.state == "playing":
                # Check if time is up
                elapsed = time.time() - self.round_start_time
                if elapsed >= self.test_time:
                    # Time's up - get current value at end of timer
                    current_value = None
                    control_type = None
                    if self.mode == 0:
                        # Steering mode: convert to left/right values
                        if self.target_value < 50:
                            # Target is LEFT (0-50% range)
                            steering_left = (50 - steering) * 2
                            current_value = max(0, min(100, steering_left))
                            control_type = "Steering Left"
                        else:
                            # Target is RIGHT (50-100% range)
                            steering_right = (steering - 50) * 2
                            current_value = max(0, min(100, steering_right))
                            control_type = "Steering Right"
                    elif self.mode == 1:
                        # Throttle mode
                        current_value = throttle
                        control_type = "Throttle"
                    else:  # mode == 2
                        # Brake mode
                        current_value = brake
                        control_type = "Brake"

                    # Record the final value at end of timer
                    difference = abs(current_value - self.target_value)
                    self.results.append((self.target_value, current_value, difference, control_type))

                    # Record detailed info for CSV
                    self.record_round_detail(self.target_value, current_value, difference)

                    self.state = "results"
                    result_display_time = time.time()
                else:
                    self.draw_playing(steering, brake, throttle)

            elif self.state == "results":
                self.draw_results()

                # Auto-advance to next round or final results after 2 seconds
                if result_display_time and time.time() - result_display_time > 2.0:
                    if self.round_num < self.total_rounds:
                        self.state = "playing"
                        self.start_new_round()
                    else:
                        # Save results to CSV before showing final results
                        self.save_results_to_csv()
                        # Start AI analysis in background
                        self.start_ai_analysis()
                        self.state = "final_results"

            elif self.state == "final_results":
                self.draw_final_results()

            pygame.display.flip()
            self.clock.tick(60)  # 60 FPS

        pygame.quit()

if __name__ == "__main__":
    game = RCReactionGame()
    game.run()