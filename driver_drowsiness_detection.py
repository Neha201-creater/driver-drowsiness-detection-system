import time
import threading
import cv2
import numpy as np
import mediapipe as mp
import tkinter as tk
from tkinter import Label
from PIL import Image, ImageTk
import sys
import winsound



# INITIALIZE MEDIAPIPE


mp_face_mesh = mp.solutions.face_mesh

face_mesh = mp_face_mesh.FaceMesh(
    static_image_mode=False,
    max_num_faces=1,
    refine_landmarks=True
)



# THRESHOLDS


EAR_THRESHOLD = 0.2
MAR_THRESHOLD = 0.4
CONSEC_FRAMES = 5



# COUNTERS


frame_count = 0
yawn_count = 0
eye_closed_count = 0
yawn_times = 0
rectangle_count = 0



# SOUND SETTINGS




eye_alert_triggered = False
yawn_alert_triggered = False



# LANDMARK INDICES


left_eye_indices = [33, 160, 158, 133, 153, 144]
right_eye_indices = [362, 385, 387, 263, 373, 380]
mouth_indices = [61, 291, 13, 14]



# SOUND ALERT FUNCTION


def play_alert():

    print("🔊 DROWSINESS ALERT!")

    def make_sound():

        try:

            # EXACT SOUND YOU TESTED
            winsound.Beep(1000, 1000)

        except Exception as e:

            print("Sound Error:", e)

    threading.Thread(
        target=make_sound,
        daemon=True
    ).start()



# CALCULATE EAR


def calculate_EAR(
    landmarks,
    indices,
    frame_width,
    frame_height
):

    eye = np.array([
        (
            landmarks[i].x * frame_width,
            landmarks[i].y * frame_height
        )
        for i in indices
    ])

    hor_distance = np.linalg.norm(
        eye[0] - eye[3]
    )

    ver_distance1 = np.linalg.norm(
        eye[1] - eye[5]
    )

    ver_distance2 = np.linalg.norm(
        eye[2] - eye[4]
    )

    return (
        ver_distance1 + ver_distance2
    ) / (2.0 * hor_distance)


# CALCULATE MAR


def calculate_MAR(
    landmarks,
    indices,
    frame_width,
    frame_height
):

    mouth = np.array([
        (
            landmarks[i].x * frame_width,
            landmarks[i].y * frame_height
        )
        for i in indices
    ])

    horizontal_distance = np.linalg.norm(
        mouth[0] - mouth[1]
    )

    vertical_distance = np.linalg.norm(
        mouth[2] - mouth[3]
    )

    return vertical_distance / horizontal_distance



# CREATE TKINTER WINDOW


window = tk.Tk()

window.title(
    "Driver Drowsiness and Yawning Detection"
)

window.configure(
    bg="lightblue"
)



# STATUS FRAME


status_frame = tk.Frame(
    window,
    bg="lightblue"
)

status_frame.pack(
    pady=10
)



# TITLE LABEL


title_label = Label(
    status_frame,
    text="Status: Waiting for detection",
    font=("Helvetica", 16),
    bg="lightblue"
)

title_label.pack()


# STATUS LABEL


status_label = Label(
    status_frame,
    text="Status: Waiting for detection...",
    font=("Helvetica", 14),
    bg="lightblue"
)

status_label.pack()


# EYE COUNT LABEL


eye_closed_label = Label(
    status_frame,
    text="Eye closed count: 0",
    font=("Helvetica", 12),
    bg="lightblue"
)

eye_closed_label.pack()



# YAWN LABEL


yawn_label = Label(
    status_frame,
    text="Yawning count: 0",
    font=("Helvetica", 12),
    bg="lightblue"
)

yawn_label.pack()



# BUTTON FRAME


button_frame = tk.Frame(
    window,
    bg="lightblue"
)

button_frame.pack(
    pady=10
)



# START / STOP BUTTON


start_button_text = tk.StringVar()

start_button_text.set("Start Live")

is_live = False


def toggle_live_detection():

    global is_live

    if is_live:

        is_live = False

        start_button_text.set(
            "Start Live"
        )

    else:

        is_live = True

        start_button_text.set(
            "Stop Live"
        )


start_button = tk.Button(
    button_frame,
    textvariable=start_button_text,
    command=toggle_live_detection,
    font=("Helvetica", 12),
    bg="pink"
)

start_button.pack()



# CAMERA INITIALIZATION


cap = cv2.VideoCapture(
    0,
    cv2.CAP_DSHOW
)

cap.set(
    cv2.CAP_PROP_FRAME_WIDTH,
    640
)

cap.set(
    cv2.CAP_PROP_FRAME_HEIGHT,
    480
)


if not cap.isOpened():

    print(
        "ERROR: Camera could not be opened"
    )

else:

    print(
        "Camera opened successfully"
    )



# EXIT FUNCTION


def exit_appplication():

    cap.release()

    cv2.destroyAllWindows()

    window.destroy()



# EXIT BUTTON


exit_button = tk.Button(
    button_frame,
    text="Exit",
    command=exit_appplication,
    font=("Helvetica", 14),
    bg="red"
)

exit_button.pack(
    pady=5
)



# VIDEO DISPLAY LABEL


video_label1 = Label(
    window
)

video_label1.pack(
    pady=10
)


# UPDATE FRAME


def update_frame(frame):

    frame_rgb = cv2.cvtColor(
        frame,
        cv2.COLOR_BGR2RGB
    )

    im_pil = Image.fromarray(
        frame_rgb
    )

    imgtk = ImageTk.PhotoImage(
        image=im_pil
    )

    video_label1.imgtk = imgtk

    video_label1.configure(
        image=imgtk
    )



