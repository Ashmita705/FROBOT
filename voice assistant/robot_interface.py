# Frobot - Robot Interface (AI-4)
# Simulates robot actions for testing without hardware.
# Motor control will be added during hardware integration.


class Robot:
    def __init__(self):
        self.state = "stopped"

    def forward(self):
        self.state = "forward"
        return "Moving forward."

    def backward(self):
        self.state = "backward"
        return "Moving backward."

    def left(self):
        self.state = "left"
        return "Turning left."

    def right(self):
        self.state = "right"
        return "Turning right."

    def stop(self):
        self.state = "stopped"
        return "Stopping."

    # Emergency alert placeholder for fall detection integration
    def alert(self):
        self.state = "alert"
        return "Calling for help now."

    def execute(self, intent):
        actions = {
            "forward": self.forward,
            "backward": self.backward,
            "left": self.left,
            "right": self.right,
            "stop": self.stop,
            "help": self.alert,
        }

        return actions[intent]()
