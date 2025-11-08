import cv2
import numpy as np
import time
import mediapipe as mp

# Initialize OpenCV capture
cap = cv2.VideoCapture(0)
cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

# MediaPipe Hands setup
mp_hands = mp.solutions.hands
mp_drawing = mp.solutions.drawing_utils
hands = mp_hands.Hands(
    static_image_mode=False,
    max_num_hands=1,
    min_detection_confidence=0.6,
    min_tracking_confidence=0.6
)

# Swipe detection state variables
positions = []
last_gesture_time = 0
prev_frame = None
tracking = False
start_pos = None
start_time = 0

# Hand state variable
hand_state = "UNKNOWN"  # "OPEN" or "CLOSED"


# ============================================================
# NEW FUNCTION: Detect open or closed hand
# ============================================================
def get_hand_state():
    """
    Detects if the hand is open or closed using MediaPipe.
    Returns:
        4 = Open hand
        5 = Closed fist
        None = No hand detected
    """
    global hand_state

    ret, frame = cap.read()
    if not ret:
        return None

    frame = cv2.flip(frame, 1)
    frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    results = hands.process(frame_rgb)

    if not results.multi_hand_landmarks:
        hand_state = "NO HAND"
        cv2.putText(frame, "Hand: None", (10, 60),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)
        cv2.imshow("Hand State Detection", frame)
        cv2.waitKey(1)
        return None

    for hand_landmarks in results.multi_hand_landmarks:
        lm = hand_landmarks.landmark
        h, w, _ = frame.shape
        landmarks = [(int(lm[i].x * w), int(lm[i].y * h)) for i in range(21)]

        fingers = []
        # Index, middle, ring, pinky
        if landmarks[8][1] < landmarks[6][1]: fingers.append(1)
        if landmarks[12][1] < landmarks[10][1]: fingers.append(1)
        if landmarks[16][1] < landmarks[14][1]: fingers.append(1)
        if landmarks[20][1] < landmarks[18][1]: fingers.append(1)

        # Thumb (simplified logic)
        if landmarks[4][0] > landmarks[3][0]:
            fingers.append(1)
        else:
            fingers.append(0)

        if sum(fingers) >= 3:
            hand_state = "OPEN"
            code = 4
        else:
            hand_state = "CLOSED"
            code = 5

        mp_drawing.draw_landmarks(frame, hand_landmarks, mp_hands.HAND_CONNECTIONS)

        cv2.putText(frame, f"Hand: {hand_state}", (10, 60),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8,
                    (0, 255, 0) if hand_state == "OPEN" else (0, 0, 255), 2)
        cv2.imshow("Hand State Detection", frame)
        cv2.waitKey(1)

        return code  # Return immediately for one hand


# ============================================================
# SWIPE DETECTION (same as before, but now only 0–3)
# ============================================================
def get_swipe():
    """
    Detects swipe gestures (Right/Left/Up/Down)
    Returns:
        0 = Right
        1 = Left
        2 = Up
        3 = Down
        None = No swipe
    """
    global positions, last_gesture_time, prev_frame, tracking, start_pos, start_time

    ret, frame = cap.read()
    if not ret:
        return None

    frame = cv2.flip(frame, 1)
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    gray = cv2.GaussianBlur(gray, (21, 21), 0)

    swipe = None
    current_time = time.time()

    if prev_frame is not None:
        diff = cv2.absdiff(prev_frame, gray)
        thresh = cv2.threshold(diff, 25, 255, cv2.THRESH_BINARY)[1]
        kernel = np.ones((5, 5), np.uint8)
        thresh = cv2.morphologyEx(thresh, cv2.MORPH_CLOSE, kernel)
        thresh = cv2.morphologyEx(thresh, cv2.MORPH_OPEN, kernel)
        contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        if contours:
            large_contours = [c for c in contours if cv2.contourArea(c) > 2000]
            if large_contours:
                c = max(large_contours, key=cv2.contourArea)
                M = cv2.moments(c)
                if M["m00"] != 0:
                    x = int(M["m10"] / M["m00"])
                    y = int(M["m01"] / M["m00"])
                    x_box, y_box, w_box, h_box = cv2.boundingRect(c)
                    cv2.rectangle(frame, (x_box, y_box), (x_box + w_box, y_box + h_box), (0, 255, 0), 2)
                    cv2.circle(frame, (x, y), 8, (0, 0, 255), -1)

                    if not tracking:
                        start_pos = (x, y)
                        start_time = current_time
                        tracking = True
                        positions = [(x, y)]
                    else:
                        positions.append((x, y))
                        if len(positions) > 12:
                            positions.pop(0)
                        for i in range(1, len(positions)):
                            cv2.line(frame, positions[i-1], positions[i], (255, 0, 255), 2)

                        dx = x - start_pos[0]
                        dy = y - start_pos[1]
                        distance = np.sqrt(dx**2 + dy**2)
                        time_elapsed = current_time - start_time

                        if distance > 100 and 0.2 < time_elapsed < 1.0:
                            if current_time - last_gesture_time > 1.5:
                                abs_dx = abs(dx)
                                abs_dy = abs(dy)
                                if abs_dx > abs_dy * 1.5 and abs_dx > 80:
                                    swipe = 0 if dx > 0 else 1
                                elif abs_dy > abs_dx * 1.5 and abs_dy > 80:
                                    swipe = 2 if dy < 0 else 3
                                if swipe is not None:
                                    last_gesture_time = current_time
                                    tracking = False
                                    positions = []
                        elif time_elapsed > 1.5:
                            tracking = False
                            positions = []

    prev_frame = gray

    status = "TRACKING" if tracking else "READY"
    cv2.putText(frame, f"Status: {status}", (10, 30),
                cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
    cv2.imshow("Swipe Detection", frame)
    cv2.waitKey(1)

    return swipe


# ============================================================
# CLEANUP FUNCTION
# ============================================================
def cleanup():
    cap.release()
    cv2.destroyAllWindows()


# ============================================================
# MAIN PROGRAM LOOP
# ============================================================
if __name__ == "__main__":
    print("Gestures:")
    print("Swipe: 0=Right, 1=Left, 2=Up, 3=Down")
    print("Hand: 4=Open Hand, 5=Closed Fist")
    print("Press Ctrl+C to quit.")

    try:
        while True:
            swipe_result = get_swipe()
            hand_result = get_hand_state()

            if swipe_result is not None:
                names = ["Right", "Left", "Up", "Down"]
                print(f"✓ Swipe: {swipe_result} - {names[swipe_result]}")

            if hand_result is not None:
                names = ["Right", "Left", "Up", "Down", "Open Hand", "Closed Fist"]
                print(f"✓ Hand: {hand_result} - {names[hand_result]}")
    except KeyboardInterrupt:
        cleanup()
