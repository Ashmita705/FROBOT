# Frobot - Central Decision Engine
# Priority: emergency > stop > obstacle > voice > autonomous

class DecisionEngine:

    def __init__(self):
        self.emergency = False
        self.obstacle = False
        self.manual_stop = False
        self.voice_command = None

    def set_emergency(self, active=True):
        self.emergency = active

    def set_obstacle(self, detected):
        self.obstacle = detected

    def receive_command(self, command):
        command = command.lower().strip()

        if command == "stop":
            self.manual_stop = True
            self.voice_command = None

        elif command == "help":
            self.emergency = True
            self.voice_command = None

        elif command == "resume":
            if not self.emergency:
                self.manual_stop = False
                self.voice_command = None

        elif command in ("forward", "backward", "left", "right"):
            if not self.emergency and not self.manual_stop:
                self.voice_command = command

    def decide(self):

        if self.emergency:
            return "STOP", "Emergency active"

        if self.manual_stop:
            return "STOP", "User requested stop"

        if self.obstacle:
            return "STOP", "Obstacle detected"

        if self.voice_command:
            command = self.voice_command
            self.voice_command = None
            return command.upper(), "Voice command"

        return "AUTO", "Autonomous navigation"

    def reset_emergency(self):
        self.emergency = False
        self.manual_stop = True
        self.voice_command = None


if __name__ == "__main__":
    robot = DecisionEngine()

    print("Normal:", robot.decide())

    robot.receive_command("left")
    print("Voice:", robot.decide())

    robot.set_obstacle(True)
    robot.receive_command("forward")
    print("Obstacle:", robot.decide())

    robot.set_emergency(True)
    print("Emergency:", robot.decide())

    robot.receive_command("right")
    print("Emergency override attempt:", robot.decide())

    robot.reset_emergency()
    robot.set_obstacle(False)
    print("After reset:", robot.decide())

    robot.receive_command("resume")
    print("Resumed:", robot.decide())

    robot.receive_command("stop")
    print("Manual stop:", robot.decide())