import windows.dependencies as dep
import sys
from controllers.main_controller import Controller
from windows.app import HiPATStudio
from PySide6.QtWidgets import QApplication, QDialog
import os
from grab import concatenate_py_files

if __name__ == "__main__":
    app = QApplication(sys.argv)

    if not dep.check_dependencies():
        config_wizard = dep.DependencyConfigDialog()
        if config_wizard.exec() != QDialog.DialogCode.Accepted:
            sys.exit(0)

    ctrl = Controller(home=os.path.dirname(os.path.abspath(__file__)))
    window = HiPATStudio(controller=ctrl)
    window.show()
    sys.exit(app.exec())