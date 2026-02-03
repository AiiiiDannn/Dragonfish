"""
Project:    Final 1.2
Type:       spike, python, slot 0
Last saved: 2026-02-03T04:43:29.738Z
Format: .llsp3 --> .py
"""

from hub import port
import motor_pair
import distance_sensor
import color_sensor
import random
import runloop
import color
import motor
import math
from app import sound


# Initialize hardware
motor_pair.pair(motor_pair.PAIR_1, port.F, port.E)
distance_sensor.distance(port.B)
color_sensor.color(port.A)
# motor.run_for_degrees(port.D, 60, 200) # Move upwards with 60, downwards with -60

# States
STATE_WAIT = "wait"
STATE_EXPLORE = "explore"
STATE_RUNAWAY = "runaway"
STATE_PREY = "prey"

# Constants
THRESHOLD_LOW = 5  # Hungry threshold
THRESHOLD_HIGH = 10  # Full threshold

# Initial state
current_state = STATE_WAIT
prior_state = "x"
# current_state = STATE_EXPLORE
satiety_score = 0  # Initialize satiety score
current_fish = -1

# Fish size values based on detected color (sensor returns numbers)
fish_rewards = {
    # 0: 0,    # Black: No fish
    1: 3,  # Purple: Neutral fish
    7: 0,  # Yellow: Large predator (shark), no reward, triggers run away
    6: 2,  # Green: Small fish
    3: 2,  # Dark blue: Small fish
    4: 2,  # Light blue: Small fish
    9: 2,  # Red: Small fish
    10: 1,  # White: Very small fish
}


def check_probability(score):
    """
    Scale the score into a range between 0 and 1 using a softmax-inspired function.
    """
    delta = (score - THRESHOLD_LOW) / (THRESHOLD_HIGH - THRESHOLD_LOW)
    probability = 1 / (
        1 + math.exp(10 * (delta - 0.5))
    )  # Sharp transition around mid-threshold
    return probability


def should_prey():
    """
    Decide whether the dragonfish should prey based on satiety score.
    """
    if satiety_score < THRESHOLD_LOW:
        probability = 1  # High probability to prey when hungry
    elif satiety_score > THRESHOLD_HIGH:
        probability = 0.0  # No prey if full
    else:
        probability = check_probability(satiety_score)  # Intermediate range

    # Decide based on probability
    decision = random.random() < probability
    print(
        "Decision to prey: %s (Probability: %.2f)"
        % ("Yes" if decision else "No", probability)
    )
    return decision


def update_satiety(color):
    """
    Update satiety score based on the detected fish size.
    """
    global satiety_score, current_state
    if color in fish_rewards:
        satiety_score += fish_rewards[color]
        print("Satiety updated. Current score: %.2f" % satiety_score)

        # Check if satiety exceeds the high threshold
        if satiety_score > THRESHOLD_HIGH:
            current_state = STATE_EXPLORE
            print("Dragonfish is full. Switching to STATE_EXPLORE.")
    else:
        print("Unknown fish color (%d). No update." % color)


async def initialize_robot():
    """
    Initial setup: stop the robot and close its mouth before starting behaviors.
    """
    print("Initializing robot...")
    motor_pair.stop(motor_pair.PAIR_1)  # Ensure the robot is stationary
    motor.run_for_degrees(port.D, -120, 100)  # Close mouth
    print("Robot initialized: stationary and mouth closed.")
    await runloop.sleep_ms(3000)  # Pause briefly before starting


