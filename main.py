import cv2
import time
import glob
import os
from emailing import send_email
from threading import Thread

# ---------------------------------------------------------------------------
# STEP 1: INITIAL SETUP AND GLOBAL VARIABLES
# ---------------------------------------------------------------------------

# Initialize the webcam.
#   cv2.VideoCapture(0) attempts to open the first available camera device.
#   Use 1 (or higher) if you have an external USB camera.
#   The 'video' object lets us read continuous frames from the webcam.
video = cv2.VideoCapture(0)

# Give the camera sensor one second to adjust to lighting before capturing frames.
# Without this pause, the first few frames may be dark or blank.
time.sleep(1)

# 'first_frame' will hold the first image captured by the webcam.
# This serves as a reference (baseline) image for detecting motion.
first_frame = None

# 'status_list' keeps track of whether motion is detected in consecutive frames.
# Example pattern: [0, 1] means motion just started, [1, 0] means motion just stopped.
status_list = []

# 'count' is used to assign unique filenames to captured frames.
count = 1

# 'image_with_object' will store the path of the representative frame
# (one image from the motion event) that will be emailed.
image_with_object = None

# 'email_thread' keeps a reference to the background thread used for sending emails.
# This avoids freezing the video feed while email is being sent.
email_thread = None


# ---------------------------------------------------------------------------
# STEP 2: DEFINE A UTILITY FUNCTION
# ---------------------------------------------------------------------------

def clean_folder():
    """
    Delete all PNG image files inside the 'images' folder.
    This is used to clear temporary data after each motion event.

    It prevents the folder from accumulating hundreds of frames over time,
    which could otherwise consume disk space unnecessarily.
    """
    print("Clean folder function called!")
    images = glob.glob("images/*.png")  # Collect all .png files in the 'images' directory
    print(f"Found {len(images)} images to delete")

    # Iterate through each file path and remove it
    for image in images:
        print(f"Deleting: {image}")
        os.remove(image)

    print("Cleanup complete!")


# Ensure that the 'images' directory exists.
# If it does not, create it so we have a place to store captured frames.
os.makedirs("images", exist_ok=True)


# ---------------------------------------------------------------------------
# STEP 3: MAIN MOTION DETECTION LOOP
# ---------------------------------------------------------------------------

