import cv2
import numpy as np
import time

# Initialize
cap = cv2.VideoCapture(0)
cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

positions = []
last_gesture_time = 0
prev_frame = None
tracking = False
start_pos = None
start_time = 0

def get_swipe():
    """
    Call this function repeatedly in a loop.
    Returns:
        0 for right swipe
        1 for left swipe
        2 for up swipe
        3 for down swipe
        None for no swipe
    """
    global positions, last_gesture_time, prev_frame, tracking, start_pos, start_time
    
    ret, frame = cap.read()
    if not ret:
        return None
    
    frame = cv2.flip(frame, 1)
    h, w, _ = frame.shape
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    gray = cv2.GaussianBlur(gray, (21, 21), 0)
    
    swipe = None
    current_time = time.time()
    
    if prev_frame is not None:
        # Find motion
        diff = cv2.absdiff(prev_frame, gray)
        thresh = cv2.threshold(diff, 25, 255, cv2.THRESH_BINARY)[1]
        
        # Morphological operations to clean up noise
        kernel = np.ones((5, 5), np.uint8)
        thresh = cv2.morphologyEx(thresh, cv2.MORPH_CLOSE, kernel)
        thresh = cv2.morphologyEx(thresh, cv2.MORPH_OPEN, kernel)
        
        contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        if contours:
            # Filter small contours
            large_contours = [c for c in contours if cv2.contourArea(c) > 2000]
            
            if large_contours:
                c = max(large_contours, key=cv2.contourArea)
                M = cv2.moments(c)
                
                if M["m00"] != 0:
                    x = int(M["m10"] / M["m00"])
                    y = int(M["m01"] / M["m00"])
                    
                    # Draw bounding box
                    x_box, y_box, w_box, h_box = cv2.boundingRect(c)
                    cv2.rectangle(frame, (x_box, y_box), (x_box + w_box, y_box + h_box), (0, 255, 0), 2)
                    cv2.circle(frame, (x, y), 8, (0, 0, 255), -1)
                    
                    # Start tracking
                    if not tracking:
                        start_pos = (x, y)
                        start_time = current_time
                        tracking = True
                        positions = [(x, y)]
                    else:
                        positions.append((x, y))
                        
                        # Keep last 12 positions
                        if len(positions) > 12:
                            positions.pop(0)
                        
                        # Draw trajectory
                        for i in range(1, len(positions)):
                            cv2.line(frame, positions[i-1], positions[i], (255, 0, 255), 2)
                        
                        # Calculate movement
                        dx = x - start_pos[0]
                        dy = y - start_pos[1]
                        distance = np.sqrt(dx**2 + dy**2)
                        time_elapsed = current_time - start_time
                        
                        # Detect gesture
                        if distance > 100 and time_elapsed > 0.2 and time_elapsed < 1.0:
                            if current_time - last_gesture_time > 1.5:
                                
                                # Determine direction - check which axis has more movement
                                abs_dx = abs(dx)
                                abs_dy = abs(dy)
                                
                                # Require significant movement in dominant direction
                                if abs_dx > abs_dy * 1.5 and abs_dx > 80:
                                    # Horizontal movement
                                    if dx > 0:
                                        swipe = 0  # Right
                                        cv2.putText(frame, "RIGHT", (150, 100), 
                                                  cv2.FONT_HERSHEY_SIMPLEX, 2, (0, 0, 255), 4)
                                    else:
                                        swipe = 1  # Left
                                        cv2.putText(frame, "LEFT", (150, 100), 
                                                  cv2.FONT_HERSHEY_SIMPLEX, 2, (255, 0, 0), 4)
                                    
                                    tracking = False
                                    positions = []
                                    last_gesture_time = current_time
                                    
                                elif abs_dy > abs_dx * 1.5 and abs_dy > 80:
                                    # Vertical movement
                                    if dy < 0:
                                        swipe = 2  # Up
                                        cv2.putText(frame, "UP", (150, 100), 
                                                  cv2.FONT_HERSHEY_SIMPLEX, 2, (0, 255, 0), 4)
                                    else:
                                        swipe = 3  # Down
                                        cv2.putText(frame, "DOWN", (150, 100), 
                                                  cv2.FONT_HERSHEY_SIMPLEX, 2, (0, 255, 255), 4)
                                    
                                    tracking = False
                                    positions = []
                                    last_gesture_time = current_time
                        
                        # Reset if too long
                        elif time_elapsed > 1.5:
                            tracking = False
                            positions = []
            else:
                tracking = False
                positions = []
        else:
            tracking = False
            positions = []
    
    prev_frame = gray
    
    # Display instructions
    status = "TRACKING" if tracking else "READY"
    color = (0, 255, 0) if tracking else (255, 255, 255)
    cv2.putText(frame, f"Status: {status}", (10, 30), 
               cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)
    cv2.putText(frame, "0=Right 1=Left 2=Up 3=Down", (10, 460), 
               cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
    
    # Draw center guide
    cv2.line(frame, (w//2, 0), (w//2, h), (100, 100, 100), 1)
    cv2.line(frame, (0, h//2), (w, h//2), (100, 100, 100), 1)
    
    cv2.imshow('Swipe Detection', frame)
    cv2.waitKey(1)
    
    return swipe

def cleanup():
    """Call this when done"""
    cap.release()
    cv2.destroyAllWindows()


# Example usage
if __name__ == "__main__":
    print("Improved Swipe Detection: 0=Right, 1=Left, 2=Up, 3=Down")
    print("Make clear, deliberate swipes")
    print("Press Ctrl+C to quit")
    
    try:
        while True:
            result = get_swipe()
            if result is not None:
                directions = ["Right", "Left", "Up", "Down"]
                print(f"✓ {result} - {directions[result]}")
    except KeyboardInterrupt:
        print("\nStopping...")
    finally:
        cleanup()