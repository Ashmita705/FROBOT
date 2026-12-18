# Frobot - Accessibility Navigator
# Reusable object detection module

from pathlib import Path
from ultralytics import YOLO


class ObjectDetector:
    def __init__(self, confidence=0.5, max_objects=3):
        model_path = Path(__file__).resolve().parent / "yolov8n_ncnn_model"

        self.model = YOLO(str(model_path), task="detect")
        self.confidence = confidence
        self.max_objects = max_objects

        print("[AI-1] Object detector ready")

    def get_position(self, box, frame_width):
        x1, _, x2, _ = box.xyxy[0].tolist()
        center_x = (x1 + x2) / 2

        if center_x < frame_width / 3:
            return "on your left"
        elif center_x > 2 * frame_width / 3:
            return "on your right"

        return "ahead of you"

    def detect(self, frame):
        frame_width = frame.shape[1]

        results = self.model(
            frame,
            verbose=False, imgsz=320, device="cpu",
            conf=self.confidence
        )

        detected_objects = []

        for result in results:
            for box in result.boxes:
                confidence = float(box.conf.item())
                label = self.model.names[int(box.cls.item())]
                position = self.get_position(box, frame_width)

                detected_objects.append({
                    "label": label,
                    "position": position,
                    "confidence": confidence
                })

        detected_objects.sort(
            key=lambda obj: obj["confidence"],
            reverse=True
        )

        unique_objects = []
        seen = set()

        for obj in detected_objects:
            key = (obj["label"], obj["position"])

            if key not in seen:
                seen.add(key)
                unique_objects.append(obj)

        selected = unique_objects[:self.max_objects]

        if selected:
            description = "I can see " + ", ".join(
                f"{obj['label']} {obj['position']}"
                for obj in selected
            )
        else:
            description = "No recognized objects detected"

        annotated_frame = results[0].plot()

        return {
            "objects": selected,
            "description": description,
            "frame": annotated_frame
        }
    