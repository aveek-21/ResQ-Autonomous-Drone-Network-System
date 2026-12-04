import torch
import cv2
import numpy as np
import ultralytics
import supervision as sv

def test_environment():
    print("PyTorch:", torch.__version__)
    print("CUDA Available:", torch.cuda.is_available())
    print("OpenCV:", cv2.__version__)
    print("NumPy:", np.__version__)
    print("Ultralytics:", ultralytics.__version__)
    print("Supervision:", sv.__version__)

    print("AI Drone Environment Ready!")

if __name__ == "__main__":
    test_environment()