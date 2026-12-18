
#include <Servo.h>

// L298N motor driver
const int ENA = 3;
const int IN1 = 4;
const int IN2 = 5;
const int IN3 = 6;
const int IN4 = 7;
const int ENB = 11;

// Ultrasonic sensor and servo
const int TRIG_PIN = 8;
const int ECHO_PIN = 9;
const int SERVO_PIN = 10;

const int MOTOR_SPEED = 180;
const int STOP_DISTANCE = 25;

const unsigned long HEARTBEAT_TIMEOUT = 1000;
const unsigned long MOVEMENT_DURATION = 700;
const unsigned long SENSOR_INTERVAL = 60;

Servo headServo;

char mode = 'S';
bool emergency = false;
bool connected = false;

unsigned long lastHeartbeat = 0;
unsigned long lastSensorRead = 0;
unsigned long movementStarted = 0;
unsigned long stateStarted = 0;

int frontDistance = -1;
int rightDistance = -1;
int leftDistance = -1;

enum NavigationState {
  DRIVE,
  SCAN_RIGHT,
  SCAN_LEFT,
  CENTER_SENSOR,
  TURN
};

NavigationState navState = DRIVE;


// Motor functions

void stopMotors() {
  analogWrite(ENA, 0);
  analogWrite(ENB, 0);

  digitalWrite(IN1, LOW);
  digitalWrite(IN2, LOW);
  digitalWrite(IN3, LOW);
  digitalWrite(IN4, LOW);
}

void driveMotors(bool leftForward, bool rightForward) {
  analogWrite(ENA, 0);
  analogWrite(ENB, 0);

  digitalWrite(IN1, leftForward);
  digitalWrite(IN2, !leftForward);
  digitalWrite(IN3, rightForward);
  digitalWrite(IN4, !rightForward);

  analogWrite(ENA, MOTOR_SPEED);
  analogWrite(ENB, MOTOR_SPEED);
}

void moveForward() {
  driveMotors(true, true);
}

void moveBackward() {
  driveMotors(false, false);
}

void turnLeft() {
  driveMotors(false, true);
}

void turnRight() {
  driveMotors(true, false);
}


// Distance measurement

int getDistance() {
  digitalWrite(TRIG_PIN, LOW);
  delayMicroseconds(2);

  digitalWrite(TRIG_PIN, HIGH);
  delayMicroseconds(10);
  digitalWrite(TRIG_PIN, LOW);

  unsigned long duration = pulseIn(
    ECHO_PIN, HIGH, 30000
  );

  // Missing echo is not considered a clear path.
  if (duration == 0) {
    return -1;
  }

  return duration * 0.034 / 2;
}

bool pathClear(int distance) {
  return distance > STOP_DISTANCE;
}


// Stop and reset navigation

void haltNavigation() {
  stopMotors();

  mode = 'S';
  navState = DRIVE;

  headServo.write(90);
  frontDistance = -1;
  stateStarted = millis();
}


// Commands received from Raspberry Pi

void handleCommand(char command) {
  if (command == 'E') {
    emergency = true;
    haltNavigation();
    Serial.println("EMERGENCY");
    return;
  }

  if (command == 'S') {
    haltNavigation();
    Serial.println("STOPPED");
    return;
  }

  if (command == 'H') {
    lastHeartbeat = millis();
    connected = true;
    return;
  }

  if (command == 'C') {
    emergency = false;
    haltNavigation();
    Serial.println("RESET_STOPPED");
    return;
  }

  if (emergency || !connected ||
      millis() - lastHeartbeat >= HEARTBEAT_TIMEOUT) {
    Serial.println("BLOCKED");
    return;
  }

  if (command == 'A' || command == 'F' ||
      command == 'B' || command == 'L' ||
      command == 'R') {

    // Rear and side clearance cannot be verified
    // using the front ultrasonic sensor alone.
    if (command == 'B' || command == 'L' ||
        command == 'R') {
      haltNavigation();
      Serial.println("BLOCKED_UNVERIFIED_CLEARANCE");
      return;
    }

    haltNavigation();
    mode = command;
    movementStarted = millis();

    Serial.print("ACCEPTED:");
    Serial.println(command);
  }
}

