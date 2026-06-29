import time
import math
from threading import Lock

from unitree_sdk2py.core.channel import ChannelSubscriber
from unitree_sdk2py.idl.unitree_go.msg.dds_ import SportModeState_
from unitree_sdk2py.idl.unitree_go.msg.dds_ import LowState_


class Go2Telemetry:
    def __init__(self):
        self.lock = Lock()

        self.last_sport_update = 0
        self.last_low_update = 0

        self.roll = None
        self.pitch = None
        self.yaw = None
        self.mode = "Unknown"
        self.battery = None

        self.sport_sub = ChannelSubscriber("rt/sportmodestate", SportModeState_)
        self.sport_sub.Init(self._sport_callback, 10)

        self.low_sub = ChannelSubscriber("rt/lowstate", LowState_)
        self.low_sub.Init(self._low_callback, 10)

        print("Go2Telemetry initialized")

    def _set_imu_from_msg(self, msg):
        try:
            rpy = msg.imu_state.rpy
            self.roll = math.degrees(rpy[0])
            self.pitch = math.degrees(rpy[1])
            self.yaw = math.degrees(rpy[2])
            return True
        except Exception as e:
            print("IMU rpy取得失敗:", e)
            return False

    def _sport_callback(self, msg: SportModeState_):
        with self.lock:
            self.last_sport_update = time.time()

            try:
                self.mode = str(msg.mode)
            except Exception:
                self.mode = "Unknown"

            # SportModeState側からIMU取得を試す
            self._set_imu_from_msg(msg)

    def _low_callback(self, msg: LowState_):
        with self.lock:
            self.last_low_update = time.time()

            # Battery
            try:
                self.battery = msg.bms_state.soc
            except Exception as e:
                print("Battery取得失敗:", e)
                self.battery = None

            # LowState側からIMU取得を試す
            self._set_imu_from_msg(msg)

    def get_status(self):
        with self.lock:
            now = time.time()

            sport_connected = (now - self.last_sport_update) < 3.0
            low_connected = (now - self.last_low_update) < 3.0

            return {
                "connected": sport_connected or low_connected,
                "sport_connected": sport_connected,
                "low_connected": low_connected,
                "mode": self.mode,
                "battery": self.battery,
                "imu": {
                    "roll": None if self.roll is None else round(self.roll, 2),
                    "pitch": None if self.pitch is None else round(self.pitch, 2),
                    "yaw": None if self.yaw is None else round(self.yaw, 2),
                }
            }