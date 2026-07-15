import windows.app as app
import windows.dependencies as dep
import sys
from windows.startup import HiPATStartupDialog
from controllers.main_controller import Controller
from windows.app import HiPATStudio
from PySide6.QtWidgets import QApplication, QDialog
import os
from grab import concatenate_py_files

if __name__ == "__main__":
    concatenate_py_files('.')
    app = QApplication(sys.argv)
    
    if not dep.check_dependencies():
        config_wizard = dep.DependencyConfigDialog()
        if config_wizard.exec() != QDialog.DialogCode.Accepted:
            sys.exit(0)
            
    launcher = HiPATStartupDialog()
    if launcher.exec() != QDialog.DialogCode.Accepted:
        sys.exit(0)

    ctrl = Controller(launcher = launcher, home = os.path.dirname(os.path.abspath(__file__)))
    window = HiPATStudio(controller = ctrl) #type: ignore
    window.show()
    sys.exit(app.exec())