void readCommands() {
  // Limit each batch so serial traffic cannot
  // indefinitely delay the safety checks.
  for (int i = 0; i < 16 && Serial.available(); i++) {
    char command = Serial.read();

    if (command != '\n' && command != '\r') {
      handleCommand(command);
    }
  }
}


// Autonomous navigation

void autonomousNavigation() {
  unsigned long now = millis();

  switch (navState) {

    case DRIVE:
      if (now - stateStarted < 300) {
        stopMotors();
        break;
      }

      if (now - lastSensorRead >= SENSOR_INTERVAL) {
        lastSensorRead = now;
        frontDistance = getDistance();

        if (pathClear(frontDistance)) {
          moveForward();
        } else {
          stopMotors();

          Serial.println("OBSTACLE_OR_UNKNOWN");

          headServo.write(20);
          navState = SCAN_RIGHT;
          stateStarted = millis();
        }
      }
      break;

    case SCAN_RIGHT:
      if (now - stateStarted >= 450) {
        rightDistance = getDistance();

        headServo.write(160);
        navState = SCAN_LEFT;
        stateStarted = millis();
      }
      break;

    case SCAN_LEFT:
      if (now - stateStarted >= 450) {
        leftDistance = getDistance();

        headServo.write(90);
        navState = CENTER_SENSOR;
        stateStarted = millis();
      }
      break;

    case CENTER_SENSOR:
      if (now - stateStarted >= 300) {
        // Report possible directions to the Pi.
        // Do not turn until physical clearance
        // and turning behaviour have been tested.

        Serial.print("SCAN_RIGHT:");
        Serial.println(rightDistance);

        Serial.print("SCAN_LEFT:");
        Serial.println(leftDistance);

        haltNavigation();
        Serial.println("NAVIGATION_PAUSED");
      }
      break;

    case TURN:
      haltNavigation();
      break;
  }
}


// Setup

void setup() {
  pinMode(ENA, OUTPUT);
  pinMode(ENB, OUTPUT);

  pinMode(IN1, OUTPUT);
  pinMode(IN2, OUTPUT);
  pinMode(IN3, OUTPUT);
  pinMode(IN4, OUTPUT);

  stopMotors();

  pinMode(TRIG_PIN, OUTPUT);
  pinMode(ECHO_PIN, INPUT);

  headServo.attach(SERVO_PIN);
  headServo.write(90);

  Serial.begin(115200);

  stateStarted = millis();

  Serial.println("FROBOT_READY");
  Serial.println("STOPPED");
}


// Main loop

void loop() {
  readCommands();

  // Stop if communication with the Pi is lost.
  if (connected &&
      millis() - lastHeartbeat >= HEARTBEAT_TIMEOUT) {

    connected = false;
    haltNavigation();

    Serial.println("WATCHDOG_STOP");
  }

  if (emergency || !connected || mode == 'S') {
    stopMotors();
    return;
  }

  if (mode == 'A') {
    autonomousNavigation();
    return;
  }

  // Manual movement is time limited.
  if (millis() - movementStarted >= MOVEMENT_DURATION) {
    haltNavigation();
    Serial.println("MOVEMENT_COMPLETE");
    return;
  }

  if (mode == 'F') {
    if (millis() - stateStarted < 300) {
      stopMotors();
      return;
    }

    if (millis() - lastSensorRead >= SENSOR_INTERVAL) {
      lastSensorRead = millis();
      frontDistance = getDistance();
    }

    if (pathClear(frontDistance)) {
      moveForward();
    } else {
      haltNavigation();
      Serial.println("OBSTACLE_STOP");
    }
  }
}
