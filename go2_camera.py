import time
import cv2
import numpy as np

from unitree_sdk2py.go2.video.video_client import VideoClient


class Go2Camera:
    def __init__(self):
        self.client = VideoClient()
        self.client.SetTimeout(3.0)
        self.client.Init()
        print("Go2Camera initialized")

    def mjpeg_generator(self):
        while True:
            code, data = self.client.GetImageSample()

            if code != 0:
                print("GetImageSample error:", code)
                time.sleep(0.1)
                continue

            image_data = np.frombuffer(bytes(data), dtype=np.uint8)
            frame = cv2.imdecode(image_data, cv2.IMREAD_COLOR)

            if frame is None:
                time.sleep(0.05)
                continue

            frame = cv2.resize(frame, (640, 360))

            ret, jpeg = cv2.imencode(".jpg", frame)
            if not ret:
                continue

            yield (
                b"--frame\r\n"
                b"Content-Type: image/jpeg\r\n\r\n"
                + jpeg.tobytes()
                + b"\r\n"
            )

            time.sleep(0.03)