import sys
import os

# Ensure we can import backend and ui
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from ui.gui import FileRecoveryApp

if __name__ == "__main__":
    app = FileRecoveryApp()
    app.mainloop()