async def wait():
    """
    Wait behavior for when the robot is hungry.
    The robot performs a waltz-like movement while its mouth alternates between opening and closing,
    waiting for prey to appear.
    """
    global current_state, current_fish, prior_state

    if prior_state != "x":
        motor.run_for_degrees(port.D, -60, 100)  # Close mouth
        await runloop.sleep_ms(3000)
        motor.run_for_degrees(port.D, 40, 100)
        await runloop.sleep_ms(3000)

    print("Waiting... Performing waltz movements.")

    # Define movements for the waltz steps
    waltz_steps = [
        (100, 50),  # Step 1
        (50, 125),  # Step 2
        (50, 25),  # Step 3
        (-100, -50),  # Step 4
        (-50, -125),  # Step 5
        (-50, -25),  # Step 6
        (50, 100),  # Step 7
        (125, 50),  # Step 8
        (25, 50),  # Step 9
        (-50, -100),  # Step 10
        (-125, -50),  # Step 11
        (-25, -50),  # Step 12
    ]

    # Perform the waltz steps with synchronized mouth movement
    mouth_open = True  # Track whether the mouth should open or close

    for step_index, (left_speed, right_speed) in enumerate(waltz_steps):
        # Check for prey colors during the dance
        detected_color = color_sensor.color(port.A)
        if (detected_color in fish_rewards) and detected_color != 7:
            motor_pair.stop(motor_pair.PAIR_1)
            await runloop.sleep_ms(500)

            if should_prey():
                print("Detected fish: %d. Switching to STATE_PREY." % detected_color)
                current_state = STATE_PREY
                current_fish = detected_color
                return
            else:
                motor_pair.move_for_degrees(motor_pair.PAIR_1, 30, -50)
                await runloop.sleep_ms(2000)
                motor_pair.move_for_degrees(motor_pair.PAIR_1, 30, 50)
                await runloop.sleep_ms(2000)
                sound.play("Ocean Wave", 100, 0, 0)
                print("Dragonfish doesn't want to eat for now. Keep waiting")
                motor.run_for_degrees(port.D, 150, 100)  # Close mouth
                await runloop.sleep_ms(3000)  # Pause briefly before starting
                motor.run_for_degrees(port.D, -120, 100)  # Close mouth
                await runloop.sleep_ms(3000)  # Pause briefly before starting
                print("Robot reset to original mouth position")
                current_state = STATE_WAIT
                return
        elif detected_color == 7:
            prior_state = current_state
            current_state = STATE_RUNAWAY
            return

        # Start body movement
        motor_pair.move_tank(motor_pair.PAIR_1, left_speed, right_speed)
        print(
            "Waltzing Step %d - Left speed: %d, Right speed: %d"
            % (step_index + 1, left_speed, right_speed)
        )

        # Control mouth movement: open or close based on the current step
        if mouth_open:
            motor.run_for_degrees(port.D, 40, 50)  # Open mouth
            print("Mouth opened on step %d." % (step_index + 1))
        else:
            motor.run_for_degrees(port.D, -40, 50)  # Close mouth
            print("Mouth closed on step %d." % (step_index + 1))

        # Alternate mouth state for the next step
        mouth_open = not mouth_open

        # Ensure the robot moves for a fixed time before the next step
        await runloop.sleep_ms(1500)

    # Stop the robot after completing the waltz
    motor_pair.stop(motor_pair.PAIR_1)
    print("Waltz complete. Waiting for prey...")


async def explore():
    """
    Exploration behavior with obstacle avoidance and interruptible color detection.
    The robot moves randomly, adjusts speed to turn away when an obstacle is detected,
    and checks frequently for yellow color to immediately switch to STATE_RUNAWAY.
    """
    global current_state, current_fish, prior_state, satiety_score

    print("Exploring...")

    for _ in range(10):  # Perform a series of smaller movements for frequent checks
        # Check for predator (yellow color) dynamically
        detected_color = color_sensor.color(port.A)
        if detected_color == 7:
            print("Large animal detected! Switching to STATE_RUNAWAY.")
            motor_pair.stop(motor_pair.PAIR_1)  # Stop immediately
            prior_state = current_state
            current_state = STATE_RUNAWAY
            return  # Exit exploration to handle the runaway behavior

        # Check the distance in front of the robot
        distance = distance_sensor.distance(port.B)
        if distance is None:
            distance = 1000  # Default to a large value if no reading

        print("Distance detected: %d" % distance)

        if 0 < distance <= 300:
            # Obstacle detected, calculate speed adjustment
            print("Obstacle detected! Adjusting speed to turn away.")

            # Compute the adjustment factor based on distance
            adjustment = int((300 - distance) / 2)

            # Random base speeds ensuring non-zero minimum values
            base_left_speed = random.randint(150, 300)  # Minimum speed of 150
            base_right_speed = random.randint(150, 300)  # Minimum speed of 150

            # Apply adjustment to make the robot turn
            left_speed = max(
                150, min(300, base_left_speed - adjustment)
            )  # Ensure bounds [150, 300]
            right_speed = max(
                150, min(300, base_right_speed + adjustment)
            )  # Ensure bounds [150, 300]

            motor_pair.move_tank(motor_pair.PAIR_1, left_speed, right_speed)
            print(
                "Turning - Left speed: %d, Right speed: %d" % (left_speed, right_speed)
            )

            await runloop.sleep_ms(
                500
            )  # Adjust movement for 0.5 seconds to allow frequent checks
        else:
            # No obstacle detected, explore normally
            forward_duration = 3000
            left_speed = random.randint(
                150, 300
            )  # Random speed for the left wheel (minimum 150)
            right_speed = random.randint(
                150, 300
            )  # Random speed for the right wheel (minimum 150)

            motor_pair.move_tank(motor_pair.PAIR_1, left_speed, right_speed)
            print(
                "Exploring - Left speed: %d, Right speed: %d"
                % (left_speed, right_speed)
            )

            await runloop.sleep_ms(forward_duration)

    # Stop briefly before the next set of random movements
    print("Pausing...")
    motor_pair.stop(motor_pair.PAIR_1)
    await runloop.sleep_ms(500)  # Pause for 0.5 second

    satiety_score -= 1
    print("Current satiety score: %i." % satiety_score)

    if satiety_score <= 5:
        prior_state = current_state
        current_state = STATE_WAIT
        return


