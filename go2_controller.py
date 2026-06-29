from unitree_sdk2py.go2.sport.sport_client import SportClient
from config import LINEAR_SPEED, ANGULAR_SPEED


class Go2Controller:
    def __init__(self):
        self.client = SportClient()
        self.client.SetTimeout(3.0)
        self.client.Init()
        print("Go2Controller initialized")

    def forward(self):
        print("forward command")
        ret = self.client.Move(LINEAR_SPEED, 0.0, 0.0)
        print("Move ret:", ret)

    def backward(self):
        print("backward command")
        ret = self.client.Move(-LINEAR_SPEED, 0.0, 0.0)
        print("Move ret:", ret)

    def left(self):
        print("left command")
        ret = self.client.Move(0.0, 0.0, ANGULAR_SPEED)
        print("Move ret:", ret)

    def right(self):
        print("right command")
        ret = self.client.Move(0.0, 0.0, -ANGULAR_SPEED)
        print("Move ret:", ret)

    def stop(self):
        print("stop command")
        ret = self.client.StopMove()
        print("Stop ret:", ret)

    def stand(self):
        print("stand command")
        ret = self.client.StandUp()
        print("Stand ret:", ret)

    def sit(self):
        print("sit command")
        ret = self.client.StandDown()
        print("Sit ret:", ret)