import cv2

for index in [0, 1, 2]:

    print("\nTesting camera:", index)

    cap = cv2.VideoCapture(index, cv2.CAP_DSHOW)

    if not cap.isOpened():
        print("Camera cannot be opened")
        continue

    ret, frame = cap.read()

    if not ret:
        print("Camera opened but frame failed")
    else:
        print("Frame received")
        print("Shape:", frame.shape)
        print("Brightness:", frame.mean())
        print("Maximum pixel:", frame.max())

    cap.release()

print("\nCamera test completed.")