async def runaway():
    """
    Runaway behavior.
    The robot turns sharply (or 360°) and moves away for 2-3 seconds before switching back to exploration.
    """
    global current_state, satiety_score, prior_state

    print("Running away from predator!")

    # Sharp turn (randomly left or right)
    turn_direction = random.choice([-1, 1])  # -1 for left, 1 for right
    motor_pair.move_tank(
        motor_pair.PAIR_1, turn_direction * 300, -turn_direction * 300
    )  # Sharp turn
    print("Turning sharply in direction: %d" % turn_direction)
    await runloop.sleep_ms(1000)  # Sharp turn for 1 second

    # Move away for 2-3 seconds
    forward_speed = int(500)  # Move away at a higher speed
    motor_pair.move_tank(motor_pair.PAIR_1, forward_speed, forward_speed)
    print("Running away at speed: %d" % forward_speed)
    await runloop.sleep_ms(random.randint(2000, 3000))  # Move for 2-3 seconds

    # Stop briefly before returning to exploration
    motor_pair.stop(motor_pair.PAIR_1)
    await runloop.sleep_ms(1000)  # Pause for 1 second

    satiety_score -= 2
    if satiety_score <= 0:
        satiety_score = 0

    print("Current satiety score: %i." % satiety_score)

    # Switch back to exploration after running away
    if satiety_score <= 5:
        prior_state = current_state
        current_state = STATE_WAIT
    elif prior_state == STATE_EXPLORE:
        current_state = STATE_EXPLORE
        print("Switching back to STATE_EXPLORE.")
    elif prior_state == STATE_WAIT:
        current_state = STATE_WAIT
        print("Switching back to STATE_WAIT.")


async def prey():
    """
    Prey behavior.
    The robot immediately stops, opens its mouth, quickly closes it to simulate catching prey,
    waits for 5 seconds to simulate eating, and then opens its mouth again to show the prey has been eaten.
    """
    global current_state

    print("Prey detected! Starting feeding behavior.")

    # Stop the robot immediately
    motor_pair.stop(motor_pair.PAIR_1)
    await runloop.sleep_ms(1000)

    # Open mouth to prepare for eating
    motor.run_for_degrees(port.D, 70, 100)  # Mouth opens
    print("Mouth opened to catch prey.")
    await runloop.sleep_ms(1000)

    # Quickly close mouth to simulate catching prey
    motor.run_for_degrees(port.D, -150, 150)  # Mouth closes
    print("Mouth closed, prey caught.")
    await runloop.sleep_ms(2000)

    # Wait for 5 seconds to simulate eating
    print("Eating prey... Waiting for 5 seconds.")
    await runloop.sleep_ms(5000)

    # Open mouth again to indicate prey has been eaten
    motor.run_for_degrees(port.D, 40, 100)  # Mouth opens
    print("Mouth opened, prey has been eaten.")
    update_satiety(current_fish)
    print("Current satiety score: %i." % satiety_score)
    await runloop.sleep_ms(3000)

    # Decide which state is the next
    if satiety_score >= 10:
        current_state = STATE_EXPLORE
        print("Dragonfish is full. Switching to STATE_EXPLORE")
    else:
        current_state = STATE_WAIT
        print("Switching back to STATE_WAIT.")


async def main():
    """
    Main loop for the robot.
    Continuously switches between STATE_EXPLORE and STATE_RUNAWAY,
    while handling obstacle avoidance and interruptible color detection.
    """
    global current_state

    await initialize_robot()

    while True:
        if current_state == STATE_WAIT:
            await wait()
        elif current_state == STATE_RUNAWAY:
            await runaway()
        elif current_state == STATE_PREY:
            await prey()
        elif current_state == STATE_EXPLORE:
            await explore()


# Run the main loop
runloop.run(main())