try:
    while True:
        # 'status' represents whether motion is currently detected.
        #   0 → no motion detected
        #   1 → motion detected
        status = 0

        # Capture one frame from the webcam.
        # 'check' is a boolean (True if frame captured successfully),
        # 'frame' is the actual image array (height × width × 3 color channels).
        check, frame = video.read()

        # Convert the frame to grayscale.
        # Why? Color information is unnecessary for motion detection and
        # processing grayscale images is faster (one channel vs. three).
        gray_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

        # Apply Gaussian blur to the grayscale image.
        # This step reduces high-frequency noise and small variations (like dust or flickering light).
        # (21, 21) → size of the Gaussian kernel; larger values increase the smoothing effect.
        gray_frame_gau = cv2.GaussianBlur(gray_frame, (21, 21), 0)

        # Store the first captured frame as the baseline reference.
        # The first frame represents the "empty" scene with no motion.
        if first_frame is None:
            first_frame = gray_frame_gau
            # Continue to the next loop iteration, skipping comparison until we have a baseline.
            continue

        # Compute the absolute difference between the first frame and the current frame.
        # Result: a grayscale image showing where pixels have changed (motion regions appear bright).
        delta_frame = cv2.absdiff(first_frame, gray_frame_gau)

        # Apply a binary threshold to the difference image:
        #   - Pixels brighter than 60 become white (255)
        #   - Pixels darker than 60 become black (0)
        # This isolates areas of significant change (movement) and ignores minor differences.
        # The function returns a tuple; [1] extracts only the thresholded image.
        thresh_frame = cv2.threshold(delta_frame, 60, 255, cv2.THRESH_BINARY)[1]

        # Dilate the white regions (expand them slightly) to close small gaps or holes.
        # This helps create solid blobs for moving objects, improving contour detection.
        # 'iterations=2' means the operation is applied twice.
        dil_frame = cv2.dilate(thresh_frame, None, iterations=2)

        # Find contours (continuous boundaries) around the white areas in the dilated image.
        #   cv2.RETR_EXTERNAL retrieves only the outermost contours (ignores nested ones).
        #   cv2.CHAIN_APPROX_SIMPLE compresses contour points to save memory.
        # 'contours' is a list of detected shapes (each a list of points).
        contours, check = cv2.findContours(dil_frame, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        # Loop over all detected contours (potential moving objects)
        for contour in contours:
            # Filter out very small contours that may represent noise or shadows.
            # The value 3000 is an area in pixels — tune this threshold for your environment.
            if cv2.contourArea(contour) < 3000:
                continue

            # Compute the bounding rectangle for this contour.
            # Returns the top-left corner (x, y) and the width (w) and height (h).
            (x, y, w, h) = cv2.boundingRect(contour)

            # Draw a visible green rectangle around the detected motion region.
            # Thickness = 3 pixels; color = (0, 255, 0) → green in BGR format.
            cv2.rectangle(frame, (x, y), (x + w, y + h), (0, 255, 0), 3)

            # Mark motion as detected.
            status = 1

            # Save the current frame as a .png image inside the "images" folder.
            # These frames provide a short record of the motion event.
            cv2.imwrite(f"images/{count}.png", frame)
            count += 1

            # Gather all saved images so far and pick the one in the middle of the sequence.
            # This "middle" image often shows the clearest view of the object in motion.
            all_images = sorted(glob.glob("images/*.png"))
            if all_images:
                index = len(all_images) // 2
                image_with_object = all_images[index]

        # Maintain a short history (last two statuses) to detect transitions:
        # e.g., [1, 0] → motion stopped, [0, 1] → motion started.
        status_list.append(status)
        status_list = status_list[-2:]

        # Check if the email thread (used for sending alerts) has completed.
        # Once it finishes, we can safely delete old images.
        if email_thread is not None and not email_thread.is_alive():
            clean_folder()
            email_thread = None

        # Trigger: If motion has *just ended* (1 followed by 0),
        # send an email alert with the captured image.
        if len(status_list) == 2 and status_list[0] == 1 and status_list[1] == 0:
            print("Motion ended - sending email")

            # Verify that the selected image still exists before sending.
            if image_with_object and os.path.exists(image_with_object):
                # Start a separate background thread for sending the email.
                # Using threads prevents blocking the main loop (the video feed keeps running).
                email_thread = Thread(target=send_email, args=(image_with_object,))
                email_thread.daemon = True  # Thread will close automatically when the main program exits
                email_thread.start()
                # Cleanup will occur later after the thread finishes.

        # Display the current frame (with rectangles) in a window titled "video".
        cv2.imshow('video', frame)

        # Wait 1 ms for a key press.
        # Returns the ASCII code of the pressed key (if any).
        key = cv2.waitKey(1)

        # Pressing 'q' allows the user to quit the program safely.
        if key == ord('q'):
            print("Quitting...")
            break

# ---------------------------------------------------------------------------
# STEP 4: EXCEPTION HANDLING
# ---------------------------------------------------------------------------

# If any unexpected error occurs (e.g., camera disconnect, permission issue),
# print the error message but ensure that resources are still released later.
except Exception as e:
    print(f"Error occurred: {e}")

# ---------------------------------------------------------------------------
# STEP 5: CLEANUP AND RESOURCE RELEASE
# ---------------------------------------------------------------------------
finally:
    print("Cleaning up...")

    # If an email thread is still running, wait a few seconds for it to finish.
    if email_thread is not None and email_thread.is_alive():
        email_thread.join(timeout=5)

    # Release the webcam so other applications can use it.
    video.release()

    # Close all OpenCV windows that were opened with cv2.imshow().
    cv2.destroyAllWindows()

    # Finally, remove all temporary images.
    clean_folder()
