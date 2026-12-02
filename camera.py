import cv2

import numpy as np

import mediapipe as mp

import threading

import winsound

import os

from datetime import datetime


# ---------------- CAMERA ----------------

camera = cv2.VideoCapture(0, cv2.CAP_DSHOW)

camera.set(cv2.CAP_PROP_FRAME_WIDTH, 640)

camera.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)


# ---------------- MEDIAPIPE ----------------

mp_face_mesh = mp.solutions.face_mesh

face_mesh = mp_face_mesh.FaceMesh(
    static_image_mode=False,
    max_num_faces=1,
    refine_landmarks=True
)


# ---------------- THRESHOLDS ----------------

EAR_THRESHOLD = 0.18
MAR_THRESHOLD = 0.6
CONSEC_FRAMES = 12


# ---------------- LANDMARKS ----------------

left_eye_indices = [33, 160, 158, 133, 153, 144]

right_eye_indices = [362, 385, 387, 263, 373, 380]

mouth_indices = [61, 291, 13, 14]


# ---------------- COUNTERS ----------------

combined_alert_count = 0

frame_count = 0

yawn_count = 0

eye_alert_triggered = False

yawn_alert_triggered = False

eye_alert_count = 0

yawn_alert_count = 0

score_values = []


# ---------------- STATUS ----------------

current_status = "AWAKE"

current_ear = 0.0

current_mar = 0.0

monitoring_active = False


# ---------------- EVIDENCE ----------------

evidence_folder = "evidence"

pending_alerts = []

os.makedirs(
    evidence_folder,
    exist_ok=True
)


# ---------------- FUNCTIONS ----------------

def calculate_ear(points):

    vertical1 = np.linalg.norm(
        points[1] - points[5]
    )

    vertical2 = np.linalg.norm(
        points[2] - points[4]
    )

    horizontal = np.linalg.norm(
        points[0] - points[3]
    )

    return (vertical1 + vertical2) / (2.0 * horizontal)


def calculate_mar(points):

    vertical = np.linalg.norm(
        points[2] - points[3]
    )

    horizontal = np.linalg.norm(
        points[0] - points[1]
    )

    return vertical / horizontal


def play_alert():

    def make_sound():

        try:

            winsound.Beep(1000, 1000)

        except:

            pass

    threading.Thread(
        target=make_sound,
        daemon=True
    ).start()


def capture_evidence(frame, event_type, ear, mar):

    timestamp = datetime.now()

    filename = (
        f"{timestamp.strftime('%Y%m%d_%H%M%S_%f')}"
        f"_{event_type}.jpg"
    )

    image_path = os.path.join(
        evidence_folder,
        filename
    )

    cv2.imwrite(
        image_path,
        frame
    )

    pending_alerts.append({
        "event_type": event_type,

        "timestamp": timestamp.strftime(
            "%Y-%m-%d %H:%M:%S"
        ),

        "ear": round(ear, 2),

        "mar": round(mar, 2),

        "image_path": image_path
    })

    print(
        "Evidence saved:",
        image_path
    )


# ---------------- VIDEO STREAM ----------------

