import os
import sys

# Resolve path to the 'src' directory
real_dir = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, os.path.join(real_dir, "src"))

from qtui.main_window import run

if __name__ == "__main__":
    run()
