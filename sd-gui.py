import os
import sys

# Resolve path to the 'src' directory
real_dir = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, os.path.join(real_dir, "src"))

from qtui.theme import saved_scale

# Full prose: docs/qtui.md#sd-gui
os.environ["QT_SCALE_FACTOR"] = str(saved_scale())

from qtui.main_window import run

if __name__ == "__main__":
    run()
