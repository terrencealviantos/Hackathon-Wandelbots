import cv2
import numpy as np
import time

# Initialize
cap = cv2.VideoCapture(0)
positions = []
last_time = time.time()
prev_frame = None

def get_swipe():
    """
    Call this function repeatedly in a loop.
    Returns:
        0 for right swipe
        1 for left swipe
        None for no swipe
    """
    global positions, last_time, prev_frame
    
    ret, frame = cap.read()
    if not ret:
        return None
    
    frame = cv2.flip(frame, 1)
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    gray = cv2.GaussianBlur(gray, (21, 21), 0)
    
    swipe = None
    
    if prev_frame is not None:
        diff = cv2.absdiff(prev_frame, gray)
        thresh = cv2.threshold(diff, 30, 255, cv2.THRESH_BINARY)[1]
        
        contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        if contours:
            c = max(contours, key=cv2.contourArea)
            if cv2.contourArea(c) > 3000:
                M = cv2.moments(c)
                if M["m00"] != 0:
                    x = int(M["m10"] / M["m00"])
                    y = int(M["m01"] / M["m00"])
                    
                    cv2.circle(frame, (x, y), 10, (0, 255, 0), -1)
                    
                    positions.append(x)
                    if len(positions) > 10:
                        positions.pop(0)
                    
                    if len(positions) == 10:
                        start = positions[0]
                        end = positions[-1]
                        diff = end - start
                        
                        current_time = time.time()
                        if abs(diff) > 120 and current_time - last_time > 1:
                            if diff > 0:
                                swipe = 0  # Right
                                cv2.putText(frame, "RIGHT", (200, 200), cv2.FONT_HERSHEY_SIMPLEX, 3, (0, 0, 255), 5)
                            else:
                                swipe = 1  # Left
                                cv2.putText(frame, "LEFT", (200, 200), cv2.FONT_HERSHEY_SIMPLEX, 3, (0, 255, 0), 5)
                            
                            positions = []
                            last_time = current_time
        else:
            positions = []
    
    prev_frame = gray
    
    cv2.imshow('Swipe Detection', frame)
    cv2.waitKey(1)
    
    return swipe

def cleanup():
    """Call this when done"""
    cap.release()
    cv2.destroyAllWindows()


# # Example usage
# if __name__ == "__main__":
#     print("Swipe Detection: 0 = Right, 1 = Left")
#     print("Press Ctrl+C to quit")
    
#     try:
#         while True:
#             result = get_swipe()
#             if result is not None:
#                 print(f"Swipe detected: {result}")
#     except KeyboardInterrupt:
#         print("\nStopping...")
#     finally:
#         cleanup()

# import cv2
# import mediapipe as mp
# import time

# # Initialize once
# mp_hands = mp.solutions.hands
# hands = mp_hands.Hands(min_detection_confidence=0.7, min_tracking_confidence=0.5)
# mp_draw = mp.solutions.drawing_utils
# cap = cv2.VideoCapture(0)

# # State variables
# positions = []
# last_time = time.time()

# def get_swipe():
#     """
#     Call this function repeatedly in a loop.
#     Returns:
#         0 for right swipe
#         1 for left swipe
#         None for no swipe
#     """
#     global positions, last_time
    
#     ret, frame = cap.read()
#     if not ret:
#         return None
    
#     frame = cv2.flip(frame, 1)
#     rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
#     results = hands.process(rgb)
    
#     swipe = None
    
#     if results.multi_hand_landmarks:
#         for hand_landmarks in results.multi_hand_landmarks:
#             mp_draw.draw_landmarks(frame, hand_landmarks, mp_hands.HAND_CONNECTIONS)
            
#             wrist = hand_landmarks.landmark[9]
#             h, w, _ = frame.shape
#             x = int(wrist.x * w)
            
#             positions.append(x)
#             if len(positions) > 10:
#                 positions.pop(0)
            
#             if len(positions) == 10:
#                 start = positions[0]
#                 end = positions[-1]
#                 diff = end - start
                
#                 current_time = time.time()
#                 if abs(diff) > 120 and current_time - last_time > 1:
#                     if diff > 0:
#                         swipe = 0  # Right
#                         cv2.putText(frame, "RIGHT", (200, 200), cv2.FONT_HERSHEY_SIMPLEX, 3, (0, 0, 255), 5)
#                     else:
#                         swipe = 1  # Left
#                         cv2.putText(frame, "LEFT", (200, 200), cv2.FONT_HERSHEY_SIMPLEX, 3, (0, 255, 0), 5)
                    
#                     positions = []
#                     last_time = current_time
#     else:
#         positions = []
    
#     cv2.imshow('Swipe Detection', frame)
#     cv2.waitKey(1)
    
#     return swipe

# def cleanup():
#     """Call this when done"""
#     cap.release()
#     cv2.destroyAllWindows()
#     hands.close()


# # Example usage
# if __name__ == "__main__":
#     print("Swipe Detection: 0 = Right, 1 = Left")
#     print("Press Ctrl+C to quit")
    
#     try:
#         while True:
#             result = get_swipe()
#             if result is not None:
#                 print(f"Swipe detected: {result}")
#     except KeyboardInterrupt:
#         print("\nStopping...")
#     finally:
#         cleanup()