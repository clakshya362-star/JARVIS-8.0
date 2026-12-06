import os
import queue
from jarvis_desktop import PinchMotion
import sqlite3
import subprocess
import time
from pathlib import Path

BASE = Path(__file__).resolve().parent
GESTURES = {"Open_Palm": "projection on", "Closed_Fist": "projection off",
            "Victory": "system status", "Thumb_Up": "show tasks"}

WINDOWS_APPS = {
    "notepad": "notepad.exe", "calculator": "calc.exe",
    "file explorer": "explorer.exe", "task manager": "taskmgr.exe",
    "paint": "mspaint.exe", "snipping tool": "SnippingTool.exe",
}
WINDOWS_LOCATIONS = {
    "settings": "ms-settings:", "display settings": "ms-settings:display",
    "sound settings": "ms-settings:sound", "camera": "microsoft.windows.camera:",
    "downloads": str(Path.home() / "Downloads"),
}


def open_windows_target(target):
    if target in WINDOWS_APPS:
        subprocess.Popen([WINDOWS_APPS[target]])
    elif target in WINDOWS_LOCATIONS:
        os.startfile(WINDOWS_LOCATIONS[target])
    else:
        return False
    return True


class Organizer:
    def __init__(self, path):
        self.db = sqlite3.connect(path)
        self.db.execute(
            "CREATE TABLE IF NOT EXISTS items (id INTEGER PRIMARY KEY, "
            "kind TEXT NOT NULL, body TEXT NOT NULL, due REAL, done INTEGER DEFAULT 0)"
        )

    def add(self, kind, body, due=None):
        with self.db:
            return self.db.execute(
                "INSERT INTO items (kind, body, due) VALUES (?, ?, ?)",
                (kind, body, due),
            ).lastrowid

    def show(self, kind):
        items = self.db.execute(
            "SELECT id, body FROM items WHERE kind = ? AND done = 0 ORDER BY id",
            (kind,),
        ).fetchall()
        return "\n".join(f"{number}. {body}" for number, body in items)

    def complete(self, number):
        with self.db:
            return self.db.execute(
                "UPDATE items SET done = 1 WHERE id = ? AND kind = 'task' AND done = 0",
                (number,),
            ).rowcount == 1

    def due_reminders(self, now):
        with self.db:
            items = self.db.execute(
                "SELECT id, body FROM items WHERE kind = 'reminder' "
                "AND done = 0 AND due <= ? ORDER BY due, id", (now,),
            ).fetchall()
            self.db.executemany("UPDATE items SET done = 1 WHERE id = ?",
                                ((number,) for number, _ in items))
        return [body for _, body in items]


class Memory:
    def __init__(self, path):
        self.path = path
        with sqlite3.connect(path) as db:
            db.execute("CREATE TABLE IF NOT EXISTS memories (id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT, body TEXT)")
            db.execute("CREATE TABLE IF NOT EXISTS history (id INTEGER PRIMARY KEY AUTOINCREMENT, role TEXT, body TEXT)")

    def save(self, kind, body):
        with sqlite3.connect(self.path) as db:
            return db.execute("INSERT INTO memories(kind,body) VALUES (?,?)", (kind,body)).lastrowid

    def list(self, kind=None, limit=30):
        with sqlite3.connect(self.path) as db:
            return db.execute("SELECT id,kind,body FROM memories WHERE (? IS NULL OR kind=?) ORDER BY id DESC LIMIT ?", (kind,kind,limit)).fetchall()

    def forget(self, number):
        with sqlite3.connect(self.path) as db:
            return db.execute("DELETE FROM memories WHERE id=?", (number,)).rowcount

    def clear(self, table):
        if table not in ("memories", "history"):
            raise ValueError("Invalid table")
        with sqlite3.connect(self.path) as db:
            db.execute("DELETE FROM " + table)

    def record(self, role, body):
        with sqlite3.connect(self.path) as db:
            db.execute("INSERT INTO history(role,body) VALUES (?,?)", (role,body))

    def recent(self, limit=12):
        with sqlite3.connect(self.path) as db:
            return list(reversed(db.execute("SELECT role,body FROM history ORDER BY id DESC LIMIT ?", (limit,)).fetchall()))


class GestureHold:
    def __init__(self):
        self.pose = None
        self.since = 0.0
        self.fired = False

    def update(self, pose, now):
        if pose != self.pose:
            self.pose, self.since, self.fired = pose, now, False
        if pose in GESTURES and not self.fired and now - self.since >= 0.65:
            self.fired = True
            return GESTURES[pose]
        return None


def capture_gestures(index, stop, publish, rotate, motion_queue):
    camera = None
    try:
        import cv2
        import mediapipe as mp

        model = BASE / "gesture_recognizer.task"
        if not model.is_file():
            raise RuntimeError("Place gesture_recognizer.task next to jarvis.py.")
        options = mp.tasks.vision.GestureRecognizerOptions(
            base_options=mp.tasks.BaseOptions(model_asset_path=str(model)),
            num_hands=1,
        )
        camera = cv2.VideoCapture(index)
        if not camera.isOpened():
            raise RuntimeError(f"Camera {index} could not be opened.")
        publish("camera_status", f"Camera {index} active")
        hold = GestureHold()
        pinch = PinchMotion()
        with mp.tasks.vision.GestureRecognizer.create_from_options(options) as recognizer:
            while not stop.is_set():
                ok, frame = camera.read()
                if not ok:
                    raise RuntimeError(f"Camera {index} stopped delivering frames.")
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                result = recognizer.recognize(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb))
                if rotate.is_set():
                    landmarks = result.hand_landmarks[0] if result.hand_landmarks else None
                    height, width = rgb.shape[:2]
                    delta = pinch.update(landmarks, width, height)
                    if delta:
                        try:
                            motion_queue.put_nowait(delta)
                        except queue.Full:
                            pass
                    hold.update(None, time.monotonic())
                    stop.wait(0.06)
                    continue
                pinch.update(None, 0, 0)
                best = result.gestures[0][0] if result.gestures and result.gestures[0] else None
                pose = best.category_name if best and best.score >= 0.70 else None
                command = hold.update(pose, time.monotonic())
                if command and not stop.is_set():
                    publish("gesture", command)
                stop.wait(0.06)
    except ImportError:
        publish("camera_status", "Install the camera packages in the setup guide.")
    except Exception as error:
        publish("camera_status", str(error))
    finally:
        if camera is not None:
            camera.release()
        publish("camera_stopped", None)
