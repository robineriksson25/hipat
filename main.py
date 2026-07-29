import windows.dependencies as dep
import sys
from controllers.main_controller import Controller
from windows.app import HiPATStudio
from gui.theme import apply_theme
from PySide6.QtWidgets import QApplication, QDialog
from PySide6.QtCore import qInstallMessageHandler, QtMsgType
import os

def _qt_message_handler(mode, context, message):
    """Suppress noisy Qt font warnings and route others to stdout."""
    if "8514oem" in message or "CreateFontFaceFromHDC" in message:
        return
    if mode == QtMsgType.QtWarningMsg:
        print(f"Qt Warning: {message}")
    elif mode == QtMsgType.QtCriticalMsg:
        print(f"Qt Critical: {message}")

def main():
    qInstallMessageHandler(_qt_message_handler)
    app = QApplication(sys.argv)
    apply_theme(app)

    if not dep.check_dependencies():
        config_wizard = dep.DependencyConfigDialog()
        if config_wizard.exec() != QDialog.DialogCode.Accepted:
            sys.exit(0)

    ctrl = Controller(home=os.path.dirname(os.path.abspath(__file__)))
    window = HiPATStudio(controller=ctrl)
    
    if os.path.exists(ctrl.preferences_path):
        try:
            import json
            with open(ctrl.preferences_path, 'r', encoding='utf-8') as f:
                prefs = json.load(f)
            last_proj = prefs.get("last_project")
            if last_proj:
                if os.path.exists(os.path.join(last_proj, "project.json")):
                    ctrl.open_project(last_proj)
                else:
                    prefs["last_project"] = None
                    with open(ctrl.preferences_path, 'w', encoding='utf-8') as f:
                        json.dump(prefs, f, indent=4)
        except Exception:
            pass
    
    window.restore_last_tab()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()