def generate_frames():

    global frame_count

    global yawn_count

    global combined_alert_count

    global eye_alert_triggered

    global yawn_alert_triggered

    global eye_alert_count

    global yawn_alert_count

    global current_status

    global current_ear

    global current_mar

    global monitoring_active


    while True:

        success, frame = camera.read()

        if not success:

            break


        frame = cv2.flip(
            frame,
            1
        )


        # ---------------- READY MODE ----------------

        if not monitoring_active:

            current_status = "READY"

            current_ear = 0.0

            current_mar = 0.0

            combined_alert_count = 0

            frame_count = 0

            yawn_count = 0

            eye_alert_triggered = False

            yawn_alert_triggered = False

            ret, buffer = cv2.imencode(
                ".jpg",
                frame
            )

            frame_bytes = buffer.tobytes()

            yield (
                b"--frame\r\n"
                b"Content-Type: image/jpeg\r\n\r\n"

                + frame_bytes

                + b"\r\n"
            )

            continue


        # ---------------- FACE DETECTION ----------------

        rgb_frame = cv2.cvtColor(
            frame,
            cv2.COLOR_BGR2RGB
        )

        results = face_mesh.process(
            rgb_frame
        )

        current_status = "AWAKE"


        # ---------------- FACE FOUND ----------------

        if results.multi_face_landmarks:

            face_landmarks = (
                results.multi_face_landmarks[0]
            )

            h, w, _ = frame.shape


            # ---------------- GET EYE POINTS ----------------

            left_eye = np.array([

                [

                    face_landmarks.landmark[i].x * w,

                    face_landmarks.landmark[i].y * h

                ]

                for i in left_eye_indices

            ])


            right_eye = np.array([

                [

                    face_landmarks.landmark[i].x * w,

                    face_landmarks.landmark[i].y * h

                ]

                for i in right_eye_indices

            ])


            # ---------------- GET MOUTH POINTS ----------------

            mouth = np.array([

                [

                    face_landmarks.landmark[i].x * w,

                    face_landmarks.landmark[i].y * h

                ]

                for i in mouth_indices

            ])


            # ---------------- CALCULATE EAR AND MAR ----------------

            left_ear = calculate_ear(
                left_eye
            )

            right_ear = calculate_ear(
                right_eye
            )

            ear = (
                left_ear + right_ear
            ) / 2

            mar = calculate_mar(
                mouth
            )

            current_ear = ear

            current_mar = mar
            
            # ---------------- EYE DETECTION ----------------

            if ear < EAR_THRESHOLD:

                frame_count += 1

                if frame_count >= CONSEC_FRAMES:

                    current_status = (
                        "DROWSY - EYE CLOSED!"
                    )

                    if not eye_alert_triggered:

                        play_alert()

                        eye_alert_triggered = True

                        eye_alert_count += 1

                        combined_alert_count += 1

                        print(
                            "COMBINED ALERT COUNT:",
                            combined_alert_count
                        )

                        capture_evidence(
                            frame,
                            "eye_closure",
                            ear,
                            mar
                        )

            else:

                frame_count = 0

                eye_alert_triggered = False

           


            # ---------------- YAWN DETECTION ----------------

            if mar > MAR_THRESHOLD:

                yawn_count += 1

                if yawn_count >= 10:

                    current_status = (
                        "DROWSY - YAWNING!"
                    )

                    if not yawn_alert_triggered:

                        play_alert()

                        yawn_alert_triggered = True

                        yawn_alert_count += 1

                        combined_alert_count += 1

                        print(
                            "COMBINED ALERT COUNT:",
                            combined_alert_count
                        )

                        capture_evidence(
                            frame,

                            "yawning",

                            ear,

                            mar
                        )

            else:

                yawn_count = 0

                yawn_alert_triggered = False


            # ---------------- SAFETY SCORE ----------------

            if "DROWSY" in current_status:

                score = 0

            else:

                score = 100

            score_values.append(
                score
            )


            print(
                "STATUS:",

                current_status,

                "EAR:",

                round(ear, 2),

                "MAR:",

                round(mar, 2),

                "SCORE:",

                score,

                "COMBINED ALERTS:",

                combined_alert_count
            )


            # ---------------- DISPLAY STATUS ----------------

            cv2.putText(

                frame,

                current_status,

                (20, 70),

                cv2.FONT_HERSHEY_SIMPLEX,

                0.8,

                (0, 0, 255)

                if "DROWSY" in current_status

                else (0, 255, 0),

                2

            )


            # ---------------- DISPLAY EAR ----------------

            cv2.putText(

                frame,

                f"EAR: {ear:.2f}",

                (20, 105),

                cv2.FONT_HERSHEY_SIMPLEX,

                0.7,

                (255, 255, 255),

                2

            )


            # ---------------- DISPLAY MAR ----------------

            cv2.putText(

                frame,

                f"MAR: {mar:.2f}",

                (20, 140),

                cv2.FONT_HERSHEY_SIMPLEX,

                0.7,

                (255, 255, 255),

                2

            )


        # ---------------- NO FACE ----------------

        else:

            current_status = (
                "NO FACE DETECTED"
            )

            current_ear = 0.0

            current_mar = 0.0

            frame_count = 0

            yawn_count = 0

            eye_alert_triggered = False

            yawn_alert_triggered = False


        # ---------------- CONVERT FRAME TO JPEG ----------------

        ret, buffer = cv2.imencode(

            ".jpg",

            frame

        )

        frame = buffer.tobytes()


        # ---------------- SEND FRAME ----------------

        yield (

            b"--frame\r\n"

            b"Content-Type: image/jpeg\r\n\r\n"

            + frame

            + b"\r\n"

        )