# MAIN LOOP


status = "Waiting..."


while True:

    if is_live:

        success, frame = cap.read()

       
        # CAMERA FIX
        

        if not success or frame is None:

            print(
                "Warning: Camera frame not received"
            )

            time.sleep(0.05)

            window.update()

            continue


        # Check for completely black frame

        if frame.mean() < 1:

            print(
                "Warning: Camera frame is completely black"
            )


        try:

            rgb_frame = cv2.cvtColor(
                frame,
                cv2.COLOR_BGR2RGB
            )


            results = face_mesh.process(
                rgb_frame
            )


            frame_height, frame_width, _ = frame.shape


            
            # FACE DETECTED
           

            if results.multi_face_landmarks:

                for face_landmarks in results.multi_face_landmarks:

                    
                    # EAR CALCULATION
                   

                    left_EAR = calculate_EAR(
                        face_landmarks.landmark,
                        left_eye_indices,
                        frame_width,
                        frame_height
                    )


                    right_EAR = calculate_EAR(
                        face_landmarks.landmark,
                        right_eye_indices,
                        frame_width,
                        frame_height
                    )


                    EAR = (
                        left_EAR + right_EAR
                    ) / 2.0


                    
                    # MAR CALCULATION
                    

                    MAR = calculate_MAR(
                        face_landmarks.landmark,
                        mouth_indices,
                        frame_width,
                        frame_height
                    )


                    font = cv2.FONT_HERSHEY_SIMPLEX

                    status = "Active"


                   
                    # EYE CLOSURE DETECTION
                    

                    if EAR < EAR_THRESHOLD:

                        frame_count += 1


                        if frame_count >= CONSEC_FRAMES:

                            status = (
                                "DROWSY - EYE CLOSED!"
                            )

                            # ALERT ONLY ONCE
                            

                            if not eye_alert_triggered:

                                eye_closed_count += 1

                                eye_alert_triggered = True

                                # LOUD 1000Hz / 1 SECOND SOUND
                                play_alert()


                                eye_closed_label.config(
                                    text=(
                                        f"Eye closed count: "
                                        f"{eye_closed_count}"
                                    )
                                )


                    else:

                        frame_count = 0

                        # Eye has opened.
                        # Allow the next eye-closure event
                        # to trigger a new alert.

                        eye_alert_triggered = False


                    
                    # YAWNING DETECTION
                   

                    if MAR > MAR_THRESHOLD:

                        yawn_count += 1


                        if yawn_count >= 3:

                            status = (
                                "DROWSY - YAWNING!"
                            )


                            
                            # ALERT ONLY ONCE
                            

                            if not yawn_alert_triggered:

                                yawn_times += 1

                                yawn_alert_triggered = True

                                # LOUD 1000Hz / 1 SECOND SOUND
                                play_alert()


                                yawn_label.config(
                                    text=(
                                        f"Yawning count: "
                                        f"{yawn_times}"
                                    )
                                )


                    else:

                        yawn_count = 0

                        # Yawn has ended.
                        # Allow the next yawn event
                        # to trigger a new alert.

                        yawn_alert_triggered = False


                    
                    # DISPLAY STATUS COLOR
                   

                    if status == "Active":

                        color = (
                            0,
                            255,
                            0
                        )

                    else:

                        color = (
                            0,
                            0,
                            255
                        )


                    
                    # DISPLAY STATUS ON FRAME
                    

                    cv2.putText(
                        frame,
                        status,
                        (10, 40),
                        font,
                        0.8,
                        color,
                        2
                    )


                   
                    # DRAW EYE AND MOUTH LANDMARKS
                    

                    for idx in (
                        left_eye_indices
                        +
                        right_eye_indices
                        +
                        mouth_indices
                    ):

                        x = int(
                            face_landmarks.landmark[idx].x
                            *
                            frame_width
                        )

                        y = int(
                            face_landmarks.landmark[idx].y
                            *
                            frame_height
                        )


                        cv2.circle(
                            frame,
                            (x, y),
                            2,
                            (0, 255, 0),
                            -1
                        )


                   
                    # DRAW FACE RECTANGLE
                    

                    x_values = [
                        int(
                            p.x * frame_width
                        )
                        for p in face_landmarks.landmark
                    ]


                    y_values = [
                        int(
                            p.y * frame_height
                        )
                        for p in face_landmarks.landmark
                    ]


                    x_min = min(x_values)

                    x_max = max(x_values)

                    y_min = min(y_values)

                    y_max = max(y_values)


                    cv2.rectangle(
                        frame,
                        (x_min, y_min),
                        (x_max, y_max),
                        (0, 0, 255),
                        2
                    )


                    rectangle_count += 1


                    title_label.config(
                        text=(
                            "Driver Drowsiness "
                            "and Warning Detection"
                        )
                    )


            # NO FACE DETECTED

            else:

                status = "No face detected"

                status_label.config(
                    text="Status: No face detected"
                )


                # Reset event flags when face disappears

                eye_alert_triggered = False

                yawn_alert_triggered = False


           
            # UPDATE GUI STATUS
            

            status_label.config(
                text=f"Status: {status}"
            )


            
            # SHOW VIDEO
           

            update_frame(frame)


        except Exception as e:

            print(
                "Error:",
                e
            )

            break


    
    # UPDATE TKINTER
    

    window.update()


   
    # PRESS Q TO EXIT
   

    if cv2.waitKey(1) & 0xFF == ord("q"):

        break



# RELEASE RESOURCES


cap.release()

cv2.destroyAllWindows()

window.destroy()