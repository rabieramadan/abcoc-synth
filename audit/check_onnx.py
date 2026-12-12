"""Check that OpenCV loads effb0_avg.onnx and reproduces the stored reference output.

usage: python audit/check_onnx.py
"""
import os, numpy as np, cv2
HERE = os.path.dirname(os.path.abspath(__file__))
net = cv2.dnn.readNetFromONNX(os.path.join(HERE, "effb0_avg.onnx"))
net.setInput(np.load(os.path.join(HERE, "ref_in.npy")))
d = float(np.abs(net.forward().ravel() - np.load(os.path.join(HERE, "ref_out.npy")).ravel()).max())
print(f"max abs difference to reference: {d:.2e}  ->  {'OK' if d < 1e-3 else 'MISMATCH'}")
