from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from unitree_sdk2py.core.channel import ChannelFactoryInitialize

from config import GO2_INTERFACE
from go2_controller import Go2Controller
from go2_camera import Go2Camera
from go2_telemetry import Go2Telemetry
from network_monitor import NetworkMonitor


app = FastAPI()

app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

ChannelFactoryInitialize(0, GO2_INTERFACE)

robot = Go2Controller()
camera = Go2Camera()
telemetry = Go2Telemetry()
network_monitor = NetworkMonitor(target_ip="192.168.123.161")


@app.get("/", response_class=HTMLResponse)
def index(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="index.html"
    )


@app.get("/video_feed")
def video_feed():
    return StreamingResponse(
        camera.mjpeg_generator(),
        media_type="multipart/x-mixed-replace; boundary=frame"
    )


@app.post("/cmd/{cmd}")
def command(cmd: str):
    if cmd == "forward":
        robot.forward()
    elif cmd == "backward":
        robot.backward()
    elif cmd == "left":
        robot.left()
    elif cmd == "right":
        robot.right()
    elif cmd == "stop":
        robot.stop()
    elif cmd == "stand":
        robot.stand()
    elif cmd == "sit":
        robot.sit()
    elif cmd == "capture":
        print("capture command")
    elif cmd == "record":
        print("record command")
    else:
        return {"ok": False, "error": "unknown command"}

    return {"ok": True, "cmd": cmd}


@app.get("/status")
def status():
    s = telemetry.get_status()
    n = network_monitor.get_status()

    return {
        "connected": s["connected"],
        "sport_connected": s["sport_connected"],
        "low_connected": s["low_connected"],
        "network": "Go2 DDS",
        "rtt": n["rtt"],
        "jitter": n["jitter"],
        "loss": n["loss"],
        "quality": n["quality"],
        "fps": "MJPEG",
        "mode": s["mode"],
        "battery": s["battery"],
        "imu": s["imu"]